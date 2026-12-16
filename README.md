# European Concert Halls

Konserter på konserthus, hos orkestrar med egen sal, på jazzklubbar och musikfestivaler i hela Europa – samlade i en app för Android och iPhone, från idag och framåt.
I dag ingår 285 hus i 38 länder. Appen gäller ett urval konserthus och festivaler – inte alla scener i Europa – och säger det i appen. Bara klassisk musik och jazz tas med.
Bygger på European Opera Performances (samma upplägg, samma 18 språk) med förbättringarna från North American Opera Performances:
tidszon per hus, kalenderknapp och klockslag med tidszon.
(Under ikonen på hemskärmen står det kortare "EU Concerts"; ändra i `android/app/src/main/res/values/launcher.xml`.)

```
konserthusens webbplatser ──(varje natt, GitHub Actions)──▶ data/forestallningar.json ──▶ appen
```

## Husen och hur de hämtas

Husen listas i `scraper/houses.py`, ett hus per rad, med husets tidszon (`tz`). Varje hus hämtas på ett av sätten:

| Sätt | Hus (exempel) | Kod |
|---|---|---|
| Programsidan i vanlig HTML ("kort" med datum, titel, länk; CSS-väljare per hus eller automatisk igenkänning, sidnumrering med "nästa"-länk, `{page}`, `{date}` eller `{month}`) | Elbphilharmonie, Wiener Musikverein (spielplan.musikverein.at, en sida per månad), Tonhalle Zürich, Wigmore Hall, Konzerthaus Berlin, Konzerthaus Dortmund, Philharmonie de Paris, Konserthuset Stockholm, Göteborgs Konserthus, Auditorium de Lyon, Filharmonia Narodowa m.fl. | `scraper/sources/cards.py` |
| Husets eget JSON-API bakom webbplatsen | Kölner Philharmonie, Wiener Konzerthaus, Alte Oper Frankfurt, DR Koncerthuset, Oslo Konserthus (med Oslo-Filharmonien; bara kategorierna klassisk och jazz), Malmö Live (husets nyckelord; pop och humor bort), Konserthuset Stockholm ("Visa fler"-anropet), Kulturhuset Spira (månadsflöde), Norrlandsoperan (WordPress-API, som i operaappen), Örebro Konserthus (Gatsby page-data.json), Vara Konserthus (Next.js-data) | `scraper/sources/concert_custom.py` |
| Konsertsidornas schema.org-data via webbplatsens sitemap | Berliner Philharmoniker | `concert_custom.py` |
| Biljettsystemet Secutix | Pierre Boulez Saal, Bozar, Verbier Festival, OSR Genève, Sinfonieorchester Basel, Théâtre des Champs-Élysées, Metz, Toulouse | `scraper/sources/shared.py` |
| Biljettsystemet Koobin | Ibermúsica (Madrid) | `shared.py` |
| Biljettsystemet Tessitura (TNEW) | The Bridgewater Hall | `scraper/sources/tnew.py` |
| Den generella hämtaren (schema.org/JSON-LD, med `follow=True` även föreställningssidorna) | övriga | `scraper/sources/generic.py` |

Hus som stänger ute automatiska hämtningar med bot-skydd, captcha eller köer (t.ex. Kings Place, Ronnie Scott's, Snape Maltings,
KKL Luzern) kringgås inte, och API-nycklar läses inte ut ur webbplatsernas kod.

### Hus som läses in för hand

Några hus går bara att läsa i en vanlig webbläsare (bot-skydd, program som byggs med JavaScript, certifikatfel eller bara en PDF).
För dem sparar man programsidorna i webbläsaren (*Spara sida som*, hela sidan) i Hämtade filer och kör husets importskript.
Skriptet skriver `scraper/manual/<hus-id>.json`, som laddas upp till repot; nattens hämtning läser filen (`fetch_manual` i
`concert_custom.py`). Kommande konserter som redan finns i filen behålls, och de som passerat faller bort av sig själva, så det går
att spara om några sidor i taget när säsongen går vidare. Spara-instruktionerna (adress, filnamn, kommando) står överst i varje skript.

