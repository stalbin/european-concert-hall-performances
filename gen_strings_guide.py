# Bruksanvisningen (överst i (i)-rutan, öppnas en gång efter välkomstrutan) på appens 18 språk.
# Skrivs till values*/strings_guide.xml. {nyckel} ersätts med appens egen text för nyckeln på samma språk
# (ur strings.xml och strings_features.xml), så att knapparnas namn alltid stämmer och samma text passar
# alla fyra apparna (opera och konserthus, Europa och Nordamerika). iPhone-appen läser samma filer (ios/gen_ios.py).
# Samma fil finns i alla fyra repona. Kör: python3 gen_strings_guide.py android/app/src/main/res
import os
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

G = {
"en": ("How to use {app_name}", [
 ("Search", "Tap the magnifying glass at the top to search: “{search_placeholder}”. In the field “{city_placeholder}” you choose a city, and the button “{from_today}” shows events from a later date."),
 ("Filters", "“{near_me}” shows what is on near you. “{all_houses}” lets you choose particular venues; with nothing selected, everything is shown. The buttons next to them show only one kind of event."),
 ("The list", "The tab “{tab_list}” is sorted by day. Each card shows the title, venue, city and time, and tags such as “{status_sold_out}” or “{status_few_left}”. “{tickets}” and “{website}” open the venue's pages."),
 ("Save and get reminders", "Tap the star to save an event. Saved events are collected under “{tab_saved}”, where you can also choose when you get a reminder as a notification. The calendar icon adds the event to your calendar."),
 ("Map and widget", "The tab “{tab_map}” shows the venues on a map. The app's widget on your home screen shows what is on near you or in a country you choose."),
 ("Updates", "The events are fetched every day from the venues' own websites. Pull the list down to refresh. Without a connection, the most recently fetched events are shown. Always check the time and venue with the organiser before you buy tickets. You can always find this guide under (i)."),
]),
"sv": ("Så använder du {app_name}", [
 ("Sök", "Tryck på förstoringsglaset högst upp för att söka: ”{search_placeholder}”. I fältet ”{city_placeholder}” väljer du ort, och knappen ”{from_today}” visar evenemang från ett senare datum."),
 ("Filter", "”{near_me}” visar det som händer nära dig. ”{all_houses}” låter dig välja vissa scener; är inget valt visas allt. Knapparna bredvid visar bara en sorts evenemang."),
 ("Listan", "Fliken ”{tab_list}” är sorterad per dag. Varje kort visar titel, plats, ort och tid, och märken som ”{status_sold_out}” eller ”{status_few_left}”. ”{tickets}” och ”{website}” öppnar arrangörens sidor."),
 ("Spara och få påminnelser", "Tryck på stjärnan för att spara ett evenemang. De sparade samlas under ”{tab_saved}”, där du också väljer när påminnelsen ska komma som notis. Kalenderikonen lägger in evenemanget i din kalender."),
 ("Karta och widget", "Fliken ”{tab_map}” visar scenerna på en karta. Appens widget på hemskärmen visar vad som händer nära dig eller i ett land du väljer."),
 ("Uppdatering", "Evenemangen hämtas varje dag från arrangörernas egna webbplatser. Dra listan nedåt för att uppdatera. Utan nät visas de senast hämtade. Kontrollera alltid tid och plats hos arrangören innan du köper biljetter. Den här bruksanvisningen hittar du alltid under (i)."),
]),
"da": ("Sådan bruger du {app_name}", [
 ("Søg", "Tryk på forstørrelsesglasset øverst for at søge: »{search_placeholder}«. I feltet »{city_placeholder}« vælger du by, og knappen »{from_today}« viser arrangementer fra en senere dato."),
 ("Filtre", "»{near_me}« viser, hvad der sker i nærheden af dig. »{all_houses}« lader dig vælge bestemte scener; er intet valgt, vises alt. Knapperne ved siden af viser kun én slags arrangementer."),
 ("Listen", "Fanen »{tab_list}« er sorteret efter dag. Hvert kort viser titel, sted, by og tid samt mærker som »{status_sold_out}« eller »{status_few_left}«. »{tickets}« og »{website}« åbner arrangørens sider."),
 ("Gem og få påmindelser", "Tryk på stjernen for at gemme et arrangement. De gemte samles under »{tab_saved}«, hvor du også vælger, hvornår påmindelsen skal komme som notifikation. Kalenderikonet føjer arrangementet til din kalender."),
 ("Kort og widget", "Fanen »{tab_map}« viser scenerne på et kort. Appens widget på startskærmen viser, hvad der sker i nærheden af dig eller i et land, du vælger."),
 ("Opdatering", "Arrangementerne hentes hver dag fra arrangørernes egne hjemmesider. Træk listen nedad for at opdatere. Uden net vises de senest hentede. Tjek altid tid og sted hos arrangøren, før du køber billetter. Denne vejledning finder du altid under (i)."),
]),
"nb": ("Slik bruker du {app_name}", [
 ("Søk", "Trykk på forstørrelsesglasset øverst for å søke: «{search_placeholder}». I feltet «{city_placeholder}» velger du by, og knappen «{from_today}» viser arrangementer fra en senere dato."),
 ("Filtre", "«{near_me}» viser hva som skjer i nærheten av deg. «{all_houses}» lar deg velge bestemte scener; er ingenting valgt, vises alt. Knappene ved siden av viser bare én type arrangementer."),
 ("Listen", "Fanen «{tab_list}» er sortert etter dag. Hvert kort viser tittel, sted, by og tid, og merker som «{status_sold_out}» eller «{status_few_left}». «{tickets}» og «{website}» åpner arrangørens sider."),
 ("Lagre og få påminnelser", "Trykk på stjernen for å lagre et arrangement. De lagrede samles under «{tab_saved}», der du også velger når påminnelsen skal komme som varsel. Kalenderikonet legger arrangementet inn i kalenderen din."),
 ("Kart og widget", "Fanen «{tab_map}» viser scenene på et kart. Appens widget på startskjermen viser hva som skjer i nærheten av deg eller i et land du velger."),
 ("Oppdatering", "Arrangementene hentes hver dag fra arrangørenes egne nettsider. Dra listen nedover for å oppdatere. Uten nett vises de sist hentede. Sjekk alltid tid og sted hos arrangøren før du kjøper billetter. Denne bruksanvisningen finner du alltid under (i)."),
]),
"nn": ("Slik brukar du {app_name}", [
 ("Søk", "Trykk på forstørringsglaset øvst for å søkje: «{search_placeholder}». I feltet «{city_placeholder}» vel du by, og knappen «{from_today}» viser arrangement frå ein seinare dato."),
 ("Filter", "«{near_me}» viser kva som skjer i nærleiken av deg. «{all_houses}» lèt deg velje bestemte scener; er ingenting valt, blir alt vist. Knappane ved sida av viser berre éin type arrangement."),
 ("Lista", "Fana «{tab_list}» er sortert etter dag. Kvart kort viser tittel, stad, by og tid, og merke som «{status_sold_out}» eller «{status_few_left}». «{tickets}» og «{website}» opnar sidene til arrangøren."),
 ("Lagre og få påminningar", "Trykk på stjerna for å lagre eit arrangement. Dei lagra blir samla under «{tab_saved}», der du òg vel når påminninga skal kome som varsel. Kalenderikonet legg arrangementet inn i kalenderen din."),
 ("Kart og widget", "Fana «{tab_map}» viser scenene på eit kart. Widgeten til appen på startskjermen viser kva som skjer i nærleiken av deg eller i eit land du vel."),
 ("Oppdatering", "Arrangementa blir henta kvar dag frå nettsidene til arrangørane. Dra lista nedover for å oppdatere. Utan nett blir dei sist henta viste. Sjekk alltid tid og stad hos arrangøren før du kjøper billettar. Denne bruksrettleiinga finn du alltid under (i)."),
]),
"fi": ("Näin käytät sovellusta {app_name}", [
 ("Haku", "Hae napauttamalla ylhäällä olevaa suurennuslasia: ”{search_placeholder}”. Kentässä ”{city_placeholder}” valitset kaupungin, ja painike ”{from_today}” näyttää tapahtumat myöhemmästä päivästä alkaen."),
 ("Suodattimet", "”{near_me}” näyttää, mitä lähelläsi tapahtuu. Kohdasta ”{all_houses}” voit valita tietyt esityspaikat; jos mitään ei ole valittu, kaikki näytetään. Viereiset painikkeet näyttävät vain yhden tapahtumatyypin."),
 ("Lista", "Välilehti ”{tab_list}” on järjestetty päivittäin. Jokaisessa kortissa näkyy nimi, paikka, kaupunki ja aika sekä merkinnät kuten ”{status_sold_out}” tai ”{status_few_left}”. ”{tickets}” ja ”{website}” avaavat järjestäjän sivut."),
 ("Tallenna ja saa muistutuksia", "Tallenna tapahtuma napauttamalla tähteä. Tallennetut kootaan välilehdelle ”{tab_saved}”, jossa voit myös valita, milloin muistutus tulee ilmoituksena. Kalenterikuvake lisää tapahtuman kalenteriisi."),
 ("Kartta ja widget", "Välilehti ”{tab_map}” näyttää esityspaikat kartalla. Sovelluksen widget aloitusnäytöllä näyttää, mitä lähelläsi tai valitsemassasi maassa tapahtuu."),
 ("Päivitykset", "Tapahtumat haetaan joka päivä järjestäjien omilta verkkosivuilta. Vedä listaa alaspäin päivittääksesi sen. Ilman verkkoyhteyttä näytetään viimeksi haetut. Tarkista aina aika ja paikka järjestäjältä ennen lippujen ostamista. Tämän ohjeen löydät aina kohdasta (i)."),
]),
"is": ("Svona notar þú {app_name}", [
 ("Leit", "Ýttu á stækkunarglerið efst til að leita: „{search_placeholder}“. Í reitnum „{city_placeholder}“ velur þú borg og hnappurinn „{from_today}“ sýnir viðburði frá síðari dagsetningu."),
 ("Síur", "„{near_me}“ sýnir hvað er í gangi nálægt þér. Með „{all_houses}“ velur þú ákveðna staði; ef ekkert er valið birtist allt. Hnapparnir við hliðina sýna aðeins eina tegund viðburða."),
 ("Listinn", "Flipinn „{tab_list}“ er raðaður eftir dögum. Hvert spjald sýnir titil, stað, borg og tíma og merki eins og „{status_sold_out}“ eða „{status_few_left}“. „{tickets}“ og „{website}“ opna síður skipuleggjandans."),
 ("Vista og fá áminningar", "Ýttu á stjörnuna til að vista viðburð. Vistaðir viðburðir safnast undir „{tab_saved}“, þar sem þú velur líka hvenær áminningin kemur sem tilkynning. Dagatalstáknið bætir viðburðinum í dagatalið þitt."),
 ("Kort og græja", "Flipinn „{tab_map}“ sýnir staðina á korti. Græja appsins á heimaskjánum sýnir hvað er í gangi nálægt þér eða í landi sem þú velur."),
 ("Uppfærslur", "Viðburðirnir eru sóttir á hverjum degi af vefsíðum skipuleggjenda. Dragðu listann niður til að uppfæra. Án nettengingar birtast þeir sem síðast voru sóttir. Athugaðu alltaf tíma og stað hjá skipuleggjanda áður en þú kaupir miða. Þessar leiðbeiningar finnur þú alltaf undir (i)."),
]),
"de": ("So funktioniert {app_name}", [
 ("Suche", "Tippen Sie oben auf die Lupe, um zu suchen: „{search_placeholder}“. Im Feld „{city_placeholder}“ wählen Sie eine Stadt, und die Schaltfläche „{from_today}“ zeigt Veranstaltungen ab einem späteren Datum."),
 ("Filter", "„{near_me}“ zeigt, was in Ihrer Nähe stattfindet. Unter „{all_houses}“ wählen Sie bestimmte Spielstätten; ist nichts ausgewählt, wird alles angezeigt. Die Schaltflächen daneben zeigen nur eine Art von Veranstaltung."),
 ("Die Liste", "Der Reiter „{tab_list}“ ist nach Tagen sortiert. Jede Karte zeigt Titel, Spielstätte, Stadt und Uhrzeit sowie Hinweise wie „{status_sold_out}“ oder „{status_few_left}“. „{tickets}“ und „{website}“ öffnen die Seiten des Veranstalters."),
 ("Speichern und erinnern", "Tippen Sie auf den Stern, um eine Veranstaltung zu speichern. Die gespeicherten finden Sie unter „{tab_saved}“, wo Sie auch wählen, wann die Erinnerung als Mitteilung kommt. Das Kalendersymbol trägt die Veranstaltung in Ihren Kalender ein."),
 ("Karte und Widget", "Der Reiter „{tab_map}“ zeigt die Spielstätten auf einer Karte. Das Widget der App auf dem Startbildschirm zeigt, was in Ihrer Nähe oder in einem Land Ihrer Wahl stattfindet."),
 ("Aktualisierung", "Die Veranstaltungen werden jeden Tag von den Websites der Veranstalter geladen. Ziehen Sie die Liste nach unten, um sie zu aktualisieren. Ohne Verbindung werden die zuletzt geladenen angezeigt. Prüfen Sie Zeit und Ort immer beim Veranstalter, bevor Sie Tickets kaufen. Diese Anleitung finden Sie jederzeit unter (i)."),
]),
"nl": ("Zo gebruik je {app_name}", [
 ("Zoeken", "Tik bovenaan op het vergrootglas om te zoeken: “{search_placeholder}”. In het veld “{city_placeholder}” kies je een stad, en de knop “{from_today}” toont evenementen vanaf een latere datum."),
 ("Filters", "“{near_me}” toont wat er bij jou in de buurt te doen is. Met “{all_houses}” kies je bepaalde zalen; als niets is geselecteerd, zie je alles. De knoppen ernaast tonen maar één soort evenement."),
 ("De lijst", "Het tabblad “{tab_list}” is per dag gesorteerd. Elke kaart toont titel, locatie, stad en tijd, en labels zoals “{status_sold_out}” of “{status_few_left}”. “{tickets}” en “{website}” openen de pagina's van de organisator."),
 ("Bewaren en herinneringen", "Tik op de ster om een evenement te bewaren. Bewaarde evenementen staan onder “{tab_saved}”, waar je ook kiest wanneer de herinnering als melding komt. Met het agendapictogram zet je het evenement in je agenda."),
 ("Kaart en widget", "Het tabblad “{tab_map}” toont de zalen op een kaart. De widget van de app op je beginscherm toont wat er bij jou in de buurt of in een gekozen land te doen is."),
 ("Updates", "De evenementen worden elke dag opgehaald van de websites van de organisatoren. Trek de lijst omlaag om te verversen. Zonder verbinding zie je de laatst opgehaalde. Controleer altijd tijd en plaats bij de organisator voordat je kaartjes koopt. Deze handleiding vind je altijd onder (i)."),
]),
"fr": ("Comment utiliser {app_name}", [
 ("Recherche", "Touchez la loupe en haut pour rechercher : « {search_placeholder} ». Dans le champ « {city_placeholder} », vous choisissez une ville, et le bouton « {from_today} » affiche les événements à partir d'une date ultérieure."),
 ("Filtres", "« {near_me} » affiche ce qui se passe près de chez vous. « {all_houses} » vous permet de choisir certains lieux ; si rien n'est sélectionné, tout est affiché. Les boutons à côté n'affichent qu'un type d'événement."),
 ("La liste", "L'onglet « {tab_list} » est classé par jour. Chaque fiche indique le titre, le lieu, la ville et l'heure, ainsi que des mentions comme « {status_sold_out} » ou « {status_few_left} ». « {tickets} » et « {website} » ouvrent les pages de l'organisateur."),
 ("Enregistrer et recevoir des rappels", "Touchez l'étoile pour enregistrer un événement. Les événements enregistrés sont réunis sous « {tab_saved} », où vous choisissez aussi quand le rappel arrive sous forme de notification. L'icône de calendrier ajoute l'événement à votre agenda."),
 ("Carte et widget", "L'onglet « {tab_map} » montre les lieux sur une carte. Le widget de l'application sur l'écran d'accueil affiche ce qui se passe près de chez vous ou dans un pays de votre choix."),
 ("Mises à jour", "Les événements sont récupérés chaque jour sur les sites des organisateurs. Tirez la liste vers le bas pour l'actualiser. Sans connexion, les derniers événements récupérés sont affichés. Vérifiez toujours l'heure et le lieu auprès de l'organisateur avant d'acheter des billets. Ce guide se trouve toujours sous (i)."),
]),
"es": ("Cómo usar {app_name}", [
 ("Buscar", "Toca la lupa de arriba para buscar: «{search_placeholder}». En el campo «{city_placeholder}» eliges una ciudad, y el botón «{from_today}» muestra eventos a partir de una fecha posterior."),
 ("Filtros", "«{near_me}» muestra lo que hay cerca de ti. En «{all_houses}» puedes elegir recintos concretos; si no eliges nada, se muestra todo. Los botones de al lado muestran solo un tipo de evento."),
 ("La lista", "La pestaña «{tab_list}» está ordenada por día. Cada ficha muestra título, recinto, ciudad y hora, y etiquetas como «{status_sold_out}» o «{status_few_left}». «{tickets}» y «{website}» abren las páginas del organizador."),
 ("Guardar y recibir recordatorios", "Toca la estrella para guardar un evento. Los guardados se reúnen en «{tab_saved}», donde también eliges cuándo llega el recordatorio como notificación. El icono del calendario añade el evento a tu calendario."),
 ("Mapa y widget", "La pestaña «{tab_map}» muestra los recintos en un mapa. El widget de la aplicación en la pantalla de inicio muestra lo que hay cerca de ti o en el país que elijas."),
 ("Actualización", "Los eventos se obtienen cada día de las webs de los organizadores. Desliza la lista hacia abajo para actualizarla. Sin conexión se muestran los últimos descargados. Comprueba siempre la hora y el lugar con el organizador antes de comprar entradas. Esta guía siempre está en (i)."),
]),
"pt": ("Como usar {app_name}", [
 ("Pesquisa", "Toque na lupa no topo para pesquisar: «{search_placeholder}». No campo «{city_placeholder}» escolhe uma cidade, e o botão «{from_today}» mostra eventos a partir de uma data posterior."),
 ("Filtros", "«{near_me}» mostra o que acontece perto de si. Em «{all_houses}» pode escolher locais específicos; se nada estiver selecionado, tudo é mostrado. Os botões ao lado mostram apenas um tipo de evento."),
 ("A lista", "O separador «{tab_list}» está ordenado por dia. Cada cartão mostra título, local, cidade e hora, e etiquetas como «{status_sold_out}» ou «{status_few_left}». «{tickets}» e «{website}» abrem as páginas do organizador."),
 ("Guardar e receber lembretes", "Toque na estrela para guardar um evento. Os guardados ficam em «{tab_saved}», onde também escolhe quando chega o lembrete como notificação. O ícone do calendário adiciona o evento ao seu calendário."),
 ("Mapa e widget", "O separador «{tab_map}» mostra os locais num mapa. O widget da aplicação no ecrã principal mostra o que acontece perto de si ou num país à sua escolha."),
 ("Atualizações", "Os eventos são recolhidos todos os dias dos sites dos organizadores. Puxe a lista para baixo para a atualizar. Sem ligação, são mostrados os últimos descarregados. Confirme sempre a hora e o local com o organizador antes de comprar bilhetes. Este guia está sempre em (i)."),
]),
"it": ("Come usare {app_name}", [
 ("Ricerca", "Tocca la lente in alto per cercare: «{search_placeholder}». Nel campo «{city_placeholder}» scegli una città, e il pulsante «{from_today}» mostra gli eventi a partire da una data successiva."),
 ("Filtri", "«{near_me}» mostra cosa c'è vicino a te. Con «{all_houses}» puoi scegliere luoghi specifici; se non selezioni nulla, viene mostrato tutto. I pulsanti accanto mostrano un solo tipo di evento."),
 ("L'elenco", "La scheda «{tab_list}» è ordinata per giorno. Ogni scheda mostra titolo, luogo, città e ora, ed etichette come «{status_sold_out}» o «{status_few_left}». «{tickets}» e «{website}» aprono le pagine dell'organizzatore."),
 ("Salvare e ricevere promemoria", "Tocca la stella per salvare un evento. Gli eventi salvati si trovano in «{tab_saved}», dove scegli anche quando arriva il promemoria come notifica. L'icona del calendario aggiunge l'evento al tuo calendario."),
 ("Mappa e widget", "La scheda «{tab_map}» mostra i luoghi su una mappa. Il widget dell'app nella schermata Home mostra cosa c'è vicino a te o in un paese a tua scelta."),
 ("Aggiornamenti", "Gli eventi vengono raccolti ogni giorno dai siti degli organizzatori. Trascina l'elenco verso il basso per aggiornarlo. Senza connessione vengono mostrati gli ultimi scaricati. Controlla sempre ora e luogo con l'organizzatore prima di comprare i biglietti. Questa guida si trova sempre sotto (i)."),
]),
"pl": ("Jak korzystać z aplikacji {app_name}", [
 ("Wyszukiwanie", "Dotknij lupy u góry, aby wyszukać: „{search_placeholder}”. W polu „{city_placeholder}” wybierasz miasto, a przycisk „{from_today}” pokazuje wydarzenia od późniejszej daty."),
 ("Filtry", "„{near_me}” pokazuje, co dzieje się w pobliżu. W „{all_houses}” możesz wybrać konkretne miejsca; gdy nic nie jest wybrane, widać wszystko. Przyciski obok pokazują tylko jeden rodzaj wydarzeń."),
 ("Lista", "Karta „{tab_list}” jest posortowana według dni. Każda karta pokazuje tytuł, miejsce, miasto i godzinę oraz oznaczenia takie jak „{status_sold_out}” lub „{status_few_left}”. „{tickets}” i „{website}” otwierają strony organizatora."),
 ("Zapisywanie i przypomnienia", "Dotknij gwiazdki, aby zapisać wydarzenie. Zapisane trafiają do karty „{tab_saved}”, gdzie wybierasz też, kiedy przyjdzie przypomnienie w powiadomieniu. Ikona kalendarza dodaje wydarzenie do Twojego kalendarza."),
 ("Mapa i widżet", "Karta „{tab_map}” pokazuje miejsca na mapie. Widżet aplikacji na ekranie głównym pokazuje, co dzieje się w pobliżu lub w wybranym kraju."),
 ("Aktualizacje", "Wydarzenia są pobierane codziennie ze stron organizatorów. Przeciągnij listę w dół, aby ją odświeżyć. Bez internetu widać ostatnio pobrane. Przed zakupem biletów zawsze sprawdź godzinę i miejsce u organizatora. Tę instrukcję zawsze znajdziesz pod (i)."),
]),
"cs": ("Jak používat aplikaci {app_name}", [
 ("Hledání", "Klepnutím na lupu nahoře můžete hledat: „{search_placeholder}“. V poli „{city_placeholder}“ vyberete město a tlačítko „{from_today}“ zobrazí akce od pozdějšího data."),
 ("Filtry", "„{near_me}“ ukazuje, co se děje ve vašem okolí. V „{all_houses}“ můžete vybrat konkrétní místa; když není nic vybráno, zobrazí se vše. Tlačítka vedle zobrazí jen jeden druh akcí."),
 ("Seznam", "Karta „{tab_list}“ je seřazená podle dnů. Každá karta ukazuje název, místo, město a čas a označení jako „{status_sold_out}“ nebo „{status_few_left}“. „{tickets}“ a „{website}“ otevřou stránky pořadatele."),
 ("Uložení a připomenutí", "Klepnutím na hvězdičku akci uložíte. Uložené akce najdete v kartě „{tab_saved}“, kde také zvolíte, kdy přijde připomenutí jako oznámení. Ikona kalendáře přidá akci do vašeho kalendáře."),
 ("Mapa a widget", "Karta „{tab_map}“ ukazuje místa na mapě. Widget aplikace na ploše ukazuje, co se děje ve vašem okolí nebo ve zvolené zemi."),
 ("Aktualizace", "Akce se každý den stahují z webů pořadatelů. Seznam obnovíte stažením dolů. Bez připojení se zobrazí naposledy stažené. Před koupí vstupenek si vždy ověřte čas a místo u pořadatele. Tento návod najdete vždy pod (i)."),
]),
"hu": ("Útmutató: {app_name}", [
 ("Keresés", "Koppintson a fenti nagyítóra a kereséshez: „{search_placeholder}”. Ebben a mezőben választ várost: „{city_placeholder}”, ez a gomb pedig későbbi dátumtól mutatja az eseményeket: „{from_today}”."),
 ("Szűrők", "„{near_me}”: azt mutatja, mi történik a közelében. „{all_houses}”: itt választhat bizonyos helyszíneket; ha semmi sincs kiválasztva, minden látszik. A mellettük lévő gombok csak egyféle eseményt mutatnak."),
 ("A lista", "„{tab_list}”: ez a lap napok szerint rendezett. Minden kártyán látszik a cím, a helyszín, a város és az időpont, valamint jelölések, például „{status_sold_out}” vagy „{status_few_left}”. „{tickets}” és „{website}”: a szervező oldalait nyitják meg."),
 ("Mentés és emlékeztetők", "Egy eseményt a csillagra koppintva menthet el. A mentettek itt gyűlnek: „{tab_saved}”; itt azt is kiválaszthatja, mikor kapjon értesítést emlékeztetőként. A naptár ikon felveszi az eseményt a naptárába."),
 ("Térkép és widget", "„{tab_map}”: ez a lap térképen mutatja a helyszíneket. Az alkalmazás widgetje a kezdőképernyőn azt mutatja, mi történik a közelében vagy egy választott országban."),
 ("Frissítés", "Az események minden nap a szervezők saját weboldalairól érkeznek. A lista lefelé húzásával frissíthet. Internet nélkül a legutóbb letöltöttek látszanak. Jegyvásárlás előtt mindig ellenőrizze az időpontot és a helyszínt a szervezőnél. Ezt az útmutatót mindig megtalálja az (i) alatt."),
]),
"ru": ("Как пользоваться приложением {app_name}", [
 ("Поиск", "Нажмите на лупу вверху, чтобы искать: «{search_placeholder}». В поле «{city_placeholder}» выбирается город, а кнопка «{from_today}» показывает события с более поздней даты."),
 ("Фильтры", "«{near_me}» показывает, что проходит рядом с вами. В разделе «{all_houses}» можно выбрать определённые площадки; если ничего не выбрано, показано всё. Кнопки рядом показывают только один вид событий."),
 ("Список", "Вкладка «{tab_list}» упорядочена по дням. На каждой карточке — название, площадка, город и время, а также отметки вроде «{status_sold_out}» или «{status_few_left}». «{tickets}» и «{website}» открывают страницы организатора."),
 ("Сохранение и напоминания", "Нажмите на звёздочку, чтобы сохранить событие. Сохранённые собираются на вкладке «{tab_saved}», где также можно выбрать, когда придёт напоминание в виде уведомления. Значок календаря добавляет событие в ваш календарь."),
 ("Карта и виджет", "Вкладка «{tab_map}» показывает площадки на карте. Виджет приложения на главном экране показывает, что проходит рядом с вами или в выбранной стране."),
 ("Обновление", "События каждый день загружаются с сайтов организаторов. Потяните список вниз, чтобы обновить его. Без подключения показаны последние загруженные. Перед покупкой билетов всегда уточняйте время и место у организатора. Эту инструкцию всегда можно найти под (i)."),
]),
"tr": ("{app_name} nasıl kullanılır", [
 ("Arama", "Aramak için üstteki büyütece dokunun: “{search_placeholder}”. “{city_placeholder}” alanında şehir seçersiniz; “{from_today}” düğmesi etkinlikleri daha sonraki bir tarihten itibaren gösterir."),
 ("Filtreler", "“{near_me}” yakınınızda neler olduğunu gösterir. “{all_houses}” bölümünde belirli mekânları seçebilirsiniz; hiçbir şey seçilmezse hepsi gösterilir. Yanlarındaki düğmeler yalnızca bir tür etkinliği gösterir."),
 ("Liste", "“{tab_list}” sekmesi günlere göre sıralanır. Her kartta başlık, mekân, şehir ve saat ile “{status_sold_out}” veya “{status_few_left}” gibi etiketler yer alır. “{tickets}” ve “{website}” düzenleyicinin sayfalarını açar."),
 ("Kaydetme ve hatırlatmalar", "Bir etkinliği kaydetmek için yıldıza dokunun. Kaydedilenler “{tab_saved}” sekmesinde toplanır; hatırlatmanın bildirim olarak ne zaman geleceğini de orada seçersiniz. Takvim simgesi etkinliği takviminize ekler."),
 ("Harita ve widget", "“{tab_map}” sekmesi mekânları haritada gösterir. Ana ekrandaki uygulama widget'ı yakınınızda veya seçtiğiniz bir ülkede neler olduğunu gösterir."),
 ("Güncelleme", "Etkinlikler her gün düzenleyicilerin kendi web sitelerinden alınır. Yenilemek için listeyi aşağı çekin. Bağlantı yokken en son alınanlar gösterilir. Bilet almadan önce saati ve yeri her zaman düzenleyiciden kontrol edin. Bu kılavuzu her zaman (i) altında bulabilirsiniz."),
]),
"uk": ("Як користуватися застосунком {app_name}", [
 ("Пошук", "Натисніть лупу вгорі, щоб шукати: «{search_placeholder}». У полі «{city_placeholder}» вибирається місто, а кнопка «{from_today}» показує події з пізнішої дати."),
 ("Фільтри", "«{near_me}» показує, що відбувається поруч із вами. У розділі «{all_houses}» можна вибрати певні майданчики; якщо нічого не вибрано, показано все. Кнопки поруч показують лише один вид подій."),
 ("Список", "Вкладка «{tab_list}» упорядкована за днями. На кожній картці — назва, майданчик, місто й час, а також позначки на кшталт «{status_sold_out}» або «{status_few_left}». «{tickets}» і «{website}» відкривають сторінки організатора."),
 ("Збереження й нагадування", "Натисніть зірочку, щоб зберегти подію. Збережені збираються на вкладці «{tab_saved}», де також можна вибрати, коли надійде нагадування у вигляді сповіщення. Значок календаря додає подію до вашого календаря."),
 ("Карта й віджет", "Вкладка «{tab_map}» показує майданчики на карті. Віджет застосунку на головному екрані показує, що відбувається поруч із вами або у вибраній країні."),
 ("Оновлення", "Події щодня завантажуються із сайтів організаторів. Потягніть список донизу, щоб оновити його. Без з’єднання показано останні завантажені. Перед купівлею квитків завжди уточнюйте час і місце в організатора. Цю інструкцію завжди можна знайти під (i)."),
]),
}
G["no"] = G["nb"]  # values-no är en kopia av bokmål


