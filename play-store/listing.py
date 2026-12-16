# Butikstexter för Google Play, ett språk per Play-språkkod. Kör: python3 play-store/listing.py
# Skriver play-store/LISTING.md och kontrollerar Plays teckengränser (titel 30, kort 80, full 4000).
# Skriv inte "gratis"/"free": appen kan bli betald.
import os

TITLE = "European Concert Halls"

L = {
"en-GB": ('English',
 "Concerts at Europe's concert halls, jazz clubs and festivals – in one list.",
 """Find out what is on at Europe's concert halls, orchestras, jazz clubs and music festivals – all in one place, from today onwards.

European Concert Halls gathers the programmes of concert halls and festivals all over Europe, from the Berliner Philharmonie, the Elbphilharmonie and the Wigmore Hall to Vienna, Zurich, Amsterdam, Brussels, Paris, Lisbon, Stockholm and Oslo. The list is updated every day from the concert halls' own websites.

• Choose a city – type Vienna, Wien or Вена, the app understands them all
• Pick a start date and see what is on from then on
• Filter by concert hall and by genre: orchestral, chamber music, recital, choral & vocal, opera in concert, jazz and family concerts
• Search by concert title, concert hall or city
• Tap a concert to read more on the concert hall's own page, or go straight to the ticket shop
• Add a concert to your calendar with one tap
• Times are always local; when a hall is in another time zone than your phone, the zone is shown
• Sold-out and cancelled concerts are marked when the concert hall publishes it
• Works offline with the most recently downloaded list
• Available in 18 languages

The app covers classical music and jazz at a selection of larger concert halls and festivals, not every stage in Europe, and some concert halls' calendars cannot be read automatically. Always check the time and venue with the concert hall before buying tickets.

No advertising, no accounts and no tracking."""),
"sv-SE": ('Svenska',
 'Konserter på Europas konserthus, jazzklubbar och festivaler – i en lista.',
 """Se vad som spelas på Europas konserthus, hos orkestrarna, på jazzklubbarna och musikfestivalerna – samlat på ett ställe, från idag och framåt.

European Concert Halls samlar programmen från konserthus och festivaler i hela Europa, från Berliner Philharmonie, Elbphilharmonie och Wigmore Hall till Wien, Zürich, Amsterdam, Bryssel, Paris, Lissabon, Stockholm och Oslo. Listan uppdateras varje dag från konserthusens egna webbplatser.

• Välj ort – skriv Wien, Vienna eller Вена, appen förstår alla
• Välj ett startdatum och se vad som spelas från då
• Filtrera på konserthus och genre: orkester, kammarmusik, recital, kör och sång, opera i konsertform, jazz och familjekonserter
• Sök på konsertens titel, konserthus eller ort
• Tryck på en konsert för att läsa mer på konserthusets egen sida, eller gå direkt till biljettköpet
• Lägg in en konsert i kalendern med ett tryck
• Tiderna är alltid lokala; ligger huset i en annan tidszon än telefonen visas tidszonen
• Utsålda och inställda konserter markeras när konserthuset publicerar det
• Fungerar utan nät med den senast hämtade listan
• Finns på 18 språk

Appen omfattar klassisk musik och jazz på ett urval större konserthus och festivaler, inte alla scener i Europa, och några konserthus kalendrar går inte att läsa in automatiskt. Kontrollera alltid tid och plats hos konserthuset innan du köper biljett.

Ingen reklam, inga konton och ingen spårning."""),
"da-DK": ('Dansk',
 'Koncerter i Europas koncerthuse, jazzklubber og festivaler – i én liste.',
 """Se, hvad der spiller i Europas koncerthuse, hos orkestrene, på jazzklubberne og musikfestivalerne – samlet ét sted, fra i dag og frem.

European Concert Halls samler programmerne fra koncerthuse og festivaler i hele Europa, fra Berliner Philharmonie, Elbphilharmonie og Wigmore Hall til Wien, Zürich, Amsterdam, Bruxelles, Paris, Lissabon, Stockholm og Oslo. Listen opdateres hver dag fra koncerthusenes egne hjemmesider.

• Vælg by – skriv Wien, Vienna eller Вена, appen forstår dem alle
• Vælg en startdato og se, hvad der spiller fra da af
• Filtrér efter koncerthus og genre: orkester, kammermusik, recital, kor og sang, opera i koncertform, jazz og familiekoncerter
• Søg på koncertens titel, koncerthus eller by
• Tryk på en koncert for at læse mere på koncerthusets egen side, eller gå direkte til billetkøbet
• Føj en koncert til kalenderen med ét tryk
• Tiderne er altid lokale; ligger huset i en anden tidszone end telefonen, vises tidszonen
• Udsolgte og aflyste koncerter markeres, når koncerthuset offentliggør det
• Virker uden net med den senest hentede liste
• Findes på 18 sprog

Appen omfatter klassisk musik og jazz i et udvalg af større koncerthuse og festivaler, ikke alle scener i Europa, og nogle koncerthuses kalendere kan ikke indlæses automatisk. Kontrollér altid tid og sted hos koncerthuset, før du køber billet.

Ingen reklamer, ingen konti og ingen sporing."""),
"no-NO": ('Norsk (bokmål)',
 'Konserter i Europas konserthus, jazzklubber og festivaler – i én liste.',
 """Se hva som spilles i Europas konserthus, hos orkestrene, på jazzklubbene og musikkfestivalene – samlet på ett sted, fra i dag og fremover.

European Concert Halls samler programmene fra konserthus og festivaler i hele Europa, fra Berliner Philharmonie, Elbphilharmonie og Wigmore Hall til Wien, Zürich, Amsterdam, Brussel, Paris, Lisboa, Stockholm og Oslo. Listen oppdateres hver dag fra konserthusenes egne nettsider.

• Velg by – skriv Wien, Vienna eller Вена, appen forstår alle
• Velg en startdato og se hva som spilles fra da av
• Filtrer på konserthus og sjanger: orkester, kammermusikk, recital, kor og sang, opera i konsertform, jazz og familiekonserter
• Søk på konserttittel, konserthus eller sted
• Trykk på en konsert for å lese mer på konserthusets egen side, eller gå rett til billettkjøpet
• Legg en konsert i kalenderen med ett trykk
• Tidene er alltid lokale; ligger huset i en annen tidssone enn telefonen, vises tidssonen
• Utsolgte og avlyste konserter markeres når konserthuset publiserer det
• Virker uten nett med den sist hentede listen
• Finnes på 18 språk

Appen omfatter klassisk musikk og jazz i et utvalg større konserthus og festivaler, ikke alle scener i Europa, og kalenderne til noen konserthus kan ikke leses inn automatisk. Sjekk alltid tid og sted hos konserthuset før du kjøper billett.

Ingen reklame, ingen kontoer og ingen sporing."""),
"fi-FI": ('Suomi',
 'Konsertit Euroopan konserttitaloissa, jazzklubeilla ja festivaaleilla.',
 """Katso, mitä Euroopan konserttitaloissa, orkestereilla, jazzklubeilla ja musiikkifestivaaleilla on ohjelmassa – kaikki yhdessä paikassa tästä päivästä eteenpäin.

European Concert Halls kokoaa konserttitalojen ja festivaalien ohjelmat koko Euroopasta: Berliner Philharmoniesta, Elbphilharmoniesta ja Wigmore Hallista Wieniin, Zürichiin, Amsterdamiin, Brysseliin, Pariisiin, Lissaboniin, Tukholmaan ja Osloon. Lista päivittyy joka päivä konserttitalojen omilta verkkosivuilta.

• Valitse kaupunki – kirjoita Wien, Vienna tai Вена, sovellus ymmärtää ne kaikki
• Valitse aloituspäivä ja näe, mitä siitä eteenpäin on ohjelmassa
• Suodata konserttitalon ja lajityypin mukaan: orkesteri, kamarimusiikki, resitaali, kuoro ja laulu, konserttiooppera, jazz ja perhekonsertit
• Hae konsertin nimellä, konserttitalolla tai paikkakunnalla
• Napauta konserttia lukeaksesi lisää konserttitalon omalta sivulta tai siirry suoraan lippukauppaan
• Lisää konsertti kalenteriin yhdellä napautuksella
• Ajat ovat aina paikallisia; jos talo on eri aikavyöhykkeellä kuin puhelin, aikavyöhyke näytetään
• Loppuunmyydyt ja peruutetut konsertit merkitään, kun konserttitalo julkaisee tiedon
• Toimii ilman verkkoa viimeksi ladatulla listalla
• Saatavilla 18 kielellä

Sovellus kattaa klassisen musiikin ja jazzin valikoiduissa suuremmissa konserttitaloissa ja festivaaleilla, ei kaikkia Euroopan näyttämöitä, eikä kaikkien konserttitalojen kalentereita voida lukea automaattisesti. Tarkista aina aika ja paikka konserttitalolta ennen lipun ostamista.

Ei mainoksia, ei tilejä eikä seurantaa."""),
"is-IS": ('Íslenska',
 'Tónleikar í tónlistarhúsum, djassklúbbum og á hátíðum Evrópu – á einum lista.',
 """Sjáðu hvað er á dagskrá í tónlistarhúsum Evrópu, hjá hljómsveitum, á djassklúbbum og tónlistarhátíðum – allt á einum stað, frá deginum í dag og áfram.

European Concert Halls safnar saman dagskrá tónlistarhúsa og hátíða um alla Evrópu, frá Berliner Philharmonie, Elbphilharmonie og Wigmore Hall til Vínar, Zürich, Amsterdam, Brussel, Parísar, Lissabon, Stokkhólms og Óslóar. Listinn er uppfærður daglega af vefsíðum tónlistarhúsanna.

• Veldu borg – skrifaðu Vín, Wien eða Вена, appið skilur það allt
• Veldu upphafsdag og sjáðu hvað er á dagskrá frá þeim degi
• Síaðu eftir tónlistarhúsi og tegund: hljómsveit, kammertónlist, einleikur, kór og söngur, ópera í tónleikaformi, djass og fjölskyldutónleikar
• Leitaðu eftir heiti tónleika, tónlistarhúsi eða stað
• Ýttu á tónleika til að lesa meira á síðu tónlistarhússins eða farðu beint í miðasöluna
• Bættu tónleikum við dagatalið með einni snertingu
• Tímar eru alltaf staðartímar; sé húsið á öðru tímabelti en síminn er tímabeltið sýnt
• Uppseldir og aflýstir tónleikar eru merktir þegar tónlistarhúsið birtir það
• Virkar án nettengingar með síðast sótta listanum
• Fáanlegt á 18 tungumálum

Appið nær yfir klassíska tónlist og djass í úrvali stærri tónlistarhúsa og hátíða, ekki öll svið í Evrópu, og ekki er hægt að lesa dagatöl sumra húsa sjálfkrafa. Athugaðu alltaf tíma og stað hjá tónlistarhúsinu áður en þú kaupir miða.

Engar auglýsingar, engir aðgangar og engin rakning."""),
"de-DE": ('Deutsch',
 'Konzerte in Europas Konzerthäusern, Jazzclubs und Festivals – in einer Liste.',
 """Sehen Sie, was in Europas Konzerthäusern, bei den Orchestern, in Jazzclubs und bei Musikfestivals auf dem Programm steht – an einem Ort, ab heute.

European Concert Halls bündelt die Programme von Konzerthäusern und Festivals in ganz Europa, von der Berliner Philharmonie, der Elbphilharmonie und der Wigmore Hall bis Wien, Zürich, Amsterdam, Brüssel, Paris, Lissabon, Stockholm und Oslo. Die Liste wird täglich von den Websites der Konzerthäuser aktualisiert.

• Stadt wählen – Wien, Vienna oder Вена, die App versteht alles
• Startdatum wählen und sehen, was ab dann gespielt wird
• Nach Konzerthaus und Genre filtern: Orchester, Kammermusik, Recital, Chor und Gesang, konzertante Oper, Jazz und Familienkonzerte
• Nach Konzerttitel, Konzerthaus oder Ort suchen
• Auf ein Konzert tippen, um auf der Seite des Konzerthauses mehr zu lesen, oder direkt zum Kartenkauf
• Ein Konzert mit einem Tipp in den Kalender übernehmen
• Uhrzeiten sind immer Ortszeit; liegt ein Haus in einer anderen Zeitzone als das Telefon, wird die Zeitzone angezeigt
• Ausverkaufte und abgesagte Konzerte werden markiert, wenn das Konzerthaus es veröffentlicht
• Funktioniert offline mit der zuletzt geladenen Liste
• In 18 Sprachen verfügbar

Die App umfasst klassische Musik und Jazz in einer Auswahl größerer Konzerthäuser und Festivals, nicht jede Bühne Europas, und die Spielpläne mancher Häuser lassen sich nicht automatisch einlesen. Prüfen Sie Zeit und Ort immer beim Konzerthaus, bevor Sie Karten kaufen.

Keine Werbung, keine Konten und kein Tracking."""),
"fr-FR": ('Français',
 "Les concerts des salles, clubs de jazz et festivals d'Europe – en une liste.",
 """Découvrez l'affiche des salles de concert, des orchestres, des clubs de jazz et des festivals de musique d'Europe – réunie en un seul endroit, à partir d'aujourd'hui.

European Concert Halls rassemble les programmes de salles de concert et de festivals de toute l'Europe, de la Berliner Philharmonie, de l'Elbphilharmonie et du Wigmore Hall à Vienne, Zurich, Amsterdam, Bruxelles, Paris, Lisbonne, Stockholm et Oslo. La liste est mise à jour chaque jour à partir des sites des salles.

• Choisissez une ville – tapez Vienne, Wien ou Вена, l'application les comprend toutes
• Choisissez une date de début et voyez ce qui se joue à partir de ce jour
• Filtrez par salle et par genre : orchestre, musique de chambre, récital, chœur et voix, opéra en version de concert, jazz et concerts en famille
• Recherchez par titre du concert, salle ou ville
• Touchez un concert pour en savoir plus sur le site de la salle, ou allez directement à la billetterie
• Ajoutez un concert à votre agenda d'un seul geste
• Les horaires sont toujours en heure locale ; si la salle est dans un autre fuseau que votre téléphone, le fuseau est indiqué
• Les concerts complets et annulés sont signalés lorsque la salle le publie
• Fonctionne hors ligne avec la dernière liste téléchargée
• Disponible en 18 langues

L'application couvre la musique classique et le jazz dans une sélection de grandes salles et de festivals, pas toutes les scènes d'Europe, et les programmes de certaines salles ne peuvent pas être lus automatiquement. Vérifiez toujours l'heure et le lieu auprès de la salle avant d'acheter des billets.

Pas de publicité, pas de compte et pas de pistage."""),
"it-IT": ('Italiano',
 "I concerti di sale, jazz club e festival d'Europa – in un'unica lista.",
 """Scopri il cartellone delle sale da concerto, delle orchestre, dei jazz club e dei festival musicali d'Europa – tutto in un unico posto, da oggi in poi.

European Concert Halls riunisce i programmi di sale da concerto e festival di tutta Europa, dalla Berliner Philharmonie, dall'Elbphilharmonie e dalla Wigmore Hall a Vienna, Zurigo, Amsterdam, Bruxelles, Parigi, Lisbona, Stoccolma e Oslo. La lista viene aggiornata ogni giorno dai siti delle sale.

• Scegli una città – scrivi Vienna, Wien o Вена, l'app le capisce tutte
• Scegli una data di inizio e guarda cosa c'è in programma da quel giorno
• Filtra per sala e per genere: orchestra, musica da camera, recital, coro e voce, opera in forma di concerto, jazz e concerti per famiglie
• Cerca per titolo del concerto, sala o città
• Tocca un concerto per saperne di più sul sito della sala o vai direttamente alla biglietteria
• Aggiungi un concerto al calendario con un tocco
• Gli orari sono sempre locali; se la sala è in un altro fuso orario rispetto al telefono, il fuso viene indicato
• I concerti esauriti e annullati sono segnalati quando la sala lo pubblica
• Funziona offline con l'ultima lista scaricata
• Disponibile in 18 lingue

L'app comprende musica classica e jazz in una selezione di grandi sale e festival, non tutti i palcoscenici d'Europa, e i calendari di alcune sale non possono essere letti automaticamente. Verifica sempre orario e luogo con la sala prima di acquistare i biglietti.

Niente pubblicità, niente account e nessun tracciamento."""),
"es-ES": ('Español',
 'Conciertos en salas, clubes de jazz y festivales de Europa, en una lista.',
 """Descubre qué hay en cartel en las salas de conciertos, orquestas, clubes de jazz y festivales de música de Europa, todo en un mismo lugar, a partir de hoy.

European Concert Halls reúne la programación de salas de conciertos y festivales de toda Europa, desde la Filarmónica de Berlín, la Elbphilharmonie y el Wigmore Hall hasta Viena, Zúrich, Ámsterdam, Bruselas, París, Lisboa, Madrid, Estocolmo y Oslo. La lista se actualiza cada día a partir de los sitios web de las salas.

• Elige una ciudad: escribe Viena, Wien o Вена, la aplicación las entiende todas
• Elige una fecha de inicio y mira qué hay en cartel desde ese día
• Filtra por sala y por género: orquesta, música de cámara, recital, coro y voz, ópera en versión de concierto, jazz y conciertos en familia
• Busca por título del concierto, sala o ciudad
• Toca un concierto para leer más en la página de la sala o ve directamente a la venta de entradas
• Añade un concierto al calendario con un toque
• Las horas son siempre locales; si la sala está en otra zona horaria que tu teléfono, se indica la zona
• Los conciertos agotados y cancelados se marcan cuando la sala lo publica
• Funciona sin conexión con la última lista descargada
• Disponible en 18 idiomas

La aplicación cubre música clásica y jazz en una selección de grandes salas y festivales, no todos los escenarios de Europa, y la programación de algunas salas no se puede leer automáticamente. Comprueba siempre la hora y el lugar con la sala antes de comprar entradas.

Sin publicidad, sin cuentas y sin seguimiento."""),
"pt-PT": ('Português',
 'Concertos em salas, clubes de jazz e festivais da Europa – numa só lista.',
 """Veja o que está em cartaz nas salas de concertos, orquestras, clubes de jazz e festivais de música da Europa – tudo num só lugar, a partir de hoje.

European Concert Halls reúne a programação de salas de concertos e festivais de toda a Europa, da Filarmónica de Berlim, da Elbphilharmonie e do Wigmore Hall a Viena, Zurique, Amesterdão, Bruxelas, Paris, Lisboa, Estocolmo e Oslo. A lista é atualizada todos os dias a partir dos sites das salas.

• Escolha uma cidade – escreva Viena, Wien ou Вена, a aplicação percebe todas
• Escolha uma data de início e veja o que está em cartaz a partir desse dia
• Filtre por sala e por género: orquestra, música de câmara, recital, coro e voz, ópera em versão de concerto, jazz e concertos para famílias
• Pesquise pelo título do concerto, sala ou cidade
• Toque num concerto para saber mais na página da sala ou vá diretamente à bilheteira
• Adicione um concerto ao calendário com um toque
• As horas são sempre locais; se a sala estiver noutro fuso horário que o telemóvel, o fuso é indicado
• Concertos esgotados e cancelados são assinalados quando a sala o publica
• Funciona sem ligação com a última lista transferida
• Disponível em 18 idiomas

A aplicação abrange música clássica e jazz numa seleção de grandes salas e festivais, não todos os palcos da Europa, e a programação de algumas salas não pode ser lida automaticamente. Confirme sempre a hora e o local junto da sala antes de comprar bilhetes.

Sem publicidade, sem contas e sem rastreio."""),
"nl-NL": ('Nederlands',
 'Concerten in Europese concertzalen, jazzclubs en festivals – in één lijst.',
 """Zie wat er speelt in de concertzalen, bij de orkesten, in jazzclubs en op muziekfestivals van Europa – op één plek, vanaf vandaag.

European Concert Halls bundelt de programma's van concertzalen en festivals in heel Europa, van de Berliner Philharmonie, de Elbphilharmonie en de Wigmore Hall tot Wenen, Zürich, Amsterdam, Utrecht, Brussel, Brugge, Parijs, Lissabon, Stockholm en Oslo. De lijst wordt elke dag bijgewerkt vanaf de websites van de concertzalen.

• Kies een stad – typ Wenen, Wien of Вена, de app begrijpt ze allemaal
• Kies een begindatum en zie wat er vanaf dan speelt
• Filter op concertzaal en genre: orkest, kamermuziek, recital, koor en zang, opera in concertvorm, jazz en familieconcerten
• Zoek op concerttitel, concertzaal of plaats
• Tik op een concert om meer te lezen op de pagina van de concertzaal, of ga direct naar de kaartverkoop
• Zet een concert met één tik in je agenda
• Tijden zijn altijd lokaal; ligt een zaal in een andere tijdzone dan je telefoon, dan staat de tijdzone erbij
• Uitverkochte en geannuleerde concerten worden gemarkeerd als de zaal dat publiceert
• Werkt offline met de laatst opgehaalde lijst
• Beschikbaar in 18 talen

De app omvat klassieke muziek en jazz in een selectie grotere concertzalen en festivals, niet elk podium in Europa, en de agenda's van sommige zalen kunnen niet automatisch worden gelezen. Controleer altijd tijd en plaats bij de concertzaal voordat je kaartjes koopt.

Geen advertenties, geen accounts en geen tracking."""),
"pl-PL": ('Polski',
 'Koncerty w salach, klubach jazzowych i na festiwalach w całej Europie.',
 """Sprawdź, co grają europejskie sale koncertowe, orkiestry, kluby jazzowe i festiwale muzyczne – wszystko w jednym miejscu, od dziś.

European Concert Halls zbiera programy sal koncertowych i festiwali z całej Europy: od Berliner Philharmonie, Elbphilharmonie i Wigmore Hall po Wiedeń, Zurych, Amsterdam, Brukselę, Paryż, Lizbonę, Sztokholm, Oslo i Filharmonię Narodową w Warszawie. Lista jest codziennie aktualizowana na podstawie stron sal.

• Wybierz miasto – wpisz Wiedeń, Wien lub Вена, aplikacja rozumie wszystkie
• Wybierz datę początkową i zobacz, co jest grane od tego dnia
• Filtruj według sali i gatunku: orkiestra, muzyka kameralna, recital, chór i głos, opera w wersji koncertowej, jazz i koncerty rodzinne
• Szukaj według tytułu koncertu, sali lub miasta
• Dotknij koncertu, aby przeczytać więcej na stronie sali, lub przejdź od razu do kasy biletowej
• Dodaj koncert do kalendarza jednym dotknięciem
• Godziny są zawsze lokalne; gdy sala leży w innej strefie czasowej niż telefon, strefa jest pokazywana
• Koncerty wyprzedane i odwołane są oznaczane, gdy sala to opublikuje
• Działa offline z ostatnio pobraną listą
• Dostępna w 18 językach

Aplikacja obejmuje muzykę klasyczną i jazz w wybranych większych salach i na festiwalach, nie wszystkie sceny w Europie, a kalendarzy niektórych sal nie da się odczytać automatycznie. Zawsze sprawdź godzinę i miejsce w sali przed zakupem biletów.

Bez reklam, bez kont i bez śledzenia."""),
"cs-CZ": ('Čeština',
 'Koncerty v evropských sálech, jazzových klubech a na festivalech – v jednom.',
 """Podívejte se, co hrají evropské koncertní sály, orchestry, jazzové kluby a hudební festivaly – vše na jednom místě, ode dneška.

European Concert Halls shromažďuje programy koncertních sálů a festivalů z celé Evropy, od Berliner Philharmonie, Elbphilharmonie a Wigmore Hall po Vídeň, Curych, Amsterdam, Brusel, Paříž, Lisabon, Stockholm, Oslo a Českou filharmonii v Praze. Seznam se každý den aktualizuje z webů sálů.

• Vyberte město – napište Vídeň, Wien nebo Вена, aplikace rozumí všem
• Vyberte počáteční datum a podívejte se, co se hraje od toho dne
• Filtrujte podle sálu a žánru: orchestr, komorní hudba, recitál, sbor a zpěv, opera v koncertním provedení, jazz a rodinné koncerty
• Hledejte podle názvu koncertu, sálu nebo města
• Klepněte na koncert a přečtěte si víc na stránce sálu, nebo přejděte rovnou k nákupu vstupenek
• Přidejte koncert do kalendáře jedním klepnutím
• Časy jsou vždy místní; leží-li sál v jiném časovém pásmu než telefon, pásmo se zobrazí
• Vyprodané a zrušené koncerty jsou označeny, když je sál zveřejní
• Funguje bez připojení s naposledy staženým seznamem
• K dispozici v 18 jazycích

Aplikace zahrnuje klasickou hudbu a jazz ve výběru větších koncertních sálů a festivalů, ne všechna pódia v Evropě, a programy některých sálů nelze načíst automaticky. Před nákupem vstupenek si vždy ověřte čas a místo u pořadatele.

Bez reklam, bez účtů a bez sledování."""),
"hu-HU": ('Magyar',
 'Koncertek Európa koncerttermeiben, jazzklubjaiban és fesztiváljain.',
 """Nézze meg, mit játszanak Európa koncerttermeiben, zenekarainál, jazzklubjaiban és zenei fesztiváljain – egy helyen, mától kezdve.

A European Concert Halls összegyűjti a koncerttermek és fesztiválok műsorát egész Európából, a Berliner Philharmonie-tól, az Elbphilharmonie-tól és a Wigmore Halltól Bécsig, Zürichig, Amszterdamig, Brüsszelig, Párizsig, Lisszabonig, Stockholmig és Oslóig. A lista naponta frissül a koncerttermek saját honlapjairól.

• Válasszon várost – írja be: Bécs, Wien vagy Вена, az alkalmazás mindet érti
• Válasszon kezdő dátumot, és nézze meg, mi szerepel onnantól a műsoron
• Szűrjön koncertterem és műfaj szerint: zenekari, kamarazene, szólóest, kórus és ének, koncertszerű opera, jazz és családi koncertek
• Keressen a koncert címe, a koncertterem vagy a város alapján
• Koppintson egy koncertre, hogy többet olvasson a koncertterem oldalán, vagy lépjen egyenesen a jegyvásárláshoz
• Egy koppintással felveheti a koncertet a naptárába
• Az időpontok mindig helyi idő szerint értendők; ha a terem más időzónában van, mint a telefon, az időzóna is látszik
• A teltházas és elmaradó koncertek jelölve vannak, ha a koncertterem közzéteszi
• Kapcsolat nélkül is működik a legutóbb letöltött listával
• 18 nyelven érhető el

Az alkalmazás nagyobb koncerttermek és fesztiválok válogatásának klasszikus és jazzkoncertjeit tartalmazza, nem Európa összes színpadát, és néhány terem műsora nem olvasható be automatikusan. Jegyvásárlás előtt mindig ellenőrizze az időpontot és a helyszínt a koncertteremnél.

Nincs reklám, nincs fiók és nincs nyomkövetés."""),
"uk": ('Українська', 'Концерти в залах, джаз-клубах і на фестивалях Європи – в одному списку.', 'Дізнайтеся, що відбувається в концертних залах, в оркестрів, у джаз-клубах і на музичних фестивалях Європи – усе в одному місці, починаючи з сьогодні.\n\nEuropean Concert Halls збирає програми концертних залів і фестивалів з усієї Європи: від Berliner Philharmonie, Ельбської філармонії та Вігмор-холу до Відня, Цюриха, Амстердама, Брюсселя, Парижа, Лісабона, Стокгольма й Осло. Список щодня оновлюється з сайтів самих залів.\n\n• Виберіть місто – введіть Відень, Wien або Vienna, застосунок розуміє всі варіанти\n• Виберіть початкову дату й подивіться, що відбувається з цього дня\n• Фільтруйте за залом і жанром: оркестрова музика, камерна музика, сольний концерт, хор і вокал, опера в концертному виконанні, джаз і сімейні концерти\n• Шукайте за назвою концерту, залом або містом\n• Торкніться концерту, щоб дізнатися більше на сайті залу, або одразу перейдіть до купівлі квитків\n• Додавайте концерт до календаря одним дотиком\n• Час завжди місцевий; якщо зал розташований в іншому часовому поясі, ніж телефон, пояс зазначається\n• Розпродані та скасовані концерти позначаються, коли зал про це повідомляє\n• Працює без мережі з останнім завантаженим списком\n• Доступно 18 мовами\n\nЗастосунок охоплює класичну музику та джаз у добірці великих концертних залів і фестивалів, а не всі сцени Європи, і афіші деяких залів неможливо зчитати автоматично. Перед купівлею квитків завжди перевіряйте час і місце проведення в залі.\n\nБез реклами, без облікових записів і без стеження.'),
"tr-TR": ('Türkçe',
 "Avrupa'nın konser salonları, caz kulüpleri ve festivallerindeki konserler.",
 """Avrupa'nın konser salonlarında, orkestralarında, caz kulüplerinde ve müzik festivallerinde neler olduğunu görün – bugünden itibaren tek bir yerde.

European Concert Halls, Avrupa'nın dört bir yanındaki konser salonlarının ve festivallerin programlarını bir araya getirir: Berliner Philharmonie, Elbphilharmonie ve Wigmore Hall'dan Viyana, Zürih, Amsterdam, Brüksel, Paris, Lizbon, Stockholm ve Oslo'ya. Liste her gün salonların kendi web sitelerinden güncellenir.

• Bir şehir seçin – Viyana, Wien ya da Вена yazın, uygulama hepsini anlar
• Bir başlangıç tarihi seçin ve o günden itibaren neler olduğunu görün
• Salona ve türe göre filtreleyin: orkestra, oda müziği, resital, koro ve vokal, konser formunda opera, caz ve aile konserleri
• Konser adına, salona ya da şehre göre arayın
• Salonun kendi sayfasında daha fazlasını okumak için bir konsere dokunun ya da doğrudan bilet satışına gidin
• Bir konseri tek dokunuşla takviminize ekleyin
• Saatler her zaman yereldir; salon telefonunuzdan farklı bir saat dilimindeyse saat dilimi gösterilir
• Tükenen ve iptal edilen konserler, salon yayımladığında işaretlenir
• En son indirilen listeyle çevrimdışı çalışır
• 18 dilde kullanılabilir

Uygulama, Avrupa'daki her sahneyi değil, daha büyük konser salonları ve festivallerden bir seçkideki klasik müzik ve caz konserlerini kapsar; bazı salonların takvimleri otomatik olarak okunamamaktadır. Bilet almadan önce saati ve yeri her zaman salondan kontrol edin.

Reklam, hesap ve izleme yok."""),
}

