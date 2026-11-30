"""Genrer för konserthusens program.

Appen visar de här genrerna (nycklarna i datafilen är svenska, appen översätter dem):
  Orkester, Kammarmusik, Recital, Kör & vokal, Opera, Jazz, Barn & familj, Övrigt

Bara klassisk musik och jazz tas med. Pop, rock, schlager, standup, musikaler, filmvisningar, rundvisningar,
föredrag m.m. sorteras bort (is_unwanted). Hus som mest har annat (arenor, allaktivitetshus) har strict=True:
där tas bara det med som känns igen som klassiskt eller jazz.
"""
from __future__ import annotations

import re

GENRES = ["Orkester", "Kammarmusik", "Recital", "Kör & vokal", "Opera", "Jazz", "Barn & familj", "Övrigt"]

_FAMILY = (r"famil|vaikams|kūdikiams|visai šeimai|koncertas šeimai|bērniem|kinder(?!garten)|\bkids?\b|children|\bbarn\b|barne|børn|enfant|jeune public|en famille|niñ[oa]s|infantil|"
           r"funharmonics|\btots\b|barnas\b|barnens\b|børnenes\b|børne|bambin|per ragazzi|dzieci|dziecię|\bděti|dětsk|gyerek|lapsi|lapsille|lasten|perhe|schulkonzert|schülerkonzert|"
           r"\bbaby|babies|krabbel|\b\d+\s?[-–]\s?\d+\s?(jahre|år|ans|years|lat|let|év|vuotiaille)\b|ab \d+ jahren|"
           r"young people'?s|jugendkonzert|ungdomskonsert|skolkonsert|skolekoncert|skolekonsert|for young|petits?\b.*concert|"
           r"sprookje|kinderconcert|jeugd(?!orkest)|nuorille|kids'? concert")
_OPERA = (r"konzertant|\(concert performance\)|in a concert performance|concert performance of|in concert form|semi-?staged|version de concert|version concert|en version concert|"
          r"in forma di concerto|forma de concierto|versión de concierto|concertante uitvoering|konsertant|koncertní provedení|"
          r"koncertowe wykonanie|operagala|opera gala|operngala|gala lirica|\bopera\b|\boper\b|\bopern\b|opéra\b|ópera|operett|"
          r"opérette|operetta|zarzuela|\bopery\b|ooppera|\boperá")
_JAZZ = r"jazz|glenn miller|džiaz|džez|\bswing\b|big ?band|bebop|be-bop|\bblues\b|jam session|\bjam\b|dixieland|bossa|\bfusion\b"
_CHOIR = (r"\bchor\b|chöre|chorus|choir|\bchoral\b|\bkör(en)?\b|\bkoret\b|\bkor\b|\bkoor\b|kamerkoor|mannenkoor|\bsbor(?:u|em|y)?\b|\bchoras\b|\bchorui\b|\bkoris\b|\bkora\b|\bmše\b|pašije|chœur|choeur|\bcoro\b|\bcoral\b|"
          r"\bchór|\bsbor\b|kórus|kórinn|\bkór\b|kuoro|\bkoris\b|oratori|messias|messiah|requiem|passion\b|passio\b|matthäus|johannes-passion|"
          r"vesper|magnificat|messie\b|stabat mater|\bmesse\b|\bmass\b|\bmissa\b|weihnachtsoratorium|christmas oratorio|juleoratorium|"
          r"julkonsert med kör|carols?\b|lessons and carols|cantat|kantate|kantat|vocal ensemble|vokalensemble|\bvocale\b|singers\b|"
          r"radiokören|rundfunkchor|sängerknaben|knabenchor|domchor|gospel")
