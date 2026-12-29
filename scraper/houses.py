"""Konserthus, orkestrar med egen sal, jazzscener och konsertfestivaler i Europa. Ordningen här är ordningen i appens filter.

Varje hus har sin egen tidszon ("tz"): alla datum och klockslag i datafilen gäller husets lokala tid,
och "från idag" räknas också i husets tid (både i hämtningen och i appen).

Hur huset hämtas (ett av):
  cards={...}      – programsidan i vanlig HTML, se sources/cards.py
  tnew="värd"      – biljettsystemet Tessitura (TNEW), se sources/tnew.py
  secutix="adress" – biljettsystemet Secutix, se sources/shared.py
  koobin="adress"  – biljettsystemet Koobin
  spektrix=(domän, kund) – biljettsystemet Spektrix (sources/concert_custom.py)
  custom=True      – en egen hämtare i sources/concert_custom.py (CUSTOM)
  annars           – den generella hämtaren (sources/generic.py, schema.org/JSON-LD) med calendar/detail/follow

Gemensamma fält:
  genre   – genre när inget annat framgår (Orkester för orkestrarnas egna serier, Jazz för jazzklubbar …)
  strict  – bara det som känns igen som klassiskt eller jazz tas med (för hus med mycket pop, standup m.m.)
  skip    – regex för sådant som inte ska med
  exclude/only – regex för titlar/länkar som inte ska med / måste finnas
Genrerna och vad som sorteras bort: sources/genres.py.
"""

CET = "Europe/Berlin"
UK = "Europe/London"

# Sådant som inte är konserter: rundvisningar, föredrag, kurser, presentkort m.m. (gäller alla hämtare)
_EXCL = (r"führung|fuehrung|guided tour|backstage|\btours?\b|rundvisning|omvisning|rondleiding|guidad tur|guidad visning|opastettu kierros|visite guidée|visita guiada|"
         r"gutschein|gift ?card|gift voucher|presentkort|gavekort|abonnement|subscription|season ticket|wahlabo|membership|"
         r"workshop|masterclass|meisterkurs|\bkurs\b|vortrag|lecture|\btalk\b|föredrag|symposium|"
         r"parking|parkering|garderob|cloakroom|\bdinner\b|brunch|\bquiz\b|yoga|ticket protection|prosecco|champagne|"
         r"glass of|\bprogramme\b|drinks? (package|voucher)|pre-?order|test event|donation|merch")


def H(hid, name, city, country, web, tz, season="året runt", **cfg):
    cfg.setdefault("exclude", _EXCL)
    return {"id": hid, "name": name, "city": city, "country": country, "web": web, "season": season,
            "tz": tz, "cfg": cfg}


