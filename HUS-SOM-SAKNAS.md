# Hus som inte gick att hämta (november 2026)

Hus som provades men inte är med i appen, eller bara är med delvis, och varför. Bot-skydd, captcha och köer kringgås inte,
API-nycklar läses inte ut ur webbplatsernas kod och certifikatkontrollen stängs inte av.

Flera hus som stänger ute automatiska hämtningar är ändå med, eftersom programmet läses in för hand ur sidor som sparats i
webbläsaren: Southbank Centre, Royal Albert Hall, Liverpool Philharmonic Hall, BBC National Orchestra of Wales, Müpa Budapest,
L'Auditori, Teatro Monumental, Casa da Música, De Doelen, De Vereeniging, De Bijloke, Orchestre National de Lille, Konzerthaus
Freiburg, Filharmonia Krakowska, Ateneul Român och Filarmonica Sibiu. Se *Hus som läses in för hand* i README; de behöver
sparas om när säsongen går vidare.

## Stänger ute automatiska hämtningar (bot-skydd)

| Hus | Vad som händer |
|---|---|
| Kings Place, London | Cloudflare-kontroll (403) |
| Ronnie Scott's, London | Cloudflare-kontroll (403) |
| Britten Pears Arts (Snape Maltings, Aldeburgh) | Cloudflare-kontroll (403) |
| KKL Luzern | Spärrar automatiska anrop (429); Luzerner Sinfonieorchesters konserter i KKL är med via orkesterns egen sajt |
| Amare, Den Haag | Bot-skydd (Bunny Shield); Residentie Orkests konserter är med via orkestern |
| Nationella filharmonin, Kyiv (Kolonnaden) | 403 |
| Mediterranean Conference Centre, Valletta | 403; Malta Philharmonic Orchestra är med via orkesterns sajt |
| Teatro Cervantes, Málaga | 403 |
| Società del Quartetto (Milano), Unione Musicale (Torino), Orchestra della Toscana (Teatro Verdi, Firenze) | Stänger ute hämtningens User-Agent men släpper in vanliga webbläsare |
| Kolarčeva zadužbina, Beograd | Svarar inte på automatiska hämtningar; Beogradfilharmonin och RTS-orkestern är med via sina egna program |
| Nisville (Niš) | 403; dessutom en årlig festival utan löpande program |

## Går inte att nå härifrån (anslutning, certifikat, underhåll)

- St David's Hall, Cardiff: stängd för renovering (BBC NOW är med via Hoddinott Hall och Brangwyn Hall).
- Huddersfield Town Hall: webbplatsen svarar inte.
- Orchestre philharmonique de Strasbourg: tidsgräns.
- Odesas filharmoni: trasigt TLS-certifikat.
- Charkivs filharmoni: visar bara en underhållssida, utan program.
- Filarmonica Națională (Chișinău): egna sajten har trasigt certifikat; programmet hämtas från biljettsystemet (iTicket).

## Programmet byggs i webbläsaren och ingen öppen källa hittades

Kan läsas in för hand om sidorna sparas, som husen ovan.

| Hus | Anmärkning |
|---|---|
| Leeds Town Hall, St George's Hall (Bradford), Caird Hall (Dundee), Turner Sims (Southampton) | Kalendern laddas med skript |
| Pizza Express Live (London) | Kalendern laddas med skript |
| 606 Club (London) | Kalendern är tom utan skript |
| Orchestra Sinfonica Nazionale della Rai (Torino), Serate Musicali (Milano) | Programmet laddas med skript |
| Palau de la Música Catalana (Barcelona), OCNE/Auditorio Nacional (Madrid) | Programmet laddas med skript; Ibermúsicas konserter i Auditorio Nacional är med |
| Zeneakadémia (Budapest), deSingel (Antwerpen), Pražské jaro | Programmet laddas med skript |
| Augsburg | Sajten kräver JavaScript |
| Dubrovački simfonijski orkestar | Kalendern laddas med skript |
| Norræna húsið (Reykjavík) | Programmet laddas med skript och huset har nästan inga konserter |
| Blue Note Milano, Porgy & Bess (Wien), Fasching (Stockholm), Jazzhus Montmartre (København) | Programmet laddas med skript |
| Tivolis Koncertsal, Uppsala Konsert & Kongress | Mest annat än klassiskt/jazz eller programmet laddas med skript |

## Festivaler utan publicerat program för 2027

Edinburgh International Festival (huset finns i appen men ger 0 konserter tills 2027 släpps), BBC Proms (publiceras i april;
läses in via Royal Albert Hall-skriptet), Gstaad Menuhin Festival, Lucerne Festival, Salzburger Festspiele, Festspillene i Bergen,
Beethovenfest Bonn, Rheingau Musik Festival, Kissinger Sommer, La Roque-d'Anthéron, Ravello, Quincena Musical, Festival de Granada.
Nisville och Belgrade Jazz Festival har inga löpande program.

## Ingen fungerande webbplats eller inget program på webben

- Cork City Hall: ingen egen programsida.
- JJ Smyth's (jazz, Dublin): domänen är parkerad. Dublinjazzen är med via Improvised Music Company.
- The Sugar Club (Dublin): listan är nästan bara pop; jazzkonserterna där kommer med via Improvised Music Company.
- Kyiv Symphony Orchestra: turnerar mest utomlands och har ingen fast hemmascen.
- Orgelsalen i Lviv, Nationella orgel- och kammarmusikhuset i Kyiv, Dnipros filharmoni: ingen fungerande adress hittades.
- Vojvođanski simfonijski orkestar (Novi Sad), Niški simfonijski orkestar: inga program på webben.
- Kosovos filharmoni: varken egen sal eller program på webben.
- Katuaq (Nuuk): inget klassiskt eller jazz.

## Delvis med

- Royal Albert Hall och Teatro Monumental: källorna har inga klockslag, så tiden är tom.
- Olavshallen (Trondheim): husets egen programsida laddas med skript; bara Trondheim Symfoniorkesters konserter är med.
- Sarajevska filharmonija: bara nyårskonserten, tills säsongen 2026/27 publiceras.
- University Concert Hall (Limerick), Cork Opera House: bara ett par konserter just nu; resten av programmet är mest annat.
- Jamboree (Barcelona): flera konserter har starttiden 00:00 i klubbens kalender; oklart om det är sena konserter eller saknad tid.
- Västerås Konserthus: bara det som syns utan "Ladda fler" (de närmaste veckorna).
- Gävle Konserthus: Gävle Symfoniorkesters säsongskonserter och det närmaste på konserthusets startsida.
- Norrköpings Symfoniorkester: programsidan visar bara första datumet per konsert och inga klockslag (tiderna finns bara i tix.se).
- Ukraina: konserter kan flyttas eller ställas in med kort varsel på grund av kriget.

## Svenska hus som inte är med än

- Tonhallen, Sundsvall (Nordiska Kammarorkestern): programmet ligger hos Entré Sundsvall och visar bara de närmaste dagarna, mest annat än klassiskt.