# Villkoren (Google kräver att de framgår): tre dygns provperiod, sedan ett engångsköp i Google Play.
TRIAL = {
 "en-GB": "Try the app for three days. After that it is unlocked for good with a one-time purchase in Google Play; without a purchase it stops working when the trial period ends.",
 "sv-SE": "Prova appen i tre dygn. Sedan låses den upp för alltid med ett engångsköp i Google Play; utan köp slutar den fungera när provperioden är slut.",
 "da-DK": "Prøv appen i tre døgn. Derefter låses den op for altid med et engangskøb i Google Play; uden køb holder den op med at virke, når prøveperioden er slut.",
 "no-NO": "Prøv appen i tre døgn. Deretter låses den opp for godt med et engangskjøp i Google Play; uten kjøp slutter den å virke når prøveperioden er over.",
 "fi-FI": "Kokeile sovellusta kolme päivää. Sen jälkeen se avataan pysyvästi kertaostolla Google Playssa; ilman ostoa se lakkaa toimimasta, kun kokeilujakso päättyy.",
 "is-IS": "Prófaðu appið í þrjá daga. Eftir það er það opnað til frambúðar með stakri greiðslu í Google Play; án kaupa hættir það að virka þegar prufutímanum lýkur.",
 "de-DE": "Teste die App drei Tage lang. Danach wird sie mit einem einmaligen Kauf in Google Play dauerhaft freigeschaltet; ohne Kauf funktioniert sie nach Ende des Testzeitraums nicht mehr.",
 "fr-FR": "Essayez l'application pendant trois jours. Elle se débloque ensuite pour de bon avec un achat unique dans Google Play ; sans achat, elle cesse de fonctionner à la fin de la période d'essai.",
 "it-IT": "Prova l'app per tre giorni. Poi si sblocca per sempre con un acquisto unico su Google Play; senza acquisto smette di funzionare alla fine del periodo di prova.",
 "es-ES": "Prueba la app durante tres días. Después se desbloquea para siempre con una compra única en Google Play; sin compra, deja de funcionar cuando termina el periodo de prueba.",
 "pt-PT": "Experimente a app durante três dias. Depois é desbloqueada para sempre com uma compra única no Google Play; sem compra, deixa de funcionar quando o período de teste termina.",
 "nl-NL": "Probeer de app drie dagen. Daarna ontgrendel je hem voorgoed met een eenmalige aankoop in Google Play; zonder aankoop werkt hij niet meer zodra de proefperiode voorbij is.",
 "pl-PL": "Wypróbuj aplikację przez trzy dni. Potem odblokujesz ją na stałe jednorazowym zakupem w Google Play; bez zakupu przestanie działać po zakończeniu okresu próbnego.",
 "cs-CZ": "Vyzkoušejte aplikaci tři dny. Poté ji natrvalo odemknete jednorázovým nákupem v Google Play; bez nákupu přestane fungovat po skončení zkušebního období.",
 "hu-HU": "Próbáld ki az alkalmazást három napig. Utána egyszeri vásárlással véglegesen feloldható a Google Playen; vásárlás nélkül a próbaidőszak végén leáll.",
 "uk": 'Спробуйте застосунок протягом трьох днів. Після цього його можна розблокувати назавжди разовою покупкою в Google Play; без покупки він перестане працювати після завершення пробного періоду.',
 "tr-TR": "Uygulamayı üç gün deneyin. Ardından Google Play'de tek seferlik bir satın alma ile kalıcı olarak kilidi açılır; satın alınmazsa deneme süresi bitince çalışmayı durdurur.",
}
# Nya funktioner (version 1.1): fyra punkter som läggs in efter punkten om att lägga in i kalendern.
FEATURES = {
 "en-GB": ("Map with all the concert halls – tap one to see what is on there",
           "Near me: concerts within 50 km of where you are; your location stays on the phone",
           "Save concerts with the star and get a reminder the evening before or two hours before",
           "Home screen widget with the concerts near you (within 50 km), or in a country you choose"),
 "sv-SE": ("Karta med alla konserthus – tryck på ett för att se vad som spelas där",
           "Nära mig: konserter inom 50 km från där du är; positionen stannar i telefonen",
           "Spara konserter med stjärnan och få en påminnelse kvällen före eller två timmar före",
           "Widget för hemskärmen med konserterna nära dig (inom 50 km) eller i ett land du väljer"),
 "da-DK": ("Kort med alle koncerthusene – tryk på et for at se, hvad der spiller der",
           "Nær mig: koncerter inden for 50 km fra, hvor du er; din position bliver på telefonen",
           "Gem koncerter med stjernen og få en påmindelse aftenen før eller to timer før",
           "Widget til startskærmen med koncerterne nær dig (inden for 50 km) eller i et land, du vælger"),
 "no-NO": ("Kart med alle konserthusene – trykk på ett for å se hva som spilles der",
           "Nær meg: konserter innenfor 50 km fra der du er; posisjonen blir på telefonen",
           "Lagre konserter med stjernen og få en påminnelse kvelden før eller to timer før",
           "Widget for startskjermen med konsertene nær deg (innenfor 50 km) eller i et land du velger"),
 "fi-FI": ("Kartta, jossa ovat kaikki konserttitalot – napauta taloa nähdäksesi sen ohjelman",
           "Lähelläni: konsertit 50 km:n säteellä sijainnistasi; sijainti pysyy puhelimessa",
           "Tallenna konsertteja tähdellä ja saat muistutuksen edellisenä iltana tai kaksi tuntia ennen",
           "Aloitusnäytön widget, jossa näkyvät lähelläsi (50 km:n säteellä) tai valitsemassasi maassa olevat konsertit"),
 "is-IS": ("Kort með öllum tónlistarhúsunum – ýttu á eitt til að sjá hvað er á dagskrá þar",
           "Nálægt mér: tónleikar innan 50 km frá þér; staðsetningin verður eftir í símanum",
           "Vistaðu tónleika með stjörnunni og fáðu áminningu kvöldið áður eða tveimur tímum áður",
           "Græja á heimaskjáinn með tónleikum nálægt þér (innan 50 km) eða í landi sem þú velur"),
 "de-DE": ("Karte mit allen Konzerthäusern – tippe auf eines, um zu sehen, was dort gespielt wird",
           "In meiner Nähe: Konzerte im Umkreis von 50 km; dein Standort bleibt auf dem Telefon",
           "Speichere Konzerte mit dem Stern und erhalte eine Erinnerung am Abend vorher oder zwei Stunden vorher",
           "Widget für den Startbildschirm mit den Konzerten in deiner Nähe (im Umkreis von 50 km) oder in einem Land deiner Wahl"),
 "fr-FR": ("Carte de toutes les salles de concert – touchez-en une pour voir ce qui s'y joue",
           "Près de moi : les concerts dans un rayon de 50 km ; votre position reste sur le téléphone",
           "Enregistrez des concerts avec l'étoile et recevez un rappel la veille au soir ou deux heures avant",
           "Widget pour l'écran d'accueil avec les concerts près de vous (à moins de 50 km) ou dans le pays de votre choix"),
 "it-IT": ("Mappa con tutte le sale da concerto – toccane una per vedere cosa va in scena",
           "Vicino a me: concerti entro 50 km da dove sei; la tua posizione resta sul telefono",
           "Salva i concerti con la stella e ricevi un promemoria la sera prima o due ore prima",
           "Widget per la schermata Home con i concerti vicino a te (entro 50 km) o in un paese a tua scelta"),
 "es-ES": ("Mapa con todas las salas de conciertos: toca una para ver qué se programa allí",
           "Cerca de mí: conciertos a menos de 50 km de donde estás; tu ubicación se queda en el teléfono",
           "Guarda conciertos con la estrella y recibe un recordatorio la tarde anterior o dos horas antes",
           "Widget para la pantalla de inicio con los conciertos cerca de ti (a menos de 50 km) o en el país que elijas"),
 "pt-PT": ("Mapa com todas as salas de concertos – toque numa para ver o que está programado",
           "Perto de mim: concertos num raio de 50 km; a sua localização fica no telemóvel",
           "Guarde concertos com a estrela e receba um lembrete na véspera à noite ou duas horas antes",
           "Widget para o ecrã principal com os concertos perto de si (num raio de 50 km) ou num país à sua escolha"),
 "nl-NL": ("Kaart met alle concertzalen – tik op een zaal om te zien wat er speelt",
           "In de buurt: concerten binnen 50 km van waar je bent; je locatie blijft op de telefoon",
           "Bewaar concerten met de ster en krijg een herinnering de avond ervoor of twee uur ervoor",
           "Widget voor het beginscherm met de concerten bij jou in de buurt (binnen 50 km) of in een land naar keuze"),
 "pl-PL": ("Mapa wszystkich sal koncertowych – dotknij sali, aby zobaczyć, co w niej grają",
           "W pobliżu: koncerty w promieniu 50 km od Ciebie; Twoja lokalizacja zostaje w telefonie",
           "Zapisuj koncerty gwiazdką i dostawaj przypomnienie wieczorem dzień wcześniej lub dwie godziny wcześniej",
           "Widżet na ekran główny z koncertami w pobliżu (w promieniu 50 km) lub w wybranym kraju"),
 "cs-CZ": ("Mapa všech koncertních sálů – klepnutím na sál uvidíte, co se v něm hraje",
           "V okolí: koncerty do 50 km od vás; vaše poloha zůstává v telefonu",
           "Ukládejte koncerty hvězdičkou a dostanete připomínku večer předem nebo dvě hodiny předem",
           "Widget na plochu s koncerty ve vašem okolí (do 50 km) nebo ve zvolené zemi"),
 "hu-HU": ("Térkép az összes koncertteremmel – koppints egyre, és látod, mit játszanak ott",
           "A közelemben: koncertek 50 km-en belül; a tartózkodási helyed a telefonon marad",
           "Mentsd el a koncerteket csillaggal, és kapj emlékeztetőt előző este vagy két órával előtte",
           "Kezdőképernyő-widget a közeledben (50 km-en belül) vagy a választott országban lévő koncertekkel"),
 "uk": ('Карта всіх концертних залів – торкніться залу, щоб побачити його афішу', 'Поруч зі мною: концерти в радіусі 50 км; ваше місцезнаходження залишається на телефоні', 'Зберігайте концерти зірочкою й отримуйте нагадування напередодні ввечері або за дві години', 'Віджет для головного екрана з найближчими концертами'),
 "tr-TR": ("Tüm konser salonlarının haritası – ne çaldığını görmek için birine dokunun",
           "Yakınımda: bulunduğunuz yere 50 km içindeki konserler; konumunuz telefonda kalır",
           "Konserleri yıldızla kaydedin, önceki akşam veya iki saat önce hatırlatma alın",
           "Yakınınızdaki (50 km içinde) veya seçtiğiniz ülkedeki konserleri gösteren ana ekran widget'ı"),
}