| Hus | Skript | Vad som sparas |
|---|---|---|
| Southbank Centre, London | `southbank_from_html.py` | sidorna med klassisk musik (`?artform-filter=classical-music`, sida 1, 2 …) |
| Royal Albert Hall, London | `rah_from_html.py` | What's on, Everything, efter "Load more" tills listan är slut (Proms publiceras i april) |
| Liverpool Philharmonic Hall | `liverpoolphil_from_html.py` | varje sida i What's on-listan; numrera filerna (1…, 2…). Datumen saknar år, så veckodagen avgör året |
| BBC National Orchestra of Wales (Hoddinott Hall, Cardiff och Brangwyn Hall, Swansea) | `bbcnow_from_html.py` | kalendern per månad; numrera filerna (1…, 2…) så att de inte skriver över varandra |
| Müpa Budapest | `mupa_from_html.py` | månadssidorna `/en/events/event-calendar/2027/1`, `/2` … |
| L'Auditori, Barcelona | `auditori_from_html.py` | händelselistan efter "Load more" |
| Teatro Monumental (Orquesta y Coro RTVE), Madrid | `monumental_from_pdf.py` | säsongsprogrammet som PDF (kräver `pdftotext`) |
| Casa da Música, Porto | `casadamusica_from_html.py` | varje agendasida |
| De Doelen, Rotterdam | `doelen_from_html.py` | agendasidorna |
| De Vereeniging, Nijmegen | `vereeniging_from_html.py` | programsidorna |
| De Bijloke, Gent | `bijloke_from_html.py` | agendasidorna |
| Orchestre National de Lille | `onl_from_html.py` | konsertsidorna (och gärna programlistan) |
| Konzerthaus Freiburg | `freiburg_from_html.py` | kalendersidorna |
| Filharmonia Krakowska | `krakow_from_html.py` | programsidorna |
| Ateneul Român (Filarmonica George Enescu), București | `enescu_from_html.py` | händelselistan, scrollad till slutet |
| Filarmonica de Stat Sibiu | `sibiu_from_html.py` | kalendersidan, scrollad till slutet |

Exempel: `python3 scraper/manual/rah_from_html.py ~/Downloads/What*s\ on_*Royal\ Albert\ Hall.html`

Listan över hus som inte gick att hämta, och varför, finns i `HUS-SOM-SAKNAS.md`.

## Genrer

Konserthusen kallar det mesta "konsert", så hämtningen delar in i finare genrer (`scraper/sources/genres.py`):

**Orkester · Kammarmusik · Recital · Kör & vokal · Opera** (konsertant/semiscenisk) **· Jazz · Barn & familj · Övrigt**

Genren bestäms av titeln först, sedan husets egen kategori (om huset har en, t.ex. "Orchesterkonzert", "Kammermusik", "Jazz") och sist kortets övriga text (medverkande, program). Jazzklubbar har alltid Jazz (`force_genre`). Tidig musik/barockensembler räknas som Kammarmusik när inget annat framgår.
Pop, rock, schlager, standup, musikaler, filmvisningar, "Candlelight"-konserter, rundvisningar, föredrag, kurser och presentkort sorteras bort.
Hus med mycket annat än klassiskt och jazz (t.ex. TivoliVredenburg, Concertgebouw Brugge, Elbphilharmonie) har `strict=True`: där tas bara det med som tydligt är klassiskt eller jazz.
I appen är genrerna filterknappar, i den ordning de står ovan; nycklarna i datafilen är svenska och översätts i appen.

## Tidszoner

Datum och klockslag gäller alltid husets lokala tid. "Från idag" räknas i husets tidszon, både i hämtningen och i appen
(`House.today()`), så en konsert i Lissabon i kväll visas tills dagen är slut i Lissabon. Ligger ett hus i en annan tidszon
än telefonen står tidszonen under klockslaget (GMT/BST för London, WET för Lissabon, EET för Helsingfors …); 12- eller
24-timmarsklocka följer telefonen (`ui/TimeLabels.kt`). Kalenderknappen lägger in konserten med husets tidszon (`ui/CalendarEvent.kt`).

## Språk