def read(path):
    if not os.path.exists(path):
        return {}
    return {e.get("name"): "".join(e.itertext()).replace("\\'", "'").replace('\\"', '"')
            for e in ET.parse(path).getroot() if e.tag == "string"}


def labels(res, folder):
    d = read(os.path.join(res, folder, "strings.xml"))
    d.update(read(os.path.join(res, folder, "strings_features.xml")))
    return d


def android_escape(s):
    return escape(s).replace("'", "\\'").replace('"', '\\"')


def main(res):
    en = labels(res, "values")
    n = 0
    for lang, (title, sections) in G.items():
        folder = "values" if lang == "en" else f"values-{lang}"
        if not os.path.isdir(os.path.join(res, folder)):
            continue
        lab = {**en, **labels(res, folder)}

        def fill(t):
            def sub(m):
                assert m.group(1) in lab, (lang, m.group(1))
                return lab[m.group(1)]
            return re.sub(r"\{(\w+)\}", sub, t)

        assert len(sections) == 6, lang
        lines = ['<?xml version="1.0" encoding="utf-8"?>',
                 "<!-- Genererad av gen_strings_guide.py: bruksanvisningen. Ändra där, inte här. -->",
                 "<resources>", f'    <string name="guide_title">{android_escape(fill(title))}</string>']
        for i, (h, t) in enumerate(sections, 1):
            lines.append(f'    <string name="guide_h{i}">{android_escape(fill(h))}</string>')
            lines.append(f'    <string name="guide_t{i}">{android_escape(fill(t))}</string>')
        lines += ["</resources>", ""]
        open(os.path.join(res, folder, "strings_guide.xml"), "w", encoding="utf-8").write("\n".join(lines))
        n += 1
    print("skrev", n, "språk")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "android/app/src/main/res")