_ORCH = (r"orchest|orkest|orkester|orkestr|orchester|orchestra|orquesta|orquestra|orchestre|orkiestr|orchestr|zenekar|"
         r"sinfoni|sinfóní|hljómsveit|symphon|symfoni|simfoni|sinfónic|sinfonic|filharmon|philharmon|filarmon|philhar|"
         r"symphoniker|symfoniker|sinfonietta|academy of st\.? martin|\bbbc ss?o\b|\bhko\b|\brso\b|\bphilzuid\b|sinfonia lahti|tampere filharmonia|\blso\b|\blpo\b|\bcbso\b|abonnementkonzert|"
         r"concerto\b|konzert für|klavierkonzert|violinkonzert|cellokonzert|piano concerto|violin concerto|cello concerto|"
         r"pianokonsert|violinkonsert|concierto para|concerto pour|concerto per|koncert fortepianowy|"
         r"film (in|with) (live )?orchestra|in concert\b.*live|live to film|filmkonzert|sinfoniekonzert|symphoniekonzert|"
         r"proms?\b|neujahrskonzert|new year'?s concert|nyårskonsert|nytårskoncert|nyttårskonsert")
_CHAMBER = (r"quartet|quartett|quatuor|kvartet|kvartett|kwartet|cuarteto|quarteto|quartetto|kvartetti|kvarteto|vonósnégyes|"
            r"\btrio\b|trío|tri[oó]\b|quintet|quintett|kvintet|kvintett|kwintet|quinteto|quintetto|sextet|sextett|septet|"
            r"septett|octet|oktett|nonet|kammermusik|chamber music|chamber\b(?!.{0,6}orch)|kammarmusik|kammermusikk|"
            r"kammermusiikki|kamarimusiikki|musique de chambre|música de cámara|musica da camera|kamermuziek|komorní|"
            r"kameraln|kamarazen|duo\b|\bdúo|kamerkoncert|kammerkonzert|sonata|sonaten|sonatas|sonates")
_RECITAL = (r"recital|rečital|récital|recitál|recitaali|klavierabend|liederabend|lieder\b|\blied\b|song recital|solo recital|"
            r"pianorecital|piano recital|orgelkonzert|organ recital|orgelkonsert|orgelkoncert|urkukonsertti|\burku\w*|\buruilla\b|\burut\b|"
            r"\|\s*(piano|klavier|violin|violine|cello|violoncelle|harpsichord|cembalo|guitar|gitarre|guitare|orgue|organ|orgel)\b|"
            r"\b(piano|klavier|clavecin|cembalo|orgel|orgue)\s*(solo|abend)|solo piano|klaver\b|klaverkoncert|klaverrecital|"
            r"\bsoloabend|\bpianist\b|"
            r"[,|–]\s*(klavier|piano|violin|violine|violon|cello|violoncello|gitarre|guitar|guitare|orgel|organ|orgue|cembalo|"
            r"harpsichord|klaver|fortepiano|flügel|harfe|harp|harpe)\s*$|"
            r"^[^;,&/|–+]+\s(piano|klavier|violin|cello|organ|orgel|harpsichord|guitar|klaver|fortepiano)$")
# Kroatiska, slovenska, bosniska/serbiska och makedonska (kyrilliska).
_FAMILY += r"|\bdjec|dječj|\bdeca\b|\bдеца\b|\botrok|otroš|družinsk|škola bontona"
_CHOIR += r"|\bzbor(a|om|i)?\b|\bхор(от|ови)?\b"
_ORCH += r"|\bSO HRT|\bsolisti\b|solistov\b|simfonijsk|симфониск|оркестар|филхармон"
_CHAMBER += r"|\boktet\b|komorni ansambl|komornog ansambla|\bansambl\b|камерен|квартет"
_RECITAL += (r"|[,|–]\s*(klavir|gitara|violina|violončelo|violoncelo|viola|orgulje|orgle|marimba|harmonika|"
             r"клавир|пијано|виолина|гитара)\s*$")
_EARLY_ETC = r"barock|baroque|barokk|alte musik|early music|tidig musik|renaissance|contemporary|neue musik|nutida|samtida"