Appen finns på 18 språk (engelska, svenska, danska, norska bokmål och nynorska, finska, isländska, tyska, franska, italienska,
spanska, portugisiska, nederländska, polska, tjeckiska, ungerska, ukrainska, turkiska) och följer telefonens språk.
Strängarna genereras med `python3 gen_strings.py android/app/src/main/res`.
Butikstexterna (17 Play-språk) skrivs med `python3 play-store/listing.py` till `play-store/LISTING.md`.
Skriv inte "gratis"/"free" i texterna: appen kan bli betald.

Ikonen är en egen förenklad teckning av ett modernt konserthus (inget särskilt hus) i mörkgrönt på vitt, ritad i `gen_icon/draw.py`
(`python3 gen_icon/play_graphics.py` gör Play-ikonen och funktionsbilden i `play-store/`).

## Provperiod och köp

Appen fungerar i två veckor från första gången den öppnas. Därefter låses den upp med ett **engångsköp i Google Play**
(Play Billing Library 8, `data/Billing.kt`; tidslinjen i `data/Trial.kt`, skärmarna i `ui/Paywall.kt`):

| Dag | Vad som händer |
|---|---|
| 0 | välkomstruta första gången appen öppnas: två veckors provperiod, därefter engångsköp (visas en gång) |
| 0–6 | appen fungerar som vanligt |
| 7–13 | påminnelse när appen öppnas: "Provperioden slutar om X dagar" (Köp / Senare) |
| 14–27 | provperioden är slut; påminnelse när appen öppnas: "appen slutar fungera om X dagar" |
| från 28 | bara låssidan med köpknappen och "Redan köpt? Kontrollera igen" |

Påminnelsen visas inte igen om den visats för mindre än en halvtimme sedan (byte av app, vriden skärm). Datumet för
första öppningen följer med Androids säkerhetskopiering, och klockan räknas aldrig bakåt. Köpet sitter på
Google-kontot och kontrolleras vid varje start; ett återbetalt köp låser appen igen. Köp bekräftas (acknowledge)
direkt, annars betalar Google tillbaka dem efter tre dygn.

**I Play Console:**
1. *Tjäna pengar → Produkter → Produkter i appen → Skapa produkt*: produkt-id **`unlock_app`** (måste stämma med
   `Billing.PRODUCT_ID`), namn t.ex. "European Concert Halls", engångsköp. Aktivera produkten.
2. Priset: i EU visar Google Play priset **inklusive moms** och betalar in momsen själv. För €1 plus moms anger du
   priset per land med momsen påslagen (t.ex. €1,25 i Sverige), eller ett standardpris som Play räknar om per land.
3. Köp kan bara provas med en version som laddats upp till Play (t.ex. *Testa → Intern testning*). Lägg in ditt
   Google-konto under *Inställningar → Licenstestning*, så görs testköp utan att kortet debiteras.
   Debug-APK:n från Actions kan inte göra köp; där visar köpknappen bara att köp inte är tillgängligt.

Butikstexten (`play-store/listing.py`) och integritetspolicyn (`PRIVACY.md`) beskriver villkoren.
Enhetstester för tidslinjen: `cd android && ./gradlew testDebugUnitTest`.

## iPhone-appen

Mappen `ios/` innehåller iPhone-versionen, skriven i SwiftUI (iOS 17 och senare). Koden är densamma i
konserthusappen och operaappen; det som skiljer kommer från Android-appen via `ios/gen_ios.py`:

| Från Android-appen | Blir i iPhone-appen |
|---|---|
| `res/values*/strings.xml` (18 språk) | `Localizable.strings` och `.stringsdict` (plural) per språk |
| `ui/CityNames.kt`, `CITY_ALIASES` i `ui/OperaViewModel.kt` | `cities.json` (ortnamn på appens språk, ortssökning) |
| `ui/Theme.kt` | `AppTheme.swift` (färger i ljust och mörkt läge) |
| `applicationId`, `launcher_name` | bundle-id (understreck blir bindestreck) och namnet under ikonen |
| `ios/AppIcon.png` (ritad ur `play-store/icon-512.svg`) | appikonen |

Texter som bara finns i iPhone-appen (App Store i stället för Google Play, "Återställ köp" m.m.) står i
`ios/ios_strings.py`. Allt i `ios/Generated` skapas om varje gång och ska inte ändras för hand.