# App Store: samma villkor, men App Store i stället för Google Play, och att inget dras automatiskt (3.1.1).
STORE_APPLE = {
 "en-GB": ("in Google Play", "in the App Store"), "de-DE": ("in Google Play", "im App Store"),
 "fr-FR": ("dans Google Play", "dans l'App Store"), "it-IT": ("su Google Play", "sull'App Store"),
 "es-ES": ("en Google Play", "en el App Store"), "pt-PT": ("no Google Play", "na App Store"),
 "nl-NL": ("in Google Play", "in de App Store"), "fi-FI": ("Google Playssa", "App Storessa"),
 "hu-HU": ("a Google Playen", "az App Store-ban"), "tr-TR": ("Google Play'de", "App Store'da"),
}
NO_AUTO_CHARGE = {
 "en-GB": "Nothing is charged automatically.", "sv-SE": "Ingenting dras automatiskt.",
 "da-DK": "Der trækkes ikke noget automatisk.", "no-NO": "Ingenting trekkes automatisk.",
 "fi-FI": "Mitään ei veloiteta automaattisesti.", "is-IS": "Ekkert er gjaldfært sjálfkrafa.",
 "de-DE": "Es wird nichts automatisch abgebucht.", "fr-FR": "Rien n'est prélevé automatiquement.",
 "it-IT": "Non viene addebitato nulla automaticamente.", "es-ES": "No se cobra nada automáticamente.",
 "pt-PT": "Nada é cobrado automaticamente.", "nl-NL": "Er wordt niets automatisch afgeschreven.",
 "pl-PL": "Nic nie jest pobierane automatycznie.", "cs-CZ": "Nic se automaticky neúčtuje.",
 "hu-HU": "Semmit nem terhelünk automatikusan.", "uk": 'Нічого не списується автоматично.',
 "tr-TR": "Otomatik olarak hiçbir ücret alınmaz.",
}