# Det som inte ska med (bara klassiskt och jazz)
_UNWANTED = (r"\bpop\b|\brock\b|\bpunk\b|metal\b|hip ?hop|\brap\b|\br&b\b|\bdj\b|techno|\bhouse music|electro\b|\bedm\b|"
             r"schlager|dansband|stand-?up|comedy|comedian|kabarett|cabaret(?!.{0,10}(song|lied))|humor|\bquiz\b|"
             r"\bmusicals?\b(?!\s+(adventure|journey|story|tale|instrument|director))|musikal\b|musikalkonsert|tribute|coverband|cover band|singalong|sing-?along|karaoke|"
             r"candlelight|\bfilm screening|filmvisning|kino\b|\bcinema\b|\btalk\b|\bvortrag|lecture|föredrag|foredrag|conférence|conferenza|"
             r"\bsamtal\b|podcast|lesung|reading\b|gespräch|interview|"
             r"führung|fuehrung|guided tour|\btours?\b|rundvisning|omvisning|rondleiding|guidad tur|guidad visning|opastettu kierros|visite guidée|visita guiada|visita guidata|opastettu|"
             r"workshop|masterclass|meisterkurs|kurs\b|\bcourse\b|yoga|fitness|\bdinner\b|brunch|lunch\b(?!.{0,15}(konsert|concert|konzert))|"
             r"gutschein|gift ?card|presentkort|gavekort|lahjakortti|abonnement\b|subscription|season ticket|wahlabo|"
             r"\bmesse\b(?=.*(ausstell|fair))|ausstellung|exhibition|utställning|udstilling|\bparty\b|disco\b|\bball\b|"
             r"generalversammlung|hauptversammlung|kongress|conference|tagung|seminar\b|\bgala dinner|private event|"
             r"vermietung|rental|\bdance\b|\bballet\b(?!\s+(music|suite|score))|ballett\b|\bbalett\b|tanztheater|\bcircus|zirkus|magic show|"
             r"\bshow\b(?!.{0,20}(orchestra|orkester|orchester))|eurovision|\bnight ?club|clubnacht|\bclub\b")
_CLASSICAL_HINT = "|".join([_OPERA, _CHOIR, _ORCH, _CHAMBER, _RECITAL, _EARLY_ETC,
                            r"beethoven|mozart|bach\b|brahms|schubert|schumann|mahler|bruckner|haydn|händel|handel|vivaldi|"
                            r"tchaikovsky|tschaikowsky|tjajkovskij|tsjaikovski|czajkowski|čajkovskij|dvořák|dvorak|sibelius|grieg|"
                            r"nielsen|rachmaninoff|rachmaninov|rachmaninow|prokofiev|prokofjew|shostakovich|schostakowitsch|"
                            r"sjostakovitj|strauss|wagner|verdi|puccini|ravel|debussy|stravinsky|strawinsky|chopin|liszt|"
                            r"mendelssohn|bartók|bartok|janáček|janacek|smetana|elgar|britten|purcell|monteverdi|telemann|"
                            r"schönberg|schoenberg|berg\b|webern|messiaen|ligeti|pärt|part\b|saint-saëns|fauré|berlioz|"
                            r"rossini|bizet|gershwin|bernstein|copland|reich\b|glass\b|adès|widmann|saariaho|"
                            r"sinfonie|symphony|symfoni|concerto\b|kantate|sonate|sonata|"
                            r"\b(klavier|piano|violin|violine|geige|cello|viola|harp|harfe|organ|orgel|cembalo|clarinet|klarinett|"
                            r"flöte|flute|oboe|horn|trumpet|trompete|sopran|soprano|mezzo|tenor|bariton|baritone|bass)\b|"
                            r"dirig|conduct|kapellmeister|ensemble|consort|camerata|akademie|academy|virtuos|"
                            r"klassik|classical|klassisk|classique|clásic|classic|klasyczn|klasick|klasszikus"])
# Kroatiska, slovenska, serbiska, bosniska, makedonska (kyrilliska) och albanska.
_CLASSICAL_HINT += "|" + (r"klavir|violin|violončel|violoncel|simfonij|simfonik|simfoničn|filharmonij|filharmoni|filarmoni|"
                          r"\bzbor|komorn|gudač|godal|orgulj|\borgl|mezzosopran|bariton|dirigent|klasičn|"
                          r"симфони|филхармони|оркестар|оркестра|\bхор\b|камерн|гудачк|пијано|клавир|виолин|"
                          r"pianoforte|\bpiano\b|koncert për|muzikë klasike")