**Bygga.** En iPhone-app kan bara byggas med Apples Xcode på en Mac. Därför byggs den i GitHub Actions på en Mac
(*Bygg iPhone-appen*, `.github/workflows/ios.yml`): skriptet körs, Xcode-projektet skapas med XcodeGen, appen byggs,
testerna körs i en iPhone-simulator och skärmbilder på svenska, engelska och tyska (och i mörkt läge) sparas som
artefakten **iphone-skarmbilder**. Om bygget misslyckas står felen överst på körningens sida.
Med en Mac: `cd ios && python3 gen_ios.py && xcodegen generate && open App.xcodeproj`.

**Flikar:** Konserter, Karta och Sparade, i båda apparna. Kartan har en markör per konserthus (MapKit på iPhone,
MapLibre med kartbilder från OpenFreeMap på Android). *Nära mig* visar konserter inom 50 km; positionen frågas
först när man trycker och lämnar aldrig telefonen. Stjärnan sparar en konsert i telefonen, med påminnelse som lokal
notis kvällen före (kl. 18 i husets tidszon) och/eller två timmar före. Widgeten följer med: har appen fått tillgång
till positionen (via Nära mig) visar den konserterna inom 50 km från där telefonen är. På iPhone frågar widgeten
platstjänsten själv (`NSWidgetWantsLocation`) och hämtar `data/widget/_houses.json` (husens land och position) och
de berörda ländernas `data/widget/<land>.json` (de 80 närmaste konserterna per land med husets position), som hämtaren
skriver varje natt; annars visar den ett valt land. På Android sparar appen den senaste positionen avrundad (ca 1 km,
utesluten ur säkerhetskopian) när den öppnas, och widgeten använder telefonens senast kända position eller den;
annars visar den sparade konserter, annars de närmaste på de valda husen.

**Husens positioner** ligger i `data/hus-koordinater.json` och läggs in i datafilen av `scraper/run.py` (lat, lon och
`approx` när bara ortens position är känd). Filen byggs med `python3 scraper/geocode_houses.py` (OpenStreetMap via
Nominatim, en fråga per sekund) när nya hus läggs till; hämtningen varje natt frågar inte Nominatim.
Texterna för de nya funktionerna på 18 språk finns i `gen_strings_features.py`
(`python3 gen_strings_features.py android/app/src/main/res`), och iPhone-appen läser samma filer.

**Provperiod och köp:** tre dygn från första öppningen, en påminnelse det sista dygnet, därefter låst tills appen köps. Det sker via
App Store (StoreKit 2, `ios/App/Shop.swift`). Första öppningen sparas också i iPhonens nyckelring, så provperioden
börjar inte om om appen installeras om. Raden överst i listan visar hur många dygn som är kvar och öppnar *Lås upp appen* (status, vad som låses, pris, köp och
"Återställ köp"), som också nås under Om appen. Köpet ska alltid gå att nå, inte bara på låssidan: Apple avslog operaappen enligt
5.6 när låsningen inte syntes under granskningen. Anteckningar till granskaren finns i `ios/anteckningar-till-granskningen.txt`.

**Lägga ut i App Store** (kräver Apple Developer Program, 99 USD/år):
1. Skapa appen i App Store Connect med bundle-id:t ovan.
2. Under *Köp inom appen* skapa två icke förbrukningsbara produkter: `eu_concerts_unlock_app` (priset, ca 1 € plus moms) och
   `eu_concerts_3_day_trial` med priset 0 och namnet "3-day Trial" (namnet måste stämma med provperiodens längd). Den senare är hur Apple vill att en tidsbegränsad
   provperiod före ett engångsköp ska se ut (App Review Guidelines 3.1.1); välkomstrutan startar den.
3. Signering och uppladdning till TestFlight läggs till i byggflödet när kontot finns.

## Kom igång

1. **Skapa ett publikt repo** på GitHub, `Stalbin/european-concert-hall-performances`, och ladda upp innehållet i den här mappen
   (mappen `.github` skapas med *Add file → Create new file* och sökvägen `.github/workflows/data.yml` och `.github/workflows/build.yml`, eftersom dolda mappar inte följer med vid uppladdning).
   Repot måste vara publikt så att appen kan läsa datafilen utan inloggning.