def with_features(full: str, code: str) -> str:
    """Lägger in de nya punkterna efter den sjätte punkten (lägg in i kalendern)."""
    lines = full.split("\n")
    bullets = [i for i, l in enumerate(lines) if l.startswith("• ")]
    assert len(bullets) == 10, (code, len(bullets))
    at = bullets[5] + 1
    return "\n".join(lines[:at] + ["• " + f for f in FEATURES[code]] + lines[at:])


def apple_trial(code: str) -> str:
    a, b = STORE_APPLE.get(code, ("Google Play", "App Store"))
    t = TRIAL[code].replace(a, b).replace("Google Play", "App Store")
    return t + " " + NO_AUTO_CHARGE[code]

LIMITS = {"title": 30, "short": 80, "full": 4000}


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    problems = []
    out = ["# Google Play – butikstexter för European Concert Halls", "",
           "Klistra in under *Play Console → Väx → Butiksnärvaro → Huvudbutiksinfo*. Engelska (en-GB) är standardspråk;",
           "övriga läggs till under *Hantera översättningar → Lägg till egna översättningar*. Genereras av `listing.py`,",
           "som också kontrollerar Plays teckengränser (titel 30, kort beskrivning 80, fullständig beskrivning 4 000).", "",
           "Integritetspolicyns adress: https://github.com/Stalbin/european-concert-hall-performances/blob/main/PRIVACY.md", "",
           "Grafik: `icon-512.png` (appikon 512×512) och `feature-1024x500.png` (funktionsbild 1024×500) i den här mappen,",
           "gjorda av `gen_icon/play_graphics.py`. Skärmbilder från telefonen (minst 2) laddar du upp själv.", "",
           "## Datasäkerhet (Play Console → Policy → Appinnehåll → Datasäkerhet)", "",
           "- Samlar eller delar appen användardata? **Nej.** Appen hämtar en offentlig datafil och sparar filterval och sparade",
           "  konserter lokalt. Positionen (Nära mig) används bara i telefonen för att räkna avstånd och lämnar den aldrig,",
           "  så den räknas inte som insamlad. Om Play frågar varför appen har positionsbehörighet: \"Visa konserter",
           "  inom 50 km (Nära mig). Positionen behandlas bara på enheten och skickas aldrig; widgeten använder den senaste positionen, avrundad till ca 1 km och sparad bara i telefonen.\"",
           "- Notiser: används bara för påminnelser om konserter som användaren själv har sparat.",
           "- Kartbilderna (Android) hämtas från OpenFreeMap; ingen position skickas, bara vilket kartområde som visas.",
           "- Krypteras data under överföring? **Ja** (https till raw.githubusercontent.com).",
           "- Kan användare begära att data raderas? Ingen data samlas in; lokala inställningar raderas när appen avinstalleras.",
           "- Annonser: **Nej**. Målgrupp: alla åldrar, men appen riktar sig inte särskilt till barn.",
           "- Appåtkomst: alla funktioner är tillgängliga utan inloggning.",
           "- Köp i appen: ett engångsköp (produkt-id `unlock_app`) efter tre dygns provperiod; betalningen sköts av Google Play.", ""]
    for code, (lang, short, full) in L.items():
        full = with_features(full, code).rstrip() + "\n\n" + TRIAL[code]
        for key, text in (("title", TITLE), ("short", short), ("full", full)):
            if len(text) > LIMITS[key]:
                problems.append(f"{code} {key}: {len(text)} > {LIMITS[key]}")
        out += [f"## {lang} ({code})", "", f"**Appnamn** ({len(TITLE)} tecken)", "", "```", TITLE, "```", "",
                f"**Kort beskrivning** ({len(short)} tecken)", "", "```", short, "```", "",
                f"**Fullständig beskrivning** ({len(full)} tecken)", "", "```", full, "```", ""]
    open(os.path.join(here, "LISTING.md"), "w", encoding="utf-8").write("\n".join(out))
    write_appstore(here, problems)
    print(f"{len(L)} språk skrivna till play-store/LISTING.md")
    if problems:
        print("FÖR LÅNGT:", *problems, sep="\n  ")
        raise SystemExit(1)