_ALL = [
    # ------------------------------------------------------------ Tyskland
    H("berliner-philharmoniker", "Berliner Philharmoniker", "Berlin", "DE", "https://www.berliner-philharmoniker.de", CET,
      custom=True, genre="Orkester"),
    H("konzerthaus-berlin", "Konzerthaus Berlin", "Berlin", "DE", "https://www.konzerthaus.de", CET, strict=True,
      cards=dict(url="https://www.konzerthaus.de/de/programm", card="li.event-item", title="h2.event-title",
                 date="time.event-item-info@datetime", venue=".room", next="auto")),
    H("boulez-saal", "Pierre Boulez Saal", "Berlin", "DE", "https://boulezsaal.de", CET,
      secutix="https://tickets.boulezsaal.de", genre="Kammarmusik"),
    H("elbphilharmonie", "Elbphilharmonie & Laeiszhalle", "Hamburg", "DE", "https://www.elbphilharmonie.de", CET,
      strict=True, cards=dict(url="https://www.elbphilharmonie.de/de/programm/", card="li.event-item", title=".event-title",
                              sub=".event-subtitle", date="time@datetime", venue=".place-cell", next="[data-url]@data-url",
                              max_pages=90)),
    H("koelner-philharmonie", "Kölner Philharmonie", "Köln", "DE", "https://www.koelner-philharmonie.de", CET, custom=True, strict=True),
    H("gewandhaus", "Gewandhaus zu Leipzig", "Leipzig", "DE", "https://www.gewandhausorchester.de", CET, strict=True,
      skip=r"führung|nussknacker|in der oper|opernhaus|schwanensee|ballett|herr der ringe|phantom der oper",
      # Startsidans konsertlista; "Mehr laden" hämtar tio i taget med offset=10, 20 …
      cards=dict(url="https://www.gewandhausorchester.de/ajax-page-content/?tx_csconcerts_pi1%5Baction%5D=listConcerts"
                     "&tx_csconcerts_pi1%5Bcontroller%5D=Concert&tx_csconcerts_pi1%5Boffset%5D={page}0",
                 start=0, pages=80, card=".event-list__item", title="h2",
                 date="time@datetime", time=".event-teaser__time", extra=".text-highlight", link="a[href*='/veranstaltung/']",
                 drop=".h-only-screenreader-text")),
    H("alte-oper", "Alte Oper Frankfurt", "Frankfurt am Main", "DE", "https://www.alteoper.de", CET, custom=True, strict=True),
    H("isarphilharmonie", "Isarphilharmonie (Gasteig HP8, Münchner Philharmoniker)", "München", "DE", "https://www.gasteig.de",
      CET, custom=True, strict=True, skip=r"in concert|aschenbrödel|kevin|bridgerton|chelsea wolfe|tukur|klassik radio live|helge schneider|robert plant"),
    H("konzerthaus-dortmund", "Konzerthaus Dortmund", "Dortmund", "DE", "https://www.konzerthaus-dortmund.de", CET, strict=True,
      cards=dict(url="https://www.konzerthaus-dortmund.de/de/programm/", card="li.va", title="p.h2", date="ul.timebox",
                 extra="p.genre", link="a[aria-label*=Detailseite]")),
    H("philharmonie-essen", "Philharmonie Essen (Essener Philharmoniker)", "Essen", "DE", "https://www.theater-essen.de", CET,
      strict=True, skip=r"Aalto Ballett|Aalto Musiktheater|Schauspiel Essen|\bRWE\b|hafenstraße",
      cards=dict(url="https://www.theater-essen.de/programm/kalender/{month}/", card="div.performance", title=".performance__title",
                 date="meta[itemprop=startDate]@content", venue=".performance__location", extra=".performance__category",
                 max_pages=12)),
    H("dresdner-philharmonie", "Dresdner Philharmonie (Kulturpalast)", "Dresden", "DE", "https://www.dresdnerphilharmonie.de", CET,
      custom=True, genre="Orkester"),
    H("festspielhaus-baden-baden", "Festspielhaus Baden-Baden", "Baden-Baden", "DE", "https://www.festspielhaus.de", CET,
      custom=True, strict=True),
    H("tonhalle-duesseldorf", "Tonhalle Düsseldorf (Düsseldorfer Symphoniker)", "Düsseldorf", "DE", "https://www.tonhalle.de", CET,
      custom=True, skip=r"für kitas|schulen|generalprobe"),
    H("muk-luebeck", "Musik- und Kongresshalle Lübeck", "Lübeck", "DE", "https://www.muk.de", CET, strict=True,
      cards=dict(url="https://www.muk.de/veranstaltungen?page_e89={page}", start=1, pages=30, card="div.event", title="h2",
                 date="time.date@content", time="time.time", extra="@class"),
      skip=r"pop meets|rock meets|dark tenor|scala & kolacny|arnalds|glückswege|weihnachtssingen|messe |nussknacker|"
           r"ukulele|1000 lights"),
    H("die-glocke", "Die Glocke", "Bremen", "DE", "https://www.glocke.de", CET, custom=True, strict=True,
      tribe="https://www.glocke.de", tribe_skip=r"besucherführung|candlelight|lesung|in concert|live-orchester|bridgerton|disney|arnalds"),
    H("liederhalle-stuttgart", "Liederhalle Stuttgart", "Stuttgart", "DE", "https://liederhalle.de", CET, custom=True, strict=True,
      skip=r"musical|tribute|in concert|kevin|fitzek|hans zimmer"),
    H("wdr-sinfonieorchester", "WDR Sinfonieorchester", "Köln", "DE", "https://www1.wdr.de/orchester-und-chor/sinfonieorchester/", CET,
      calendar=["https://www1.wdr.de/orchester-und-chor/sinfonieorchester/konzerte/index.html"], genre="Orkester"),
    H("shmf", "Schleswig-Holstein Musik Festival", "Lübeck", "DE", "https://www.shmf.de", CET, "festival", strict=True,
      cards=dict(url="https://www.shmf.de/programm/", next="auto")),
    H("bachfest-leipzig", "Bachfest Leipzig", "Leipzig", "DE", "https://www.bachfestleipzig.de", CET, "festival"),
    H("a-trane", "A-Trane", "Berlin", "DE", "https://www.a-trane.de", CET, genre="Jazz", force_genre=True,
      calendar=["https://www.a-trane.de/programm/"]),
    H("beethoven-orchester-bonn", "Beethovenhalle (Beethoven Orchester Bonn)", "Bonn", "DE", "https://www.beethoven-orchester.de",
      CET, custom=True, genre="Orkester"),
    H("musikforum-bochum", "Anneliese Brost Musikforum Ruhr (Bochumer Symphoniker)", "Bochum", "DE",
      "https://www.bochumer-symphoniker.de", CET, custom=True, strict=True,
      skip=r"silent night|in concert|tribute|comedy|kabarett|poetry slam|singer songwriter"),
    H("mercatorhalle-duisburg", "Philharmonie Mercatorhalle (Duisburger Philharmoniker)", "Duisburg", "DE",
      "https://www.duisburger-philharmoniker.de", CET, custom=True, genre="Orkester", skip=r"bewegungsimprovisation",
      venue_only=r"mercatorhalle"),
    H("staatstheater-cottbus", "Staatstheater Cottbus (Philharmonisches Orchester)", "Cottbus", "DE",
      "https://www.staatstheater-cottbus.de", CET, custom=True, genre="Orkester", skip=r"schulkonzert|videogames|filmmusik"),
    H("staatstheater-darmstadt", "Staatstheater Darmstadt (Staatsorchester)", "Darmstadt", "DE",
      "https://www.staatstheater-darmstadt.de", CET, custom=True, genre="Orkester", skip=r"schulkonzert"),
    H("staatstheater-wiesbaden", "Hessisches Staatstheater Wiesbaden (Staatsorchester)", "Wiesbaden", "DE",
      "https://www.staatstheater-wiesbaden.de", CET, custom=True, genre="Orkester", skip=r"spiel & musik",
      venue_only=r"^(?!.*kurhaus)"),
    H("kurhaus-wiesbaden", "Kurhaus Wiesbaden (Friedrich-von-Thiersch-Saal)", "Wiesbaden", "DE",
      "https://www.staatstheater-wiesbaden.de", CET, custom=True, genre="Orkester", venue_only=r"kurhaus"),
    H("herkulessaal", "Herkulessaal (BR-Symphonieorchester)", "München", "DE", "https://www.brso.de", CET, custom=True,
      genre="Orkester", venue_only=r"herkulessaal"),
    H("ndr-hannover", "NDR Landesfunkhaus Hannover (NDR Radiophilharmonie)", "Hannover", "DE",
      "https://www.ndr.de/orchester_chor/radiophilharmonie/", CET, custom=True, genre="Orkester",
      skip=r"filmkonzert|live to projection|naturdoku|maybebop|für schulklassen"),
    H("stadthalle-heidelberg", "Konzerthaus Stadthalle Heidelberg", "Heidelberg", "DE", "https://www.theaterheidelberg.de", CET,
      custom=True, genre="Orkester", skip=r"breakdance|flying steps"),
    H("konzerthaus-kiel", "Konzerthaus am Schloss (Kieler Schloss)", "Kiel", "DE", "https://theater-kiel.de", CET,
      custom=True, strict=True, skip=r"abba|bee gees|musical|comedian|bodo wartke|wise guys|comedy|kabarett|tribute|"
                                     r"schlager|alain frei|in concert|lauterbach|bühne für demokratie|blues"),
    H("meistersingerhalle", "Meistersingerhalle (Nürnberger Symphoniker)", "Nürnberg", "DE",
      "https://www.nuernbergersymphoniker.de", CET, custom=True, genre="Orkester",
      skip=r"broadway|musical|macht mit euch|filmmusik|stummfilm|demenz"),
    H("konzerthalle-bad-salzuflen", "Konzerthalle Bad Salzuflen (Nordwestdeutsche Philharmonie)", "Bad Salzuflen", "DE",
      "https://www.nwd-philharmonie.de", CET, custom=True, genre="Orkester"),
    H("haendel-halle", "Georg-Friedrich-Händel-Halle (Staatskapelle Halle)", "Halle (Saale)", "DE",
      "https://www.buehnen-halle.de", CET, custom=True, genre="Orkester"),
    H("konzerthalle-bamberg", "Konzerthalle Bamberg (Bamberger Symphoniker)", "Bamberg", "DE",
      "https://www.bamberger-symphoniker.de", CET, custom=True, genre="Orkester",
      skip=r"slam symphony|crossoverbam|mitsingkonzert|öffentliche moderierte probe"),
    H("konzerthaus-freiburg", "Konzerthaus Freiburg", "Freiburg im Breisgau", "DE", "https://konzerthaus.freiburg.de", CET,
      custom=True, strict=True, skip=r"originalfilm|live-orchester|in concert|filmkonzert|dark tenor|max raabe|"
                                     r"deutschland von oben|harald lesch|phantom der oper|helge schneider|no angels|"
                                     r"fleetwood|chris de burgh|bookends|queen|genesis|kastelruther|egerländer|"
                                     r"herman van veen|andy borg|abba|broadway|coole sau"),
    # ------------------------------------------------------------ Grekland
    H("megaron", "Megaron – Athens Concert Hall", "Athína", "GR", "https://www.megaron.gr", "Europe/Athens", custom=True,
      strict=True, skip=r"dalaras|savvopoulos|kyritsopoulos|broadway|koch|kipourgos|for children|cartoon|young virtuosos|"
                        r"theatre|valentine"),
    H("tch-thessaloniki", "Megaro Mousikis Thessalonikis", "Thessaloníki", "GR", "https://www.tch.gr", "Europe/Athens",
      custom=True, strict=True, skip=r"k-pop|hip-hop|παρουσίαση βιβλίου|ομιλία|συνέδριο|ξενάγηση|έκθεση"),
    H("tsso", "Κρατική Ορχήστρα Θεσσαλονίκης (TSSO)", "Thessaloníki", "GR", "https://www.tsso.gr", "Europe/Athens",
      custom=True, genre="Orkester"),
    # ------------------------------------------------------------ Ukraina
    # Nationella filharmonin i Kyiv (filarmonia.com.ua) svarar 403 och Odesas filharmoni har ett trasigt
    # TLS-certifikat; båda hoppas över. Charkivs filharmoni (filarmonia.kh.ua) visar bara "Технічні роботи"
    # (underhåll) utan program. Kyiv Symphony Orchestra turnerar mest utomlands.
    H("lviv-philharmonic", "Львівська національна філармонія (Lviv National Philharmonic)", "Lviv", "UA",
      "https://philharmonia.lviv.ua", "Europe/Kyiv", custom=True),
    # ------------------------------------------------------------ Malta och Cypern
    # Mediterranean Conference Centre svarar 403 och Teatru Manoel spelar mest teater; Malta Philharmonic
    # Orchestras konserter (även i dessa salar) hämtas från orkesterns sajt.
    H("malta-philharmonic", "Malta Philharmonic Orchestra", "Valletta", "MT", "https://maltaorchestra.com", "Europe/Malta",
      custom=True, genre="Orkester", skip=r"cinematic|film|movie|in concert"),
    # Cyprus Symphony Orchestra spelar i Pallas Theatre, kommunala teatrarna i Nicosia/Strovolos, Limassol och Pafos.
    H("cyprus-symphony", "Cyprus Symphony Orchestra (Pallas Theatre m.fl.)", "Lefkosia", "CY", "https://www.cyso.org.cy",
      "Asia/Nicosia", custom=True, genre="Orkester"),
    # ------------------------------------------------------------ Ungern (Müpa står längre ned)
    # Operans adresser innehåller "/programme/", som det vanliga exclude-filtret tar för programblad
    H("opera-budapest", "Magyar Állami Operaház (konserter)", "Budapest", "HU", "https://www.opera.hu", "Europe/Budapest",
      custom=True, exclude=r"guided tour|masterclass|workshop|lecture"),
    H("kodaly-kozpont", "Kodály Központ", "Pécs", "HU", "https://www.kodalykozpont.hu", "Europe/Budapest", custom=True,
      skip=r"gyertyafényes|candlelight|by iventer|költészeti"),
    H("bartok-terem-szombathely", "Bartók Terem (Savaria Szimfonikus Zenekar)", "Szombathely", "HU", "https://sso.hu",
      "Europe/Budapest", custom=True, genre="Orkester", tribe="https://sso.hu/hu", tribe_venue=r"bartók terem"),
    H("muveszetek-haza-miskolc", "Művészetek Háza Miskolc (Miskolci Szimfonikus Zenekar)", "Miskolc", "HU", "https://mso.hu",
      "Europe/Budapest", custom=True, genre="Orkester", venue_only=r"^(műha|művészetek háza)\b"),
    # ------------------------------------------------------------ Irland
    H("nch-dublin", "National Concert Hall", "Dublin", "IE", "https://www.nch.ie", "Europe/Dublin", custom=True, strict=True,
      skip=r"coffee morning|gathering|masterclass|in concert|at the movies|sinatra|candlelit|by candlelight|snowman|"
           r"landmarks|perspectives|swing into|biird|mundy|tribute|gold & silver|the music of|abba|queen|comedy|"
           r"leaving certificate|dolores keane|soul of new york|relaxed performance|disney|film|gamelan|sing out|"
           r"in limerick|broadway|gaiety|kander|crazy for gershwin"),
    # ------------------------------------------------------------ Monaco och Andorra
    H("auditorium-rainier-iii", "Auditorium Rainier III (Orchestre Philharmonique de Monte-Carlo)", "Monaco", "MC",
      "https://opmc.mc", "Europe/Monaco", custom=True, skip=r"cinéma"),
    H("auditori-nacional-andorra", "Auditori Nacional d'Andorra (Orquestra Nacional Clàssica d'Andorra)", "Ordino", "AD",
      "https://www.onca.ad", "Europe/Andorra", custom=True, skip=r"pel·lícula|chaplin|projecció"),
    # ------------------------------------------------------------ Österrike
    H("konzerthaus-wien", "Wiener Konzerthaus", "Wien", "AT", "https://konzerthaus.at", "Europe/Vienna", custom=True, strict=True),
    H("musikverein-wien", "Wiener Musikverein", "Wien", "AT", "https://www.musikverein.at", "Europe/Vienna",
      # Spielplanen på musikverein.at är en inbäddad sida från spielplan.musikverein.at (en sida per månad)
      cards=dict(url="https://spielplan.musikverein.at/spielplan?month={month}", card="li.event",
                 title="h3.event--heading", sub=".event--main p.text", date=".event--date-time",
                 venue=".event--date-time p.text", extra="all:.event--main p.text", max_pages=13)),
    H("brucknerhaus", "Brucknerhaus Linz", "Linz", "AT", "https://www.brucknerhaus.at", "Europe/Vienna", strict=True,
      cards=dict(url="https://www.brucknerhaus.at/programm", next="auto")),
    H("festspielhaus-bregenz", "Festspielhaus Bregenz", "Bregenz", "AT", "https://www.festspielhausbregenz.com",
      "Europe/Vienna", custom=True, strict=True,
      skip=r"variete|absolute \d0s|musical|rockballaden|ballett|ballet|filmmusik|paldauer|kristan|ceylan|beat it|"
           r"vollenweider|eiskönigin|bregenzer frühling|tribute|show\b|comedy|kabarett|schlager|shaolin"),
    H("grafenegg", "Grafenegg (Wolkenturm & Auditorium)", "Grafenegg", "AT", "https://www.grafenegg.com", "Europe/Vienna",
      "festival", custom=True, strict=True,
      skip=r"tribute|musical|dire straits|gipsy kings|insieme|lisa eckhart|martin frank|gery seidl|stella jones|"
           r"oscars|songs from the movies|it's gonna rain|meet & greet"),
    H("grosses-festspielhaus", "Großes Festspielhaus Salzburg", "Salzburg", "AT", "https://www.salzburgerfestspiele.at",
      "Europe/Vienna", custom=True, genre="Orkester", skip=r"hollywood|young & free"),
    H("mozarteum", "Stiftung Mozarteum Salzburg", "Salzburg", "AT", "https://mozarteum.at", "Europe/Vienna", strict=True,
      cards=dict(url="https://mozarteum.at/konzerte/", next="auto")),
    H("festspielhaus-st-poelten", "Festspielhaus St. Pölten", "St. Pölten", "AT", "https://www.festspielhaus.at",
      "Europe/Vienna", custom=True, strict=True,
      skip=r"tribute|abba|programmpräsentation|karaoke|shuttle|talk & tapas"),
    H("konzerthaus-klagenfurt", "Konzerthaus Klagenfurt", "Klagenfurt", "AT", "https://konzerthaus.ktn.gv.at",
      "Europe/Vienna", strict=True,
      skip=r"candlelight|abgesagt|harry potter|hollywood|school tours|schauspiel|weihnachtsfeier|ehrung|preisverleihung|"
           r"tanz einfach|tenors|vintage|südtirol|pannenbaum|abschiedstour|show\b|tribute|musical|garfunkel|glenn miller",
      cards=dict(url="https://konzerthaus.ktn.gv.at/programm-karten", card="div.evtListItemData", title="h2", date=".date",
                 time=".time", venue=".room")),
    H("oper-graz-konzerte", "Oper Graz (konserter)", "Graz", "AT", "https://oper-graz.buehnen-graz.com", "Europe/Vienna",
      custom=True, genre="Orkester",  # Grazer Philharmoniker om inte titeln säger annat
      skip=r"mamma mia|musical|redoute|gala\b(?!.*(oper|konzert))|branduardi|triolino"),
    H("landestheater-innsbruck", "Tiroler Landestheater & Symphonieorchester", "Innsbruck", "AT",
      "https://www.landestheater.at", "Europe/Vienna", custom=True, strict=True,
      skip=r"anna mabo|bond in concert|folk & apéro|im gespräch|blind date|beatbox|feierabend"),
    H("musikverein-graz", "Musikverein Graz (Grazer Congress)", "Graz", "AT", "https://musikverein-graz.at", "Europe/Vienna",
      custom=True),  # konserterna i Congress Graz (Stefaniensaal); listan från WordPress, se fetch_musikverein_graz
    H("styriarte-graz", "Styriarte & Recreation (Helmut List Halle m.fl.)", "Graz", "AT", "https://styriarte.com",
      "Europe/Vienna", custom=True, strict=True,
      skip=r"musicalbühne|austropop|nogravity|zirkus|akrobatik|liest aus|lesung|am fahrrad"),
    # ------------------------------------------------------------ Schweiz
    H("tonhalle-zuerich", "Tonhalle Zürich", "Zürich", "CH", "https://www.tonhalle-orchester.ch", "Europe/Zurich", genre="Orkester",
      cards=dict(url="https://www.tonhalle-orchester.ch/konzerte/kalender/", card="div.data.row", title="h3",
                 date=".event@data-timestamp", next="li.MarkupPagerNavNext a@href")),
    H("osr", "Orchestre de la Suisse Romande (Victoria Hall)", "Genève", "CH", "https://www.osr.ch", "Europe/Zurich",
      secutix="https://osr.shop.secutix.com", genre="Orkester"),
    H("verbier-festival", "Verbier Festival", "Verbier", "CH", "https://www.verbierfestival.com", "Europe/Zurich", "festival",
      secutix="https://ticketing.verbierfestival.com"),
    H("sinfonieorchester-basel", "Sinfonieorchester Basel", "Basel", "CH", "https://www.sinfonieorchesterbasel.ch", "Europe/Zurich",
      secutix="https://shop.sinfonieorchesterbasel.ch", genre="Orkester"),
    H("stadtcasino-basel", "Stadtcasino Basel", "Basel", "CH", "https://www.stadtcasino-basel.ch", "Europe/Zurich", custom=True,
      strict=True, skip=r"hollywood|tribute|einaudi|rock orchestra|mittermeier|precht|max raabe|love ?actually|star wars|live in concert|la noche del tango|comedy|kabarett|musical|40 fingers|gospel|schlager|volksmusik|stadtmusik"),
    H("kammerorchester-basel", "Kammerorchester Basel", "Basel", "CH", "https://www.kammerorchesterbasel.ch", "Europe/Zurich",
      custom=True, genre="Orkester"),
    H("ocl-lausanne", "Orchestre de Chambre de Lausanne (Salle Métropole, Beaulieu)", "Lausanne", "CH", "https://www.ocl.ch",
      "Europe/Zurich", custom=True, genre="Orkester"),
    # KKL Luzern svarar 429 (Too Many Requests) på varje anrop och räknas som blockerat; Luzerner Sinfonieorchesters
    # konserter i KKL hämtas från orkesterns egen sajt (The Events Calendar). Lucerne Festival är en sommarfestival.
    H("luzerner-sinfonieorchester", "KKL Luzern (Luzerner Sinfonieorchester)", "Luzern", "CH", "https://sinfonieorchester.ch",
      "Europe/Zurich", custom=True, tribe="https://sinfonieorchester.ch", tribe_venue="luzern|kkl", genre="Orkester",
      skip=r"probe|führung|einführung"),
    H("tonhalle-stgallen", "Tonhalle St. Gallen (Sinfonieorchester St. Gallen)", "St. Gallen", "CH",
      "https://www.konzertundtheater.ch", "Europe/Zurich", custom=True, genre="Orkester", skip=r"adventscafé|einführung|tanzabend|grundstufenkonzert|so klingt st\.?gallen|schulkonzert"),
    H("casino-bern", "Casino Bern (Berner Symphonieorchester)", "Bern", "CH", "https://www.buehnenbern.ch", "Europe/Zurich",
      custom=True, skip=r"epic game|game moments|openair"),
    H("musikkollegium-winterthur", "Stadthaus Winterthur (Musikkollegium Winterthur)", "Winterthur", "CH",
      "https://www.musikkollegium.ch", "Europe/Zurich", custom=True, skip=r"^meet\b|bildbetrachtung"),
    H("osi-lugano", "LAC Lugano (Orchestra della Svizzera italiana)", "Lugano", "CH", "https://www.osi.swiss", "Europe/Zurich",
      custom=True, genre="Orkester"),
    H("zko", "Zürcher Kammerorchester (ZKO-Haus, Tonhalle)", "Zürich", "CH", "https://zko.ch", "Europe/Zurich", custom=True,
      genre="Orkester"),
    H("musiquecdf", "Salle de musique La Chaux-de-Fonds (Société de Musique)", "La Chaux-de-Fonds", "CH",
      "https://musiquecdf.ch", "Europe/Zurich", custom=True, strict=True),
    # Gstaad Menuhin Festival (juli–september) har ännu inte publicerat programmet för 2027.
    H("moods", "Moods (Schiffbau)", "Zürich", "CH", "https://www.moods.club", "Europe/Zurich", custom=True, genre="Jazz",
      force_genre=True),
    H("birdseye", "The Bird's Eye Jazz Club", "Basel", "CH", "https://www.birdseye.ch", "Europe/Zurich", custom=True, genre="Jazz",
      force_genre=True),
    H("marians-jazzroom", "Marians Jazzroom", "Bern", "CH", "https://www.mariansjazzroom.ch", "Europe/Zurich", custom=True,
      genre="Jazz", force_genre=True),
    # ------------------------------------------------------------ Nederländerna, Belgien, Luxemburg
    H("concertgebouw", "Het Concertgebouw", "Amsterdam", "NL", "https://www.concertgebouw.nl", "Europe/Amsterdam", custom=True,
      strict=True, skip=r"escaperoom|rondleiding|candlelight"),
    H("de-doelen", "De Doelen", "Rotterdam", "NL", "https://www.dedoelen.nl", "Europe/Amsterdam", custom=True,
      # Bot-skydd (Bunny Shield) stänger ute automatiska hämtningar; agendasidorna sparas för hand
      # (scraper/manual/doelen_from_html.py, som bara tar med De Doelens taggar klassiek och jazz)
      skip=r"openbare repetitie|john williams|hans zimmer|rufus wainwright|zandtovenaar|reuzenpoppen|"
           r"luyendijk|olli begint|peter en de wolf|talent break"),
    H("mge-eindhoven", "Muziekgebouw Eindhoven", "Eindhoven", "NL", "https://mge.nl", "Europe/Amsterdam", custom=True, strict=True,
      skip=r"candlelight|ballet of lights|filmmuziek|lord of the rings|morricone|openbare repetitie|muziektheater"),
    H("toonzaal", "Willem Twee Toonzaal", "'s-Hertogenbosch", "NL", "https://www.willem-twee.nl/agenda/toonzaal", "Europe/Amsterdam",
      strict=True, cards=dict(url="https://www.willem-twee.nl/agenda/toonzaal?page={page}", start=1, pages=12,
                              card="a:has(.article-text)", title=".article-title", date=".article-date",
                              extra=".article-genre")),
    H("philharmonie-luxembourg", "Philharmonie Luxembourg", "Luxembourg", "LU", "https://www.philharmonie.lu",
      "Europe/Luxembourg", custom=True, strict=True, skip=r"yoga|songwriting|jazz lab|dream up your own|party|concours européen",
      exclude=_EXCL.replace(r"|\bprogramme\b", "")),  # alla konsertlänkar går till /en/programme/...
    H("muziekgebouw", "Muziekgebouw aan 't IJ", "Amsterdam", "NL", "https://www.muziekgebouw.nl", "Europe/Amsterdam", strict=True,
      cards=dict(url="https://www.muziekgebouw.nl/agenda", card="li.eventCard", title="h3.title", sub=".subtitle",
                 date=".top-date", venue=".venue", next="auto")),
    H("bimhuis", "Bimhuis", "Amsterdam", "NL", "https://www.bimhuis.nl", "Europe/Amsterdam", genre="Jazz", force_genre=True,
      calendar=["https://www.bimhuis.nl/agenda/"]),
    # Amare (Den Haag) har bot-skydd (Bunny Shield) och hämtas via Residentie Orkest.
    H("de-vereeniging", "Concertgebouw De Vereeniging", "Nijmegen", "NL", "https://www.stadsschouwburgendevereeniging.nl",
      "Europe/Amsterdam", custom=True, skip=r"in concert|introductieavond",
      # Bot-skydd (Bunny Shield) stänger ute automatiska hämtningar; programsidorna sparas för hand
      # och läses med scraper/manual/vereeniging_from_html.py
    ),
    H("philharmonie-haarlem", "Philharmonie Haarlem", "Haarlem", "NL", "https://philhaarlem.nl", "Europe/Amsterdam",
      custom=True, skip=r"ozark henry|sabrina starke|jan akkerman|klassiek concours|meezing"),
    H("amare-den-haag", "Amare (Residentie Orkest)", "Den Haag", "NL", "https://residentieorkest.nl", "Europe/Amsterdam",
      custom=True, skip=r"steve vai"),
    H("tivolivredenburg", "TivoliVredenburg", "Utrecht", "NL", "https://www.tivolivredenburg.nl", "Europe/Amsterdam", strict=True,
      cards=dict(url="https://www.tivolivredenburg.nl/agenda/", next="auto")),
    H("koningin-elisabethzaal", "Koningin Elisabethzaal", "Antwerpen", "BE", "https://www.koninginelisabethzaal.be",
      "Europe/Brussels", custom=True, strict=True,
      skip=r"notenkraker|zwanenmeer|ballet|helmut lotti|joss stone|gades|flamenco|musical|tribute|abba|queen|"
           r"discophonic|disco|world hits|stef bos"),
    H("oprl-liege", "Salle Philharmonique (OPRL)", "Liège", "BE", "https://www.oprl.be", "Europe/Brussels", custom=True,
      genre="Orkester",
      skip=r"oprl\+ ?ciné|ciné-concert|chaplin|dustin o.?halloran|musiques du monde|musique de film"),
    H("bozar", "Bozar", "Bruxelles", "BE", "https://www.bozar.be", "Europe/Brussels", strict=True,
      secutix="https://tickets.bozar.be"),
    H("flagey", "Flagey", "Bruxelles", "BE", "https://www.flagey.be", "Europe/Brussels", strict=True,
      cards=dict(url="https://www.flagey.be/en/agenda", next="auto")),
    H("de-bijloke", "De Bijloke", "Gent", "BE", "https://www.bijloke.be", "Europe/Brussels", custom=True,
      # Webbplatsen ställer automatiska besök i kö (BunnyCDN); agendasidorna sparas för hand
      # (scraper/manual/bijloke_from_html.py, som bara tar med kort med en musiktagg)
      skip=r"rondleiding|prima la musica|soiree elpee"),
    H("uch-limerick", "University Concert Hall", "Limerick", "IE", "https://www.uch.ie", "Europe/Dublin", strict=True,
      skip=r"rock|tribute|in concert",
      cards=dict(url="https://www.uch.ie/whats-on/", card="div.show_single_wrap")),
    H("irish-chamber-orchestra", "Irish Chamber Orchestra", "Limerick", "IE", "https://www.irishchamberorchestra.com",
      "Europe/Dublin", genre="Orkester", only=r"Limerick",
      cards=dict(url="https://www.irishchamberorchestra.com/whats-on/concerts-and-events", card="a.link-block")),
    H("cork-opera-house", "Cork Opera House", "Cork", "IE", "https://www.corkoperahouse.ie", "Europe/Dublin", strict=True,
      # Bara konserter; uppsatta operor hör till opera-appen
      skip=r"onegin|traviata|bohème|boheme|carmen|tosca",
      cards=dict(url="https://www.corkoperahouse.ie/whats-on/?event-page={page}", pages=8, card="li.WhatsonItem")),
    H("imc-dublin", "Improvised Music Company (jazz)", "Dublin", "IE", "https://www.improvisedmusic.ie", "Europe/Dublin",
      # Dublins jazzarrangör (Sugar Club, Kirkos m.fl.); The Sugar Clubs egen lista är nästan bara pop
      genre="Jazz", force_genre=True, skip=r"clinic|workshop",
      cards=dict(url="https://www.improvisedmusic.ie/whats-happening/events", card="article.card-event")),
    H("concertgebouw-brugge", "Concertgebouw Brugge", "Brugge", "BE", "https://www.concertgebouw.be", "Europe/Brussels", strict=True,
      cards=dict(url="https://www.concertgebouw.be/nl/programma", card="article.has-hover-propagation", title="h3",
                 date="time@datetime", next="auto")),
    # ------------------------------------------------------------ Storbritannien och Irland
    H("barbican", "Barbican", "London", "GB", "https://www.barbican.org.uk", UK, strict=True,
      cards=dict(url="https://www.barbican.org.uk/whats-on/classical-music", next="auto")),
    H("royal-albert-hall", "Royal Albert Hall", "London", "GB", "https://www.royalalberthall.com", UK, custom=True,
      # Bot-kontroll för automatiska hämtningar; sidan sparas för hand (scraper/manual/rah_from_html.py). Proms ingår
      # inte (de publiceras i april) och listan har inga klockslag.
      strict=True,
      skip=r"in concert \(|live in concert|film music|fabio|broadway|symphonic 80s|music of bond|zimmer|game on|ministry of sound|final fantasy|"
           r"zelda|musicals|swan lake|strongman|dance festival|conversation|comedy|late night folk|cirque|rick astley|"
           r"soul christmas|heart christmas|gospel|baby|copeland|epica|mountbatten|prom praise|storytelling|fashion|"
           r"leadership|letters live|bob harris|guilty feminist|evening with|musical rebellion|brighter sounds|"
           r"kitchen disco|bootleg beatles|tijuana|whiplash|relaxed performance|garbage|\babc\b|at the movies|"
           r"rampage|one piece"),
    H("cadogan-hall", "Cadogan Hall", "London", "GB", "https://cadoganhall.com", UK, strict=True,
      spektrix=("tickets.cadoganhall.com", "cadoganhall")),
    H("southbank-centre", "Southbank Centre", "London", "GB", "https://www.southbankcentre.co.uk", UK, custom=True,
      # Webbplatsen stänger ute automatiska hämtningar; sidorna sparas för hand (scraper/manual/southbank_from_html.py)
      ),
    H("wigmore-hall", "Wigmore Hall", "London", "GB", "https://www.wigmore-hall.org.uk", UK, genre="Kammarmusik",
      cards=dict(url="https://www.wigmore-hall.org.uk/whats-on?startDate={date}", card="article", title=".performance-title",
                 date="time@datetime", max_pages=60)),
    H("ulster-hall", "Ulster Hall & Waterfront Hall (Ulster Orchestra)", "Belfast", "GB", "https://www.ulsterhall.co.uk", UK, custom=True,
      # Hallens egen lista är mest pop och komik utan klockslag; konserterna kommer från Ulster Orchestras sida
      strict=True, genre="Orkester"),
    H("bridgewater-hall", "The Bridgewater Hall", "Manchester", "GB", "https://www.bridgewater-hall.co.uk", UK, strict=True,
      tnew="tickets.bridgewater-hall.co.uk"),
    H("symphony-hall-birmingham", "Symphony Hall & Town Hall", "Birmingham", "GB", "https://www.bmusic.co.uk", UK, strict=True,
      spektrix=("tickets.bmusic.co.uk", "townhallsymphonyhall")),
    H("usher-hall", "Usher Hall", "Edinburgh", "GB", "https://www.usherhall.co.uk", UK, strict=True,
      spektrix=("tickets.cultureedinburgh.com", "usherhall")),
    H("edinburgh-festival", "Edinburgh International Festival", "Edinburgh", "GB", "https://www.eif.co.uk", UK, "festival",
      strict=True, spektrix=("boxoffice.eif.co.uk", "edinburghinternationalfestival")),
    H("saffron-hall", "Saffron Hall", "Saffron Walden", "GB", "https://saffronhall.com", UK, strict=True,
      cards=dict(url="https://saffronhall.com/whats-on/", card="div.listing", title=".listing__title", date=".listing__date",
                 next="auto")),
    H("liverpool-philharmonic", "Liverpool Philharmonic Hall", "Liverpool", "GB", "https://www.liverpoolphil.com", UK,
      # Listan laddas med JavaScript; sidorna sparas för hand (scraper/manual/liverpoolphil_from_html.py)
      custom=True, skip=r"in concert \(|film|tribute|orchestral manoeuvres|may the fourth"),
    H("bbc-hoddinott-hall", "BBC Hoddinott Hall (BBC National Orchestra of Wales)", "Cardiff", "GB",
      "https://www.bbc.co.uk/bbcnow", UK, custom=True, genre="Orkester"),
      # bbc.co.uk/events sparas för hand (scraper/manual/bbcnow_from_html.py), en sida per månad
    H("brangwyn-hall", "Brangwyn Hall (BBC National Orchestra of Wales)", "Swansea", "GB",
      "https://www.bbc.co.uk/bbcnow", UK, custom=True, genre="Orkester"),
    H("lso-st-lukes", "LSO St Luke's", "London", "GB", "https://www.lso.co.uk", UK, only=r"LSO St Luke",
      # LSO:s konserter i Barbican finns redan under Barbican; här bara orkesterns egen sal St Luke's
      cards=dict(url="https://www.lso.co.uk/whats-on/", card="div.c-event-card", next="auto", max_pages=12)),
    H("st-martin-in-the-fields", "St Martin-in-the-Fields", "London", "GB", "https://www.stmartin-in-the-fields.org", UK,
      skip=r"service|eucharist|evensong|tour|talk",
      cards=dict(url=["https://www.stmartin-in-the-fields.org/lunchtime-concerts/",
                      "https://www.stmartin-in-the-fields.org/candlelight-concerts/",
                      "https://www.stmartin-in-the-fields.org/christmas-concerts-and-services/",
                      "https://www.stmartin-in-the-fields.org/300th-anniversary-concerts/",
                      "https://www.stmartin-in-the-fields.org/spring-and-summer-concerts/"], card="li.WhatsonItem")),
    H("st-johns-smith-square", "St John's Smith Square", "London", "GB", "https://www.sinfoniasmithsq.org.uk", UK,
      strict=True, skip=r"libera|tribute", calendar=["https://www.sinfoniasmithsq.org.uk/whats-on/"]),
    H("fairfield-halls", "Fairfield Halls", "Croydon", "GB", "https://fairfield.co.uk", UK, strict=True,
      skip=r"in concert|tribute|rock",
      cards=dict(url="https://fairfield.co.uk/whats-on/", card="a.c-media--event")),
    H("vortex-jazz", "Vortex Jazz Club", "London", "GB", "https://www.vortexjazz.co.uk", UK, custom=True, genre="Jazz",
      force_genre=True),
    H("west-road", "West Road Concert Hall", "Cambridge", "GB", "https://www.westroad.org", UK, strict=True,
      cards=dict(url="https://www.westroad.org/whats-on", card="div.teaser-card")),
    H("sheldonian", "Sheldonian Theatre", "Oxford", "GB", "https://www.sheldonian.ox.ac.uk", UK, strict=True,
      cards=dict(url="https://www.sheldonian.ox.ac.uk/whats-on", card="div.oxfcms-listing-item--event", title="h2, h3")),
    H("royal-concert-hall-nottingham", "Royal Concert Hall", "Nottingham", "GB", "https://www.trch.co.uk", UK, strict=True,
      only=r"Royal Concert Hall", skip=r"muppet|snowman|home alone|in concert|tribute|film|movie|rock",
      cards=dict(url="https://www.trch.co.uk/whats-on", card="li.eventCard", title="h3, h2", next="auto", max_pages=10)),
    H("de-montfort-hall", "De Montfort Hall", "Leicester", "GB", "https://www.demontforthall.co.uk", UK, strict=True,
      skip=r"rock|schools|ronnie scott|tribute|in concert",
      cards=dict(url="https://www.demontforthall.co.uk/whats-on/page/{page}/", pages=8, card="div.card-event")),
    H("bristol-beacon", "Bristol Beacon", "Bristol", "GB", "https://bristolbeacon.org", UK, strict=True,
      cards=dict(url="https://bristolbeacon.org/whats-on/2026-27-orchestral-season/", card="div.c-event-card")),
    H("lighthouse-poole", "Lighthouse (Bournemouth Symphony Orchestra)", "Poole", "GB", "https://bsolive.com", UK,
      genre="Orkester", only=r"Lighthouse",
      cards=dict(url="https://bsolive.com/whats-on/bso-202627-concert-season/", card="div.tease-events", next="auto",
                 max_pages=6)),
    H("stoller-hall", "Stoller Hall", "Manchester", "GB", "https://stollerhall.com", UK, strict=True,
      skip=r"music service|brass academy|harry potter|folk festival|film|pop|musicals|hackman|tribute",
      cards=dict(url="https://stollerhall.com/whats-on/", card="article.tease-event", next="auto", max_pages=10)),
    H("rncm", "RNCM Concert Hall", "Manchester", "GB", "https://www.rncm.ac.uk", UK, strict=True,
      skip=r"research forum|masterclass|lecture|talk|open day|qawwali|carol service|music service|eugene onegin",
      cards=dict(url="https://www.rncm.ac.uk/events/whats-on/", card="article.wp-block-rncm-event-card", next="auto",
                 max_pages=15)),
    H("glasshouse", "The Glasshouse", "Gateshead", "GB", "https://theglasshouseicm.org", UK, only=r"Classical Music|Jazz",
      # Royal Northern Sinfonias turnéer i norra England tas inte med
      venue_only=r"Sage|Glasshouse|Hall One|Hall Two", skip=r"in concert|home alone|young people",
      cards=dict(url="https://theglasshouseicm.org/whats-on/", card="div.c-col-card--event", drop=".u-hidden-visually",
                 title="h4", date="time@datetime", venue=".c-col-card__venue", extra=".meta__item--genre", next="auto",
                 max_pages=15)),
    H("glasgow-royal-concert-hall", "Glasgow Royal Concert Hall (RSNO)", "Glasgow", "GB", "https://www.rsno.org.uk", UK,
      # Hallens egen lista visar bara åtta evenemang i taget; RSNO:s konserter i Glasgow hämtas i stället
      genre="Orkester", only=r"Glasgow", skip=r"in concert|lord of the rings|harry potter|film|movie|star wars",
      cards=dict(url="https://www.rsno.org.uk/whats-on/", card="div.card-liveevent", next="auto", max_pages=10)),
    H("queens-hall-edinburgh", "The Queen's Hall", "Edinburgh", "GB", "https://www.thequeenshall.net", UK, strict=True,
      skip=r"trevor horn|rumours|southside of|applebeggars|café del mundo|alfie boe|thunderbirds|robert jon|kate bush|"
           r"tribute",
      cards=dict(url="https://www.thequeenshall.net/whats-on?page={page}", start=0, pages=10, card="div.node__event")),
    H("music-hall-aberdeen", "Music Hall", "Aberdeen", "GB", "https://www.aberdeenperformingarts.com", UK, strict=True,
      only=r"Music Hall",
      cards=dict(url="https://www.aberdeenperformingarts.com/whats-on/page/{page}/", pages=17, card="div.c-event-card")),
    H("perth-concert-hall", "Perth Concert Hall", "Perth", "GB", "https://www.horsecross.co.uk", UK,
      cards=dict(url=["https://www.horsecross.co.uk/events/genre:classical-music",
                      "https://www.horsecross.co.uk/events/genre:jazz"], card="li.card-event")),
    # ------------------------------------------------------------ Frankrike
    H("radio-france", "Maison de la Radio et de la Musique", "Paris", "FR", "https://www.maisondelaradioetdelamusique.fr", "Europe/Paris",
      custom=True, skip=r"jean-michel jarre|oxygene|émission|ciné-concert"),
    H("onl-lille", "Le Nouveau Siècle (Orchestre National de Lille)", "Lille", "FR", "https://onlille.com", "Europe/Paris",
      # Säkerhetskontroll mot robotar; konsertsidorna sparas för hand (scraper/manual/onl_from_html.py)
      custom=True, genre="Orkester"),
    H("philharmonie-de-paris", "Philharmonie de Paris", "Paris", "FR", "https://philharmoniedeparis.fr", "Europe/Paris", strict=True,
      skip=r"philharmonie des enfants|exposition|musée|visite|atelier|cours\b|conférence|week-end|ciné-concert",
      cards=dict(url="https://philharmoniedeparis.fr/fr/agenda-ajax?page={page}&isFilteredCalendar=1", json_html="content",
                 pages=80, card="article.EventCard", date="@data-timestamp", title="h4.EventCard-title",
                 sub=".EventCard-subtitle", extra=".EventCard-category", venue=".EventCard-place")),
    H("theatre-champs-elysees", "Théâtre des Champs-Élysées", "Paris", "FR", "https://www.theatrechampselysees.fr", "Europe/Paris",
      secutix="https://billetterie.theatrechampselysees.fr", skip=r"danse|ballet"),
    H("auditorium-lyon", "Auditorium de Lyon", "Lyon", "FR", "https://www.auditorium-lyon.com", "Europe/Paris", strict=True,
      cards=dict(url="https://www.auditorium-lyon.com/fr/programmation", card="article.event", title="h4.event-title",
                 sub=".s-labeur4", date=".event-date", extra="h3", next="auto")),
    H("cite-musicale-metz", "Cité musicale-Metz", "Metz", "FR", "https://www.citemusicale-metz.fr", "Europe/Paris", strict=True,
      secutix="https://cmm.shop.secutix.com"),
    H("auditorium-bordeaux", "Auditorium de Bordeaux (Orchestre National Bordeaux Aquitaine)", "Bordeaux", "FR",
      "https://www.opera-bordeaux.com", "Europe/Paris", custom=True, strict=True,
      skip=r"nouvel an chinois|sissoko|demoiselles de rochefort"),
    H("opera-marseille-concerts", "Opéra de Marseille & Auditorium du Pharo (Orchestre Philharmonique de Marseille)",
      "Marseille", "FR", "https://opera-odeon.marseille.fr", "Europe/Paris", custom=True),
    H("opera-nice-concerts", "Opéra Nice Côte d'Azur (Orchestre Philharmonique de Nice)", "Nice", "FR",
      "https://www.opera-nice.org", "Europe/Paris", custom=True),
    H("montpellier-corum", "Le Corum & Opéra Comédie (Orchestre national Montpellier Occitanie)", "Montpellier", "FR",
      "https://www.opera-orchestre-montpellier.fr", "Europe/Paris", custom=True),
    H("onpl-nantes", "La Cité des Congrès (Orchestre National des Pays de la Loire)", "Nantes", "FR", "https://onpl.fr",
      "Europe/Paris", custom=True, onpl_city="Nantes", skip=r"rock symphonique|hitchcock|age of content|ciné-concert"),
    H("onpl-angers", "Centre de Congrès (Orchestre National des Pays de la Loire)", "Angers", "FR", "https://onpl.fr",
      "Europe/Paris", custom=True, onpl_city="Angers", skip=r"rock symphonique|hitchcock|age of content|ciné-concert"),
    H("auditorium-dijon", "Auditorium de Dijon", "Dijon", "FR", "https://opera-dijon.fr", "Europe/Paris", custom=True,
      skip=r"^thrace$|sunday morning", exclude=r"visite|atelier|conférence|masterclass"),
    H("la-seine-musicale", "La Seine Musicale", "Boulogne-Billancourt", "FR", "https://www.laseinemusicale.com",
      "Europe/Paris", custom=True, strict=True, skip=r"nouvel an chinois|ciné-concert|west side story"),
    H("salle-gaveau", "Salle Gaveau", "Paris", "FR", "https://sallegaveau.com", "Europe/Paris", custom=True,
      skip=r"franck ferrand"),
    H("salle-cortot", "Salle Cortot", "Paris", "FR", "https://sallecortot.com", "Europe/Paris", custom=True,
      skip=r"musiques? de films?|film music|miyazaki|l.enquête"),
    H("onct-toulouse", "Orchestre national du Capitole de Toulouse", "Toulouse", "FR", "https://onct.toulouse.fr", "Europe/Paris",
      genre="Orkester", secutix="https://billetterie.theatreorchestre.toulouse-metropole.fr",
      staged_venue=r"capitole",
      only=r"orchestre|onct|concert|récital|recital|symphon|minasi|sokhiev|chœur|choeur|britten"),
    # ------------------------------------------------------------ Italien
    # Orchestra Sinfonica Nazionale della Rai (Torino) och Serate Musicali (Milano) laddar programmet med skript: saknas.
    # Società del Quartetto (Milano), Unione Musicale (Torino) och Orchestra della Toscana (Teatro Verdi, Firenze) stänger
    # ute hämtningens User-Agent (502 eller avbruten anslutning): hoppas över.
    H("santa-cecilia", "Auditorium Parco della Musica \"Ennio Morricone\" (Accademia Nazionale di Santa Cecilia)", "Roma",
      "IT", "https://santacecilia.it", "Europe/Rome", custom=True, skip=r"gospel|baby sound|in famiglia con|tutti a santa cecilia|spirito classico|prove d.ascolto"),
    H("iuc-roma", "Aula Magna della Sapienza (Istituzione Universitaria dei Concerti)", "Roma", "IT", "https://www.concertiiuc.it",
      "Europe/Rome", custom=True),
    H("auditorium-milano", "Auditorium di Milano (Orchestra Sinfonica di Milano)", "Milano", "IT", "https://www.sinfonicadimilano.org",
      "Europe/Rome", custom=True, skip=r"harry potter|danny elfman|tim burton|film"),
    H("lingotto-torino", "Auditorium Giovanni Agnelli, Lingotto (Lingotto Musica)", "Torino", "IT", "https://lingottomusica.it",
      "Europe/Rome", custom=True, skip=r"suzuki|operazione tango|scrivere di musica"),
    H("maggio-concerti", "Teatro del Maggio Musicale Fiorentino (konserter)", "Firenze", "IT", "https://www.maggiofiorentino.com",
      "Europe/Rome", custom=True, skip=r"disney|live in concert|in forma di concerto"),
    H("auditorium-paganini", "Auditorium Paganini (Filarmonica Arturo Toscanini)", "Parma", "IT", "https://www.fondazionetoscanini.it",
      "Europe/Rome", custom=True, skip=r"lago dei cigni|my way|orchestra da vicino"),
    H("auditorium-haydn", "Auditorium Haydn (Orchestra Haydn)", "Bolzano", "IT", "https://www.haydn.it", "Europe/Rome", custom=True,
      skip=r"prove aperte"),
    H("auditorium-arvedi", "Auditorium Giovanni Arvedi (Museo del Violino)", "Cremona", "IT", "https://museodelviolino.org",
      "Europe/Rome", custom=True, tribe="https://museodelviolino.org", tribe_skip=r"visita|mostra|laboratorio|conferenza"),
    H("politeama-palermo", "Politeama Garibaldi (Orchestra Sinfonica Siciliana)", "Palermo", "IT",
      "https://orchestrasinfonicasiciliana.it", "Europe/Rome", custom=True, genre="Orkester", skip=r"magia della danza|prove|dardust"),
    H("fenice-concerti", "Teatro La Fenice & Teatro Malibran (konserter)", "Venezia", "IT", "https://www.teatrolafenice.it",
      "Europe/Rome", custom=True),
    H("scarlatti-napoli", "Associazione Alessandro Scarlatti", "Napoli", "IT", "https://www.associazionescarlatti.it",
      "Europe/Rome", custom=True, skip=r"raiz|urbana|christmas songs|melodrama"),
    H("bologna-festival", "Teatro Auditorium Manzoni (Bologna Festival)", "Bologna", "IT", "https://www.bolognafestival.it",
      "Europe/Rome", custom=True),
    # ------------------------------------------------------------ Spanien
    H("ibermusica", "Ibermúsica (Auditorio Nacional)", "Madrid", "ES", "https://www.ibermusica.es", "Europe/Madrid",
      koobin="https://ibermusica.koobin.events", genre="Orkester"),
    # L'Auditori har ett certifikat som inte går att verifiera; programmet läses in för hand ur en sparad sida
    # (scraper/manual/auditori_from_html.py). Auditorio Nacional/OCNE (entradasinaem.es) laddar med JavaScript; Palau de la Música Catalana laddar programmet med JavaScript. Teatro Cervantes (Málaga) svarar 403,
    # Fundación Juan March fastnar i en omdirigeringsslinga och Euskadiko Orkestras sida bryter anslutningen (dess
    # konserter kommer med via Kursaal och Baluarte). Teatre La Faràndula (Sabadell) har ingen egen programsida och
    # spelar mest teater och iscensatt opera. RTVE-orkesterns kalender (Teatro Monumental) finns
    # inte som hämtbar webbsida; säsongs-PDF:en läses in för hand (scraper/manual/monumental_from_pdf.py).
    H("auditori-barcelona", "L'Auditori (Sala Pau Casals, OBC)", "Barcelona", "ES", "https://www.auditori.cat", "Europe/Madrid",
      custom=True, strict=True, skip=r"hollylove|marillion|rockpelsxuklis|patio del moyares|pau i victoria|love songs|tribute"),
    H("teatro-monumental", "Teatro Monumental (Orquesta y Coro RTVE)", "Madrid", "ES", "https://www.teatromonumental.es",
      "Europe/Madrid", custom=True, genre="Orkester"),
    H("palau-valencia", "Palau de la Música de València", "València", "ES", "https://palauvalencia.com", "Europe/Madrid",
      custom=True, skip=r"\bpop\b|\brock\b|tribute|musical|stand-?up|mon[oó]logo|humor|magia|\bdj\b|abba|queen|beatles|bubl[eé]|flamenco pop|copla|zarzuela|banda simf[oò]nica municipal|bandes"),
    H("euskalduna-bos", "Palacio Euskalduna (Bilbao Orkestra Sinfonikoa)", "Bilbao", "ES", "https://www.bilbaorkestra.eus",
      "Europe/Madrid", custom=True, genre="Orkester", skip=r"\bpop\b|\brock\b|tribute|musical|stand-?up|mon[oó]logo|humor|magia|\bdj\b|abba|queen|beatles|bubl[eé]|flamenco pop|copla|zarzuela"),
    H("baluarte", "Baluarte", "Pamplona", "ES", "https://www.baluarte.com", "Europe/Madrid", custom=True, strict=True,
      skip=r"\bpop\b|\brock\b|tribute|musical|stand-?up|mon[oó]logo|humor|magia|\bdj\b|abba|queen|beatles|bubl[eé]|flamenco pop|copla|zarzuela|bel[eé]n|exposici|euskara langai|ordorika|ubago|luz casal|señor de los anillos|bermejo|festival solidario|ensayo general"),
    H("kursaal", "Kursaal", "Donostia / San Sebastián", "ES", "https://www.kursaal.eus", "Europe/Madrid", custom=True,
      strict=True, skip=r"\bpop\b|\brock\b|tribute|musical|stand-?up|mon[oó]logo|humor|magia|\bdj\b|abba|queen|beatles|bubl[eé]|flamenco pop|copla|zarzuela|eszena|tarjeta regalo|ballet|izaro|lertxundi|la la love|janus lester|intruso"),
    H("auditorio-galicia", "Auditorio de Galicia (Real Filharmonía de Galicia)", "Santiago de Compostela", "ES",
      "https://www.rfgalicia.org", "Europe/Madrid", custom=True, genre="Orkester"),
    H("osg-coruna", "Palacio de la Ópera (Orquesta Sinfónica de Galicia)", "A Coruña", "ES",
      "https://www.sinfonicadegalicia.com", "Europe/Madrid", custom=True, genre="Orkester", skip=r"\bpop\b|\brock\b|tribute|musical|stand-?up|mon[oó]logo|humor|magia|\bdj\b|abba|queen|beatles|bubl[eé]|flamenco pop|copla|zarzuela"),
    H("miguel-delibes", "Centro Cultural Miguel Delibes (OSCyL)", "Valladolid", "ES",
      "https://www.centroculturalmigueldelibes.com", "Europe/Madrid",
      genre="Orkester", calendar=["https://www.centroculturalmigueldelibes.com/eventos/"], skip=r"taller|beb[eé]s|pel[aá]e|mocedades|panchos|flamenc|\bpop\b|\brock\b|tribute|musical|stand-?up|mon[oó]logo|humor|magia|\bdj\b|abba|queen|beatles|bubl[eé]|flamenco pop|copla|zarzuela|secretorium|diana navarro"),
    H("ospa-oviedo", "Auditorio Príncipe Felipe (Orquesta Sinfónica del Principado de Asturias)", "Oviedo", "ES",
      "https://ospa.es", "Europe/Madrid", custom=True, genre="Orkester"),
    H("ross-sevilla", "Teatro de la Maestranza (Real Orquesta Sinfónica de Sevilla)", "Sevilla", "ES",
      "https://rossevilla.es", "Europe/Madrid", custom=True, skip=r"\bpop\b|\brock\b|tribute|musical|stand-?up|mon[oó]logo|humor|magia|\bdj\b|abba|queen|beatles|bubl[eé]|flamenco pop|copla|zarzuela"),
    H("adda-alicante", "ADDA – Auditorio de la Diputación de Alicante", "Alicante", "ES", "https://addaalicante.es",
      "Europe/Madrid", custom=True, tribe="https://addaalicante.es", skip=r"\bpop\b|\brock\b|tribute|musical|stand-?up|mon[oó]logo|humor|magia|\bdj\b|abba|queen|beatles|bubl[eé]|flamenco pop|copla|zarzuela|m[uú]sica militar|intercentros"),
    H("auditorio-zaragoza", "Auditorio de Zaragoza", "Zaragoza", "ES", "https://auditoriozaragoza.com", "Europe/Madrid",
      custom=True, strict=True, skip=r"\bpop\b|\brock\b|tribute|musical|stand-?up|mon[oó]logo|humor|magia|\bdj\b|abba|queen|beatles|bubl[eé]|flamenco pop|copla|zarzuela|d[eé]lica|inmersiva|candlelight|impro"),
    H("cafe-central", "Café Central", "Madrid", "ES", "https://cafecentralmadrid.com", "Europe/Madrid", custom=True,
      genre="Jazz", force_genre=True),
    H("jamboree", "Jamboree Jazz Club", "Barcelona", "ES", "https://jamboreejazz.com", "Europe/Madrid", custom=True,
      genre="Jazz", force_genre=True, tribe="https://jamboreejazz.com", skip=r"\bdj\b|monday night|funk night|hip ?hop|reggae|soul night|wtf"),
    # ------------------------------------------------------------ Portugal
    # Agendan laddas med JavaScript; den läses in för hand ur sparade sidor (scraper/manual/casadamusica_from_html.py).
    H("casa-da-musica", "Casa da Música", "Porto", "PT", "https://casadamusica.com", "Europe/Lisbon", custom=True,
      strict=True, skip=r"misty fest|cassete pirata|future rocks|nouvelle vague|\bpop\b|\brock\b|tribute|fado"),
    # Teatro Nacional de São Carlos är stängt för renovering; dess konserter (Orquestra Sinfónica Portuguesa) ges i CCB.
    H("ccb-lisboa", "Centro Cultural de Belém", "Lisboa", "PT", "https://www.ccb.pt", "Europe/Lisbon", custom=True,
      skip=r"glenn miller|pernadas|cara de espelho|wonder women"),
    H("gulbenkian", "Gulbenkian Música", "Lisboa", "PT", "https://gulbenkian.pt/musica", "Europe/Lisbon", strict=True,
      cards=dict(url="https://gulbenkian.pt/musica/", next="auto")),
    # ------------------------------------------------------------ Norden
    H("konserthuset-stockholm", "Konserthuset Stockholm", "Stockholm", "SE", "https://www.konserthuset.se", "Europe/Stockholm",
      custom=True, strict=True),
    H("goteborgs-konserthus", "Göteborgs Konserthus", "Göteborg", "SE", "https://www.gso.se", "Europe/Stockholm", strict=True,
      cards=dict(url="https://www.gso.se/program/", card="a.gso-block", title=".header", date=".gso-tag", next="auto")),
    H("norrkopings-symfoniorkester", "Norrköpings Symfoniorkester (Louis De Geer)", "Norrköping", "SE",
      "https://www.norrkopingssymfoniorkester.se", "Europe/Stockholm", genre="Orkester",
      # Programsidan visar första datumet per konsert utan klockslag (tiderna finns bara i biljettsystemet)
      cards=dict(url="https://www.norrkopingssymfoniorkester.se/konserter", card="article.card-show", title="h3",
                 sub=".card-show_subtitle", date=".card-show_meta")),
    H("orebro-konserthus", "Örebro Konserthus (Svenska Kammarorkestern)", "Örebro", "SE", "https://www.orebrokonserthus.com",
      "Europe/Stockholm", custom=True, strict=True),
    H("vara-konserthus", "Vara Konserthus", "Vara", "SE", "https://www.varakonserthus.se", "Europe/Stockholm", custom=True,
      strict=True),
    H("vasteras-konserthus", "Västerås Konserthus (Västerås Sinfonietta)", "Västerås", "SE",
      "https://vastmanlandsmusiken.se/vasteras-konserthus/", "Europe/Stockholm", strict=True, skip=r"\bqueen\b|abba|tribute",
      # Bara det som syns utan "Ladda fler": konserthusets första sida och Sinfoniettans sida
      cards=dict(url=["https://vastmanlandsmusiken.se/vasteras-sinfonietta/",
                      "https://vastmanlandsmusiken.se/vasteras-konserthus/evenemang/"])),
    H("gavle-konserthus", "Gävle Konserthus (Gävle Symfoniorkester)", "Gävle", "SE", "https://www.gavlekonserthus.se",
      "Europe/Stockholm", strict=True, genre="Orkester",
      cards=dict(url=["https://www.gavlesymfoniorkester.se/", "https://www.gavlekonserthus.se/"])),
    H("spira-jonkoping", "Kulturhuset Spira", "Jönköping", "SE", "https://kulturhusetspira.se", "Europe/Stockholm",
      custom=True, strict=True),
    H("malmo-live", "Malmö Live Konserthus", "Malmö", "SE", "https://malmolive.se", "Europe/Stockholm", custom=True, strict=True),
    H("berwaldhallen", "Berwaldhallen", "Stockholm", "SE", "https://www.berwaldhallen.se", "Europe/Stockholm",
      custom=True, skip=r"albin lee meldau|rewind|back to the|daniela rathana|john williams"),
    H("norrlandsoperan", "Norrlandsoperan", "Umeå", "SE", "https://norrlandsoperan.se", "Europe/Stockholm", custom=True,
      strict=True, genre="Orkester"),
    H("dr-koncerthuset", "DR Koncerthuset", "København", "DK", "https://www.drkoncerthuset.dk", "Europe/Copenhagen", custom=True),
    H("helsingborgs-konserthus", "Helsingborgs konserthus", "Helsingborg", "SE", "https://helsingborgskonserthus.se", "Europe/Stockholm",
      strict=True,
      # Programsidan visar 20 och "Visa fler" hämtar resten från ?endpoint-load-more-tickets=N
      cards=dict(url=["https://www.helsingborgskonserthus.se/evenemang/",
                      "https://www.helsingborgskonserthus.se/evenemang/?endpoint-load-more-tickets={page}"],
                 start=2, pages=12, card="article.ticket", title="h2.title", date="time, .ticket-card-row__date",
                 link="a.read_more")),
    H("odense-koncerthus", "Odense Koncerthus", "Odense", "DK", "https://odensesymfoni.dk", "Europe/Copenhagen", strict=True,
      cards=dict(url="https://odensesymfoni.dk/koncerter/", next="auto")),
    H("musikkens-hus-aalborg", "Musikkens Hus (Aalborg Symfoniorkester)", "Aalborg", "DK", "https://musikkenshus.dk",
      "Europe/Copenhagen", custom=True, strict=True, skip=r"candlelight|tribute|juleshow|bond greatest|soul family|koncertintroduktion"),
    H("copenhagen-phil", "Copenhagen Phil (Konservatoriets Koncertsal)", "København", "DK", "https://copenhagenphil.dk",
      "Europe/Copenhagen", custom=True, genre="Orkester", tribe="https://copenhagenphil.dk", tribe_genre="orkester",
      tribe_skip=r"60 minutes of|bowie|blind date"),
    H("aarhus-symfoniorkester", "Aarhus Symfoniorkester (Musikhuset Aarhus)", "Aarhus", "DK", "https://www.aarhussymfoni.dk",
      "Europe/Copenhagen", strict=True, genre="Orkester", cards=dict(url="https://www.aarhussymfoni.dk/koncerter/")),
    H("dkdm", "Det Kongelige Danske Musikkonservatorium", "København", "DK", "https://www.dkdm.dk",
      "Europe/Copenhagen", strict=True, cards=dict(url="https://www.dkdm.dk/da")),
    H("oslo-konserthus", "Oslo Konserthus", "Oslo", "NO", "https://oslokonserthus.no", "Europe/Oslo", custom=True),
    H("kilden", "Kilden teater og konserthus (Kristiansand Symfoniorkester)", "Kristiansand", "NO", "https://kilden.com",
      "Europe/Oslo", custom=True, genre="Orkester"),
    H("stavanger-konserthus", "Stavanger Konserthus", "Stavanger", "NO", "https://www.stavanger-konserthus.no", "Europe/Oslo", strict=True,
      skip=r"rock orchestra|candlelight|verdiløse|gospel"),
    H("stormen-bodo", "Stormen konserthus (Arktisk Filharmoni)", "Bodø", "NO", "https://arktiskfilharmoni.no", "Europe/Oslo",
      custom=True, skip=r"ballett|nøtteknekker|barbereren"),
    H("nrk-store-studio", "NRK Store studio (KORK)", "Oslo", "NO", "https://www.nrk.no/kork/", "Europe/Oslo", custom=True),
    # Olavshallens egen program laddas med JavaScript; Trondheim Symfoniorkesters konserter i huset hämtas i stället.
    H("olavshallen", "Olavshallen (Trondheim Symfoniorkester)", "Trondheim", "NO", "https://www.tso.no", "Europe/Oslo",
      custom=True, genre="Orkester", skip=r"in concert|spielberg|john williams|^opera\b(?!galla)|ballett"),
    H("grieghallen", "Grieghallen (Bergen Filharmoniske Orkester)", "Bergen", "NO", "https://harmonien.no", "Europe/Oslo",
      custom=True, genre="Orkester", skip=r"in concert|barbereren"),
    H("nasjonal-jazzscene", "Nasjonal jazzscene", "Oslo", "NO", "https://www.nasjonaljazzscene.no", "Europe/Oslo", genre="Jazz", force_genre=True),
    H("salurinn", "Salurinn", "Kópavogur", "IS", "https://salurinn.kopavogur.is", "Atlantic/Reykjavik", custom=True,
      strict=True, skip=r"söngleik|dolly parton|uppistand|jól(?!a?óratór)|útskrift|njáluþing|blóðbönd|óður|"
                        r"sweeney|útgáfutónleikar|vigdís hafliða"),
    H("hof-akureyri", "Hof (Menningarhúsið Hof)", "Akureyri", "IS", "https://www.mak.is/is/menningarhusid-hof",
      "Atlantic/Reykjavik", custom=True, strict=True,
      keep=r"kammerk[óo]r|kvartett|tríó|trio|sinfón|barokk|klassí|jazz|djass|aría|ópera|kór\b|sónöt|fiðl|píanó"),
    H("nordurlandahusid", "Norðurlandahúsið", "Tórshavn", "FO", "https://www.nlh.fo", "Atlantic/Faroe", custom=True,
      strict=True, skip=r"teaturkonsert|lusiumorgun|sangskrivar|akustisk"),
    H("harpa", "Harpa", "Reykjavík", "IS", "https://www.harpa.is", "Atlantic/Reykjavik", strict=True,
      cards=dict(url="https://www.harpa.is/dagskra", card="a.block.group", title="p", next="auto")),
    H("esbo-kulturcentrum", "Espoon kulttuurikeskus (Tapiolasali)", "Espoo", "FI", "https://www.espoo.fi/fi/espoon-kulttuurikeskus",
      "Europe/Helsinki", custom=True, strict=True,
      skip=r"lumikuningatar|baletti|joutsenlampi|do it like liza|edelmann|kaikuranta|motown|jazz for kids|"
                                        r"iiro, robin|pikkujoulutanssit|showkuoro"),
    H("campus-allegro", "Campus Allegro", "Pietarsaari", "FI", "https://campusallegro.fi", "Europe/Helsinki", custom=True,
      strict=True, skip=r"stand ?up|julmarknad|marknad|teater|vintersaga|film|skärmhjärnan|föreläsning|kläfford|"
                        r"molly hammar|betnér|nostalgi|imbiriba|inklusion"),
    H("kotkan-konserttitalo", "Kotkan konserttitalo (Kymi Sinfonietta)", "Kotka", "FI", "https://kymisinfonietta.fi",
      "Europe/Helsinki", custom=True, tribe="https://kymisinfonietta.fi", tribe_venue=r"kotkan konserttitalo",
      tribe_genre="Orkester", tribe_skip=r"pelimusiikki|score"),
    H("kuopion-musiikkikeskus", "Kuopion musiikkikeskus", "Kuopio", "FI", "https://www.kuopionmusiikkikeskus.fi",
      "Europe/Helsinki", custom=True),
    H("korundi", "Kulttuuritalo Korundi (Lapin kamariorkesteri)", "Rovaniemi", "FI", "https://korundi.fi",
      "Europe/Helsinki", custom=True, genre="Orkester", skip=r"willberg|singalong|nuorten solistien"),
    H("musiikkitalo", "Musiikkitalo", "Helsinki", "FI", "https://musiikkitalo.fi", "Europe/Helsinki", custom=True,
      strict=True, skip=r"joululaulu|yhteislaul|luokan konsertti|luokkien konsert|opiskelijamatinea|kandikonsertti|"
      r"maisterikonsertti|nuorisokoulutuksen|pieni alkusoitto|opintojakson|film music show"),
    H("finlandia-talo", "Finlandia-talo", "Helsinki", "FI", "https://www.finlandiatalo.fi", "Europe/Helsinki", custom=True,
      strict=True, skip=r"elokuvakonsertti|tribute|performed by|on ice|ballet|joutsenlampi|pähkinänsärkijä|stand up|"
      r"pepe willberg|mirella"),
    H("musiikkitalo-fuuga", "Musiikkitalo Fuuga", "Turku", "FI", "https://www.musiikkitalofuuga.fi", "Europe/Helsinki",
      custom=True, strict=True, skip=r"tomas ledin|tangokuningas|tuliset tenorit"),
    H("tampere-talo", "Tampere-talo", "Tampere", "FI", "https://www.tampere-talo.fi", "Europe/Helsinki", custom=True,
      strict=True, skip=r"tribute|by candlelight|lords of the sound|magic symphony|leffahitit|musikaali|12 tenors|"
      r"teetanssit|yhteislaul|ruusunen|baletti|arppa"),
    H("sinfonia-lahti", "Sibeliustalo (Sinfonia Lahti)", "Lahti", "FI", "https://sinfonialahti.fi", "Europe/Helsinki",
      strict=True, genre="Orkester", skip=r"luento|albumikonsertti",
      cards=dict(url="https://sinfonialahti.fi/konsertit/", next="auto")),
    # ------------------------------------------------------------ Central- och Östeuropa
    H("filharmonia-narodowa", "Filharmonia Narodowa", "Warszawa", "PL", "https://filharmonia.pl", "Europe/Warsaw",
      cards=dict(url="https://filharmonia.pl/repertuar", card="a.event-list", title=".title-attr", date=".event-date",
                 time=".time", next="auto")),
    H("nfm-wroclaw", "Narodowe Forum Muzyki", "Wrocław", "PL", "https://www.nfm.wroclaw.pl", "Europe/Warsaw",
      cards=dict(url="https://www.nfm.wroclaw.pl/component/nfmcalendar/", card="div.nfmELItem", title="a.nfmEDTitle",
                 date=".nfmEDDate", time=".nfmEDTime", venue=".nfmEDLoc", link="a.nfmEDTitle")),
    H("nospr-katowice", "NOSPR (Narodowa Orkiestra Symfoniczna Polskiego Radia)", "Katowice", "PL",
      "https://nospr.org.pl", "Europe/Warsaw", custom=True, skip=r"tribute|musical|kabaret|stand-?up|show\b|dziadek do orzechów|balet|jezioro łabędzie|disco|rock|hity|przeboje|kolędy z gwiazdami|golec|queen|beatles|o\.s\.t\.r|all that christmas|filharmonia dowcipu|symphonica|soyka|koncert wyjazdowy|muzyki filmowej|spodek"+r"|ralph kaminski|fisz"),
    H("filharmonia-krakowska", "Filharmonia Krakowska", "Kraków", "PL", "https://www.filharmoniakrakow.pl", "Europe/Warsaw",
      # Webbplatsen svarar 403 på automatiska hämtningar; programsidorna sparas för hand
      # (scraper/manual/krakow_from_html.py)
      custom=True, genre="Orkester", skip=r"tribute|kabaret|show\b"),
    H("filharmonia-slaska", "Filharmonia Śląska", "Katowice", "PL", "https://filharmonia-slaska.eu", "Europe/Warsaw",
      custom=True, genre="Orkester", skip=r"hologramy|game music|muzyka filmowa|ninanki|polskiej piosenki|seriali|"
                                          r"hakuna matata|"+r"tribute|musical|kabaret|stand-?up|show\b|dziadek do orzechów|balet|jezioro łabędzie|disco|rock|hity|przeboje|kolędy z gwiazdami|golec|queen|beatles|o\.s\.t\.r|all that christmas|filharmonia dowcipu|symphonica|soyka|koncert wyjazdowy|muzyki filmowej|spodek"),
    H("filharmonia-baltycka", "Polska Filharmonia Bałtycka", "Gdańsk", "PL", "https://filharmonia.gda.pl",
      "Europe/Warsaw", custom=True, genre="Orkester", skip=r"tribute|musical|kabaret|stand-?up|show\b|dziadek do orzechów|balet|jezioro łabędzie|disco|rock|hity|przeboje|kolędy z gwiazdami|golec|queen|beatles|o\.s\.t\.r|all that christmas|filharmonia dowcipu|symphonica|soyka|koncert wyjazdowy|muzyki filmowej|spodek"),
    H("filharmonia-poznanska", "Filharmonia Poznańska", "Poznań", "PL", "https://filharmoniapoznanska.pl",
      "Europe/Warsaw", custom=True, genre="Orkester", skip=r"tribute|musical|kabaret|stand-?up|show\b|dziadek do orzechów|balet|jezioro łabędzie|disco|rock|hity|przeboje|kolędy z gwiazdami|golec|queen|beatles|o\.s\.t\.r|all that christmas|filharmonia dowcipu|symphonica|soyka|koncert wyjazdowy|muzyki filmowej|spodek"),
    H("filharmonia-podkarpacka", "Filharmonia Podkarpacka", "Rzeszów", "PL", "https://filharmonia.rzeszow.pl",
      "Europe/Warsaw", custom=True, genre="Orkester", skip=r"tribute|musical|kabaret|stand-?up|show\b|dziadek do orzechów|balet|jezioro łabędzie|disco|rock|hity|przeboje|kolędy z gwiazdami|golec|queen|beatles|o\.s\.t\.r|all that christmas|filharmonia dowcipu|symphonica|soyka|koncert wyjazdowy|muzyki filmowej|spodek"+r"|grup zorganizowanych"),
    H("filharmonia-szczecin", "Filharmonia im. Mieczysława Karłowicza", "Szczecin", "PL",
      "https://filharmonia.szczecin.pl", "Europe/Warsaw", custom=True, genre="Orkester", skip=r"tribute|musical|kabaret|stand-?up|show\b|dziadek do orzechów|balet|jezioro łabędzie|disco|rock|hity|przeboje|kolędy z gwiazdami|golec|queen|beatles|o\.s\.t\.r|all that christmas|filharmonia dowcipu|symphonica|soyka|koncert wyjazdowy|muzyki filmowej|spodek"),
    H("filharmonia-lodzka", "Filharmonia Łódzka im. Artura Rubinsteina", "Łódź", "PL", "https://www.filharmonia.lodz.pl",
      "Europe/Warsaw", custom=True, genre="Orkester", skip=r"tribute|musical|kabaret|stand-?up|show\b|dziadek do orzechów|balet|jezioro łabędzie|disco|rock|hity|przeboje|kolędy z gwiazdami|golec|queen|beatles|o\.s\.t\.r|all that christmas|filharmonia dowcipu|symphonica|soyka|koncert wyjazdowy|muzyki filmowej|spodek"+r"|warsztaty|spacer|the met\b|live in hd|zwiedzanie|wykład|konferencja|szkoln|w szczecinie"),
    H("filharmonia-pomorska", "Filharmonia Pomorska", "Bydgoszcz", "PL", "https://filharmonia.bydgoszcz.pl",
      "Europe/Warsaw", custom=True, genre="Orkester", skip=r"tribute|musical|kabaret|stand-?up|show\b|dziadek do orzechów|balet|jezioro łabędzie|disco|rock|hity|przeboje|kolędy z gwiazdami|golec|queen|beatles|o\.s\.t\.r|all that christmas|filharmonia dowcipu|symphonica|soyka|koncert wyjazdowy|muzyki filmowej|spodek"+r"|gala opery|seniorów|święto uniwersytetu"),
    H("filharmonia-czestochowska", "Filharmonia Częstochowska", "Częstochowa", "PL", "https://www.filharmonia.com.pl",
      "Europe/Warsaw", custom=True, genre="Orkester", skip=r"tribute|musical|kabaret|stand-?up|show\b|dziadek do orzechów|balet|jezioro łabędzie|disco|rock|hity|przeboje|kolędy z gwiazdami|golec|queen|beatles|o\.s\.t\.r|all that christmas|filharmonia dowcipu|symphonica|soyka|koncert wyjazdowy|muzyki filmowej|spodek"+r"|zespół śląsk|enej|dżem|cugowski|andrus|pop opera|filmowo|filharmonia dzieciom"),
    H("cavatina-hall", "Cavatina Hall", "Bielsko-Biała", "PL", "https://cavatinahall.pl", "Europe/Warsaw",
      custom=True, strict=True, skip=r"tribute|musical|kabaret|stand-?up|show\b|dziadek do orzechów|balet|jezioro łabędzie|disco|rock|hity|przeboje|kolędy z gwiazdami|golec|queen|beatles|o\.s\.t\.r|all that christmas|filharmonia dowcipu|symphonica|soyka|koncert wyjazdowy|muzyki filmowej|spodek"+r"|medytac|pokaz artystyczny"),
    # ------------------------------------------------------------ Rumänien
    H("filarmonica-sibiu", "Filarmonica de Stat Sibiu (Sala Thalia)", "Sibiu", "RO", "https://filarmonicasibiu.ro",
      "Europe/Bucharest", custom=True,
      # Kalendern (Eventya) laddas med JavaScript; den sparas för hand och läses med scraper/manual/sibiu_from_html.py
    ),
    H("ateneul-roman", "Ateneul Român (Filarmonica „George Enescu”)", "București", "RO", "https://filarmonicaenescu.ro",
      "Europe/Bucharest", custom=True,
      # Programsidan laddas helt med JavaScript; den sparas för hand och läses med scraper/manual/enescu_from_html.py
    ),
    H("sala-radio", "Sala Radio (Orchestrele și Corurile Radio)", "București", "RO", "https://salaradio.ro",
      "Europe/Bucharest", custom=True, skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-arad", "Palatul Cultural (Filarmonica Arad)", "Arad", "RO", "https://www.filarmonicaarad.ro",
      "Europe/Bucharest", custom=True, skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-bacau", "Filarmonica „Mihail Jora”", "Bacău", "RO", "https://filarmonicabacau.ro",
      "Europe/Bucharest", custom=True, skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-botosani", "Filarmonica de Stat Botoșani", "Botoșani", "RO", "https://filarmonicabotosani.ro",
      "Europe/Bucharest", custom=True, skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-brasov", "Filarmonica Brașov (Sala Patria)", "Brașov", "RO", "https://filarmonicabrasov.ro",
      "Europe/Bucharest", custom=True, biletro="https://www.bilet.ro/promoter/filarmonica-brasov", skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-cluj", "Filarmonica de Stat Transilvania (Colegiul Academic)", "Cluj-Napoca", "RO",
      "https://filarmonicatransilvania.ro", "Europe/Bucharest", custom=True, skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-oltenia", "Filarmonica Oltenia", "Craiova", "RO", "https://www.filarmonicaoltenia.ro",
      "Europe/Bucharest", custom=True, skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-iasi", "Filarmonica „Moldova” Iași", "Iași", "RO", "https://www.filarmonicais.ro",
      "Europe/Bucharest", custom=True, skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-ploiesti", "Filarmonica „Paul Constantinescu”", "Ploiești", "RO", "https://filarmonicaploiesti.ro",
      "Europe/Bucharest", custom=True, skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-satu-mare", "Filarmonica de Stat „Dinu Lipatti”", "Satu Mare", "RO", "https://www.filarmonicasm.ro",
      "Europe/Bucharest", custom=True, tribe_list="https://www.filarmonicasm.ro/events/lista/", skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-mures", "Palatul Culturii (Filarmonica de Stat Târgu Mureș)", "Târgu Mureș", "RO",
      "https://www.filarmonicams.ro", "Europe/Bucharest", custom=True, skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-banatul", "Filarmonica Banatul", "Timișoara", "RO", "https://filarmonicabanatul.ro",
      "Europe/Bucharest", custom=True, tribe="https://filarmonicabanatul.ro", tribe_venue="Capitol", skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-oradea", "Filarmonica de Stat Oradea", "Oradea", "RO", "https://filarmonicaoradea.ro",
      "Europe/Bucharest", calendar=["https://filarmonicaoradea.ro/program-concert/"], skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    H("filarmonica-pitesti", "Filarmonica Pitești", "Pitești", "RO", "https://filarmonica-pitesti.ro",
      "Europe/Bucharest", custom=True, skip=r"folclor|populară|muzică ușoară|connect-r|tribute|musical|stand-?up|\brock\b|\bcats\b|balul|vizit|expozi|atelier|workshop|concurs|audiți|preselecți|tradițional|traditional|masterclass|atelierele|cenaclul|pop-rock|cinematic pop|repetiție generală|prelegere"),
    # ------------------------------------------------------------ Moldavien
    # Filarmonicans egen webbplats (filarmonica.md) har ett trasigt TLS-certifikat; programmet hämtas från
    # biljettsajten iTicket.md, där husen har egna lokalsidor. Filharmonins hus brann 2019 och den spelar i
    # Palatul Republicii.
    H("sala-cu-orga", "Sala cu Orgă", "Chișinău", "MD", "https://iticket.md/event/location/organ-hall", "Europe/Chisinau",
      custom=True, iticket_locs=["organ-hall"], iticket_venue="",
      skip=r"harry potter|symphonians|einaudi|biondi|intact art|ultimul concert"),
    H("filarmonica-nationala-md", "Filarmonica Națională „Serghei Lunchevici” (Palatul Republicii)", "Chișinău", "MD",
      "https://iticket.md/event/location/palatul-republicii", "Europe/Chisinau", custom=True,
      iticket_locs=["palatul-republicii", "filarmonica-nationala-serghei-lunchevici"], iticket_org=r"filarmonica",
      iticket_venue="", skip=r"romanț|romant|folclor|populară"),
    # --- Serbien ---
    # Kolarčeva zadužbina (kolarac.rs) svarar inte på automatiska hämtningar och hoppas över; Belgradfilharmonin och
    # RTS orkestrar spelar där och tas med via sina egna program. Vojvođanski simfonijski orkestar (Novi Sad) och
    # Niški simfonijski orkestar har inget program på webben; Nisville (Niš) och Belgrade Jazz Festival är
    # årliga festivaler utan löpande program.
    H("beogradska-filharmonija", "Beogradska filharmonija (Kolarčeva zadužbina)", "Beograd", "RS", "https://www.bgf.rs",
      "Europe/Belgrade", custom=True, genre="Orkester", skip=r"in concert|disney|john williams|film music|filmsk"),
    H("rts-muzicka-produkcija", "Muzička produkcija RTS (Simfonijski orkestar, hor i Big Band RTS)", "Beograd", "RS",
      "https://mp.rts.rs", "Europe/Belgrade", custom=True, skip=r"folk|narodn|tribute|pop\b"),
    # --- Kroatien ---
    # Dubrovački simfonijski orkestar laddar kalendern med JavaScript och hoppas över. Zagrebačka filharmonija och
    # HRT:s symfoniorkester spelar i Lisinski och kommer med därifrån.
    H("lisinski", "Koncertna dvorana Vatroslava Lisinskog", "Zagreb", "HR", "https://www.lisinski.hr", "Europe/Zagreb",
      custom=True, strict=True,
      skip=r"\blado\b|klapa|tambur|balet|orašar|houdek|sevdah|reunion|stand-?up|mjuzikl|musical|\bfolk|tribute|"
           r"\brock\b|\bpop\b|gitano|školski sat|dan dvorane|plesn|vrijeme plesa|paket|100 violina|rambo"),
    H("hgz-zagreb", "Hrvatski glazbeni zavod", "Zagreb", "HR", "https://glazbeni.hr", "Europe/Zagreb", custom=True,
      skip=r"tradicional|predavanj|radionic|izložb|tambur|škola bontona|re:set|east forest"),
    # --- Slovenien ---
    H("slovenska-filharmonija", "Slovenska filharmonija", "Ljubljana", "SI", "https://filharmonija.si",
      "Europe/Ljubljana", custom=True),
    H("cankarjev-dom", "Cankarjev dom", "Ljubljana", "SI", "https://www.cd-cc.si", "Europe/Ljubljana", custom=True,
      strict=True,
      skip=r"\bFKK\b|\bSMS \d|\bVIP \d|slovenske filharmonije|\bhnk\b|balet|pepelka|tannhäuser|piaf|artač|disney|"
           r"silvestrsk|praznični december|gospel|sevdah|klapa|godb[ae]|romskih violin|laibach|šifrer|kumovi|kreslin|"
           r"blagne|šulič|zorro|don q|curawaka|isimangaliso|carminho|gulzoda|chakâm|medunjanin|šerifović|stefanovski|"
           r"atanasovski|kasiva|ajeet|snatam|tabu|odmevi zgodb|zvokotok|via negativa|votia|vrećo|zajtrk|\(kenija\)|"
           r"\(uzbekistan\)|\(portugalska\)|\(iran|perpetuum jazzile|jazz festival ljubljana"),
    # --- Bosnien och Hercegovina ---
    H("sarajevska-filharmonija", "Sarajevska filharmonija", "Sarajevo", "BA", "https://saph.ba", "Europe/Sarajevo",
      custom=True, genre="Orkester", skip=r"halloween|guitar fest"),
    # --- Nordmakedonien ---
    H("filharmonija-mk", "Nacionalna filharmonija (Национална филхармонија)", "Skopje", "MK",
      "https://www.filharmonija.mk", "Europe/Skopje", custom=True, genre="Orkester"),
    # Kosovo: Filharmonia e Kosovës har ingen egen sal och inget program på webben.
    H("mupa-budapest", "Müpa Budapest", "Budapest", "HU", "https://mupa.hu", "Europe/Budapest", custom=True, strict=True,
      # Kalendern fylls i med skript; månadssidorna sparas för hand (scraper/manual/mupa_from_html.py)
      genre="Orkester",  # Müpas klassiska program utan annan genre är mest orkesterkonserter i Bartók-salen
      skip=r"recirquel|cirkusz|circus|workshop|játszóház|kiállítás|exhibition|film club|filmklub|literarium|poetry|"
           r"encore|live in hd|\bthe met\b|boban"),
    H("ceska-filharmonie", "Česká filharmonie (Rudolfinum)", "Praha", "CZ", "https://www.ceskafilharmonie.cz", "Europe/Prague"),
    H("rudolfinum", "Rudolfinum (SOČR, FOK, PKF, Collegium 1704 m.fl.)", "Praha", "CZ", "https://www.rudolfinum.cz",
      "Europe/Prague", custom=True, skip=r"mikulášsk|prohlídk|workshop|filmov|symphonized|tribute|morricone|pop in symphony|dance in symphony|"
           r"rockov|queen|abba|při svíčkách|vivaldi experience"),
    H("fok-praha", "Obecní dům – Smetanova síň (FOK)", "Praha", "CZ", "https://www.fok.cz", "Europe/Prague",
      custom=True, genre="Orkester", skip=r"louskáček|swing|muzikál|filmov|game"),
    H("filharmonie-brno", "Besední dům (Filharmonie Brno)", "Brno", "CZ", "https://filharmonie-brno.cz",
      "Europe/Prague", custom=True, genre="Orkester",
      skip=r"\bples\b|workshop|vstupenky na pódium|adam neely|zimní snění|kantilén|dedos con duende|slovenské dotyky"),
    H("mfo-olomouc", "Moravská filharmonie Olomouc (Reduta)", "Olomouc", "CZ", "https://www.mfo.cz", "Europe/Prague",
      custom=True, genre="Orkester",
      skip=r"kingdom come|anime|žbirka|symphonic night|hudební setkání|game|film"),
    H("jfo-ostrava", "Janáčkova filharmonie Ostrava (Dům kultury města Ostravy)", "Ostrava", "CZ", "https://www.jfo.cz",
      "Europe/Prague", custom=True, genre="Orkester",
      skip=r"michael jackson|špinarov|kingdom come|workshop|batolata|epopej|symphonized"),
    H("fbm-zlin", "Kongresové centrum Zlín (Filharmonie Bohuslava Martinů)", "Zlín", "CZ",
      "https://www.filharmonie-zlin.cz", "Europe/Prague", custom=True, genre="Orkester",
      skip=r"symphonized|linkin park|imagine dragons|balet|immersive|lucie bílá|superstar|hity|semafor|abba|movie"),
    H("estonia-kontserdisaal", "Estonia kontserdisaal (Eesti Kontsert, ERSO)", "Tallinn", "EE", "https://concert.ee",
      "Europe/Tallinn", custom=True, hall="Estonia kontserdisaal", skip=r"ladysmith|maailmamuusika|dreamers|mägi-sibul|quincy jones|jõuluks koju|filmimuusika|aastalõpp raekojas"),
    H("vanemuise-kontserdimaja", "Vanemuise kontserdimaja", "Tartu", "EE", "https://concert.ee", "Europe/Tallinn",
      custom=True, hall="Vanemuise kontserdimaja", skip=r"ladysmith|maailmamuusika|dreamers|mägi-sibul|quincy jones|jõuluks koju|filmimuusika|aastalõpp raekojas"),
    H("parnu-kontserdimaja", "Pärnu kontserdimaja", "Pärnu", "EE", "https://concert.ee", "Europe/Tallinn",
      custom=True, hall="Pärnu kontserdimaja", skip=r"ladysmith|maailmamuusika|dreamers|mägi-sibul|quincy jones|jõuluks koju|filmimuusika|aastalõpp raekojas"),
    H("johvi-kontserdimaja", "Jõhvi kontserdimaja", "Jõhvi", "EE", "https://concert.ee", "Europe/Tallinn",
      custom=True, hall="Jõhvi kontserdimaja", skip=r"ladysmith|maailmamuusika|dreamers|mägi-sibul|quincy jones|jõuluks koju|filmimuusika|aastalõpp raekojas"),
    H("arvo-part-centre", "Arvo Pärdi Keskus", "Laulasmaa", "EE", "https://www.arvopart.ee", "Europe/Tallinn",
      custom=True),
    H("alexela-kontserdimaja", "Alexela Kontserdimaja", "Tallinn", "EE", "https://kontserdimaja.ee", "Europe/Tallinn",
      custom=True, strict=True, skip=r"musikal|muusikal|tribute|show\b|tsirkus|stand-?up|kinky|traviata|ballett|balett|world hits|grand stars|operett"),
    H("lnso-riga", "Rīgas Kongresu nams (Latvijas Nacionālais simfoniskais orķestris)", "Rīga", "LV",
      "https://www.lnso.lv", "Europe/Riga", custom=True, skip=r"mozartallica|simfoniskais hits|fado"),
    H("sinfonietta-riga", "Sinfonietta Rīga (Spīķeru koncertzāle m.fl.)", "Rīga", "LV", "https://sinfoniettariga.lv",
      "Europe/Riga", custom=True),
    H("koncertzale-cesis", "Koncertzāle Cēsis", "Cēsis", "LV", "https://www.cesukoncertzale.lv", "Europe/Riga",
      custom=True, skip=r"leļļu teātr|izrāde|kino|dzimšanas diena|ekskursij"),
    H("lielais-dzintars", "Lielais dzintars", "Liepāja", "LV", "https://lielaisdzintars.lv", "Europe/Riga",
      custom=True, skip=r"riekstkodis|onabule|candlelight|kabarē|rock|ričum?\s*račum?"),
    H("lnf-vilnius", "Lietuvos nacionalinė filharmonija", "Vilnius", "LT", "https://filharmonija.lt", "Europe/Vilnius",
      custom=True),
    H("lvso-vilnius", "LVSO koncertų salė (Lietuvos valstybinis simfoninis orkestras)", "Vilnius", "LT",
      "https://www.lvso.lt", "Europe/Vilnius", custom=True,
      skip=r"rock|pop songs|diva in rock|ballads|animacinis|film|queen|abba|tribute"),
    H("kauno-filharmonija", "Kauno valstybinė filharmonija", "Kaunas", "LT", "https://kaunofilharmonija.lt",
      "Europe/Vilnius", custom=True, genre="Orkester", skip=r"holivud|kino herojai|roko|popiet|abonementas|gorbulskio"),
    H("klaipedos-koncertu-sale", "Klaipėdos koncertų salė", "Klaipėda", "LT", "https://www.koncertusale.lt",
      "Europe/Vilnius", custom=True,
      skip=r"trance|sarah brightman|lara fabian|tribute|repo legendos|atviri mokymai|komedija"),
    H("slovenska-filharmonia", "Reduta (Slovenská filharmónia)", "Bratislava", "SK", "https://www.filharmonia.sk",
      "Europe/Bratislava", custom=True, skip=r"\bpop\b|muzikál|tribute|generálka|filmová hudba"),
    H("sosr-bratislava", "Slovenský rozhlas (Symfonický orchester Slovenského rozhlasu)", "Bratislava", "SK",
      "https://sosr.stvr.sk", "Europe/Bratislava", custom=True, genre="Orkester", skip=r"beatles|queen|abba|pop\b"),
    H("sfk-kosice", "Dom umenia (Štátna filharmónia Košice)", "Košice", "SK", "https://www.sfk.sk",
      "Europe/Bratislava", custom=True, genre="Orkester", skip=r"predkoncertn|lunapark|zimmer|všetko najlepšie norbi"),
    H("sko-zilina", "Dom umenia Fatra (Štátny komorný orchester Žilina)", "Žilina", "SK", "https://skozilina.sk",
      "Europe/Bratislava", custom=True, genre="Orkester", tribe="https://skozilina.sk", tribe_venue="Fatra"),
]

# Konfiguration för hämtarna (följer inte med till appen)
CFG = {h["id"]: h["cfg"] for h in _ALL}
HOUSES = [{k: v for k, v in h.items() if k != "cfg"} for h in _ALL]
HOUSE_BY_ID = {h["id"]: h for h in HOUSES}

# Föreställningar som ett hus publicerar men som visas under ett annat hus: (hus som hämtar, mönster i titeln, hus som visas)
REASSIGN: list[tuple[str, str, str]] = []

# Husnamn på latinska bokstäver för hus vars eget namn skrivs med andra bokstäver
LATIN_NAMES: dict[str, str] = {}
NAME_LANG_BY_COUNTRY: dict[str, str] = {"GR": "el", "BG": "bg", "UA": "uk", "RS": "sr"}

COUNTRIES = sorted({h["country"] for h in HOUSES})