def _m(rx: str, s: str) -> bool:
    return bool(s and re.search(rx, s, re.I))


def classify(text: str) -> str | None:
    """Genren som texten tydligt anger, eller None."""
    if not text:
        return None
    if _m(_FAMILY, text):
        return "Barn & familj"
    if _m(_OPERA, text):
        return "Opera"
    if _m(_CHOIR, text) and not _m(r"jazz ?(choir|chor|kör)|gospel", text):
        return "Kör & vokal"
    if _m(_JAZZ, text):
        return "Jazz"
    if _m(r"chamber orchestra|kammerorchester|kammarorkester|kammerorkester|orchestre de chambre|orquesta de cámara|"
          r"orchestra da camera|kamerorkest|kamariorkesteri", text):
        return "Orkester"
    if _m(_RECITAL, text):
        return "Recital"
    if _m(_CHAMBER, text):
        return "Kammarmusik"
    if _m(_ORCH, text):
        return "Orkester"
    if _m(r"barock|baroque|barokk|alte musik|early music|tidig musik|musique ancienne|oude muziek|música antigua|musica antica|"
          r"renaissance|consort\b|ars antiqua|camerata|collegium", text):
        return "Kammarmusik"  # tidig musik: oftast mindre ensembler
    return None


_OLD = {"Barn & unga": "Barn & familj", "Opera": "Opera", "Operett": "Opera"}


def concert_genre(title: str, category: str = "", context: str = "", default: str = "") -> str | None:
    """Genre för ett konserttillfälle: titeln först, sedan husets kategori, sedan kortets övriga text.
    category kan också vara en genre från de äldre hämtarna (Barn & unga, Opera …)."""
    if category in GENRES and category not in ("Övrigt", "Opera"):
        return category
    if category in _OLD and classify(title) in (None, "Opera", "Barn & familj"):
        cat = _OLD[category]
        # Operahusens gamla standardgenre "Opera" gäller inte konserthus – bara om titeln/kategorin säger det
        if cat != "Opera" or _m(_OPERA, title) or _known_opera(title):
            return cat
    for t in (title, category if category not in ("Konsert", "Övrigt", "Balett/dans", "Musikal") else ""):
        g = classify(t)
        if g:
            return g
    if _known_opera(title):
        return "Opera"
    g = classify(context)
    if g and g != "Opera":  # "opera" i löptexten är ofta en sångare från operan, inte en opera
        return g
    if g == "Opera" and _m(r"konzertant|concert performance|semi-?staged|version de concert|in forma di concerto", context):
        return "Opera"
    return default or "Övrigt"


def _known_opera(title: str) -> bool:
    from generic import _KNOWN
    rx = next(r for g, r in _KNOWN if g == "Opera")
    return _m(rx, (title or "").lower())


def is_unwanted(title: str, category: str = "", cfg: dict | None = None, context: str = "") -> bool:
    """Pop, standup, rundvisningar m.m. – inte klassiskt eller jazz."""
    cfg = cfg or {}
    if category in ("Balett/dans", "Musikal"):
        return True
    blob = f"{title} {category if category not in ('Konsert', 'Övrigt') else ''}"
    if cfg.get("skip") and re.search(cfg["skip"], f"{blob} {context}", re.I):
        return True
    if _m(_UNWANTED, blob):
        # "Pops"-orkestrar, "Jazz & Pop" o.d. får vara kvar om titeln också är tydligt klassisk/jazz
        return not (_m(_ORCH + "|" + _JAZZ + "|" + _CHOIR, title) and not _m(r"tribute|stand-?up|comedy|führung|tour", title))
    if cfg.get("strict"):
        if category in GENRES and category != "Övrigt":
            return False  # redan känd som klassiskt/jazz
        return not (_m(_CLASSICAL_HINT + "|" + _JAZZ, f"{blob} {context}"))
    return False
