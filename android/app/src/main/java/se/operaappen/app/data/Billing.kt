package se.operaappen.app.data

import android.app.Activity
import android.content.Context
import com.android.billingclient.api.AcknowledgePurchaseParams
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingClientStateListener
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.ProductDetails
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener
import com.android.billingclient.api.QueryProductDetailsParams
import com.android.billingclient.api.QueryPurchasesParams
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/**
 * Engångsköpet via Google Play Billing. Produkten skapas i Play Console under
 * Tjäna pengar → Produkter → Produkter i appen, med produkt-id [PRODUCT_ID]; priset sätts där.
 */
class Billing(context: Context, private val store: TrialStore) : PurchasesUpdatedListener {
    companion object {
        const val PRODUCT_ID = "unlock_app"
    }

    enum class Message { THANKS, PENDING, UNAVAILABLE }

    private val _purchased = MutableStateFlow(store.purchased)
    val purchased: StateFlow<Boolean> = _purchased
    private val _price = MutableStateFlow<String?>(null)
    val price: StateFlow<String?> = _price
    private val _message = MutableStateFlow<Message?>(null)
    val message: StateFlow<Message?> = _message

    private var details: ProductDetails? = null

    private val client: BillingClient = BillingClient.newBuilder(context.applicationContext)
        .setListener(this)
        .enablePendingPurchases(PendingPurchasesParams.newBuilder().enableOneTimeProducts().build())
        .build()

    /** Anslut (vid behov) och läs pris och tidigare köp. Anropas när appen kommer fram. */
    fun refresh() {
        if (client.isReady) {
            queryProduct()
            queryPurchases()
            return
        }
        client.startConnection(object : BillingClientStateListener {
            override fun onBillingSetupFinished(result: BillingResult) {
                if (result.responseCode == BillingClient.BillingResponseCode.OK) {
                    queryProduct()
                    queryPurchases()
                }
            }

            override fun onBillingServiceDisconnected() {}
        })
    }

    fun buy(activity: Activity) {
        val d = details
        if (d == null || !client.isReady) {
            _message.value = Message.UNAVAILABLE
            refresh()
            return
        }
        val params = BillingFlowParams.newBuilder()
            .setProductDetailsParamsList(
                listOf(BillingFlowParams.ProductDetailsParams.newBuilder().setProductDetails(d).build())
            ).build()
        val result = client.launchBillingFlow(activity, params)
        if (result.responseCode != BillingClient.BillingResponseCode.OK &&
            result.responseCode != BillingClient.BillingResponseCode.USER_CANCELED
        ) {
            _message.value = Message.UNAVAILABLE
        }
    }

    fun clearMessage() {
        _message.value = null
    }

    fun end() {
        client.endConnection()
    }

    override fun onPurchasesUpdated(result: BillingResult, purchases: MutableList<Purchase>?) {
        when (result.responseCode) {
            BillingClient.BillingResponseCode.OK -> purchases?.forEach { handle(it, fromFlow = true) }
            BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED -> queryPurchases()
            BillingClient.BillingResponseCode.USER_CANCELED -> {}
            else -> _message.value = Message.UNAVAILABLE
        }
    }

    private fun queryProduct() {
        val params = QueryProductDetailsParams.newBuilder().setProductList(
            listOf(
                QueryProductDetailsParams.Product.newBuilder()
                    .setProductId(PRODUCT_ID)
                    .setProductType(BillingClient.ProductType.INAPP)
                    .build()
            )
        ).build()
        client.queryProductDetailsAsync(params) { result, productDetails ->
            if (result.responseCode == BillingClient.BillingResponseCode.OK) {
                val d = productDetails.productDetailsList.firstOrNull { it.productId == PRODUCT_ID }
                details = d
                _price.value = d?.oneTimePurchaseOfferDetails?.formattedPrice
            }
        }
    }

    private fun queryPurchases() {
        val params = QueryPurchasesParams.newBuilder().setProductType(BillingClient.ProductType.INAPP).build()
        client.queryPurchasesAsync(params) { result, purchases ->
            if (result.responseCode != BillingClient.BillingResponseCode.OK) return@queryPurchasesAsync
            val ours = purchases.filter { PRODUCT_ID in it.products }
            ours.forEach { handle(it, fromFlow = false) }
            // Inget giltigt köp hos Google Play (t.ex. återbetalt): appen räknas som oköpt igen.
            if (ours.none { it.purchaseState == Purchase.PurchaseState.PURCHASED }) setPurchased(false)
        }
    }

    private fun handle(p: Purchase, fromFlow: Boolean) {
        if (PRODUCT_ID !in p.products) return
        when (p.purchaseState) {
            Purchase.PurchaseState.PURCHASED -> {
                if (fromFlow && !_purchased.value) _message.value = Message.THANKS
                setPurchased(true)
                // Ett köp som inte bekräftas inom tre dagar betalas tillbaka av Google Play.
                if (!p.isAcknowledged) {
                    client.acknowledgePurchase(
                        AcknowledgePurchaseParams.newBuilder().setPurchaseToken(p.purchaseToken).build()
                    ) {}
                }
            }
            Purchase.PurchaseState.PENDING -> if (fromFlow) _message.value = Message.PENDING
            else -> {}
        }
    }

    private fun setPurchased(v: Boolean) {
        store.purchased = v
        _purchased.value = v
    }
}