# App Store-språk för Play-koderna (isländska finns inte i App Store Connect)
APPLE_LOCALE = {"en-GB": "English (U.K.) och English (U.S.)", "sv-SE": "Swedish", "da-DK": "Danish", "no-NO": "Norwegian",
                "fi-FI": "Finnish", "de-DE": "German", "fr-FR": "French", "it-IT": "Italian", "es-ES": "Spanish (Spain)",
                "pt-PT": "Portuguese (Portugal)", "nl-NL": "Dutch", "pl-PL": "Polish", "cs-CZ": "Czech", "hu-HU": "Hungarian",
                "uk": 'Ukrainian', "tr-TR": "Turkish"}


def write_appstore(here, problems):
    """APPSTORE.md: beskrivning och reklamtext för App Store Connect, med App Store i stället för Google Play."""
    out = ["# App Store – butikstexter för European Concert Halls", "",
           "Klistra in under *App Store Connect → appen → versionen → (språk)*. Genereras av `listing.py`.",
           "Gränser: namn 30, underrubrik 30, reklamtext 170, beskrivning 4 000 tecken. Isländska finns inte i App Store.",
           "Reklamtexten (Promotional Text) är den korta beskrivningen; den kan ändras utan ny granskning.", ""]
    for code, (lang, short, full) in L.items():
        if code not in APPLE_LOCALE:
            continue
        desc = with_features(full, code).rstrip() + "\n\n" + apple_trial(code)
        assert "Google" not in desc, code
        if len(desc) > 4000:
            problems.append(f"App Store {code}: {len(desc)} > 4000")
        if len(short) > 170:
            problems.append(f"App Store {code} reklamtext: {len(short)} > 170")
        out += [f"## {lang} – {APPLE_LOCALE[code]}", "", f"**Reklamtext** ({len(short)} tecken)", "", "```", short, "```", "",
                f"**Beskrivning** ({len(desc)} tecken)", "", "```", desc, "```", ""]
    open(os.path.join(here, "APPSTORE.md"), "w", encoding="utf-8").write("\n".join(out))
    print(f"{len(APPLE_LOCALE)} språk skrivna till play-store/APPSTORE.md")


if __name__ == "__main__":
    main()