2. **Kör första hämtningen:** fliken *Actions* → *Hämta konserter* → *Run workflow*.
   Sedan körs den automatiskt varje natt. (En datafil från en lokal körning följer med i zip-filen, så appen har data direkt.)
3. **Bygg appen:** *Actions* → *Bygg Android-appen* → *Run workflow*. Under körningen finns en APK att ladda ner för test.
   Datafilens adress sätts automatiskt utifrån repots namn.
4. **Google Play:** lägg upp signeringsnyckeln som hemligheter (se nedan), så bygger samma körning även en AAB-fil.

### Signering för Google Play

Använd en egen uppladdningsnyckel för den här appen. Skapa en med Android Studio (*Build → Generate Signed Bundle*) eller:

```
keytool -genkeypair -v -keystore ~/nycklar/european-concert-halls-upload.jks -alias upload -keyalg RSA -keysize 2048 -validity 10000
```

Lägg sedan in under *Settings → Secrets and variables → Actions → Secrets*:

| Namn | Värde |
|---|---|
| `KEYSTORE_BASE64` | innehållet i `base64 -w0 european-concert-halls-upload.jks` |
| `KEYSTORE_PASSWORD` | lösenordet till nyckelfilen |
| `KEY_ALIAS` | `upload` (eller det alias du valde) |
| `KEY_PASSWORD` | nyckelns lösenord |

Spara nyckelfilen och lösenorden säkert – de behövs för varje uppdatering av appen.

### App-id

App-id:t är `com.european_concert_hall_performances.app` (`applicationId` i `android/app/build.gradle.kts`; ange samma när appen skapas i Play Console).
Det får inte ändras efter första uppladdningen till Play. (Kotlin-paketet heter fortfarande `se.operaappen.app` – det syns inte för användarna.)
Play-titel: **European Concert Halls** (22 tecken; "European Concert Hall Performances" är för långt för Plays gräns på 30).

## Bygga lokalt

```
cd android
JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 ANDROID_HOME=~/Android/Sdk ./gradlew assembleDebug
```

För signerade byggen lokalt: skapa `android/keystore.properties` med `storeFile`, `storePassword`, `keyAlias`, `keyPassword` (filen ignoreras av git).

## Om en webbplats ändras

Om ett konserthus bygger om sin webbplats kan hämtningen för just det huset sluta fungera. Då behåller appen husets konserter
från förra lyckade hämtningen och de övriga husen uppdateras som vanligt. I `data/forestallningar.json` står `"status": "gammal-data"`
och felet under `houses`, och i Actions-loggen syns `[FEL]` för huset.

Kör hämtningen lokalt: `pip install -r scraper/requirements.txt && python scraper/run.py`
(eller bara vissa hus: `python scraper/run.py elbphilharmonie wigmore-hall` – övriga behåller sina konserter från förra körningen).
Tester: `python -m pytest scraper/tests`.

## Lägga till fler hus

1. Lägg till huset i `scraper/houses.py` med namn, ort, land, webbplats och tidszon.
2. Prova först utan inställningar (den generella hämtaren), sedan `cards=dict(url=..., next="auto")` (automatisk igenkänning av
   programkort) och vid behov CSS-väljare (`card`, `title`, `date`, `time`, `venue`, `extra`).
   Filter: `strict=True` (bara det som tydligt är klassiskt/jazz), `skip=` (regex mot titel och korttext som tas bort),
   `only=` (regex som måste finnas i titel, sal, länk eller korttext, t.ex. bara en sal i en arrangörs lista),
   `venue_only=` (regex mot salen; konserter på turné i andra salar tas bort) och `exclude=` (regex mot titel, länk eller kategori).
3. Säljer huset via Secutix, Koobin eller Tessitura räcker `secutix=`, `koobin=` eller `tnew=`.
4. Annars en egen hämtare i `concert_custom.py` (`CUSTOM`).
5. Går huset bara att läsa i en webbläsare: ett importskript i `scraper/manual/` (se *Hus som läses in för hand*).
6. Lägg till nya städer i `android/app/src/main/java/se/operaappen/app/ui/CityNames.kt` om namnet skrivs annorlunda på något av språken.
