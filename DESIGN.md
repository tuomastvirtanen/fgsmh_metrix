
# FGSMH Metrix – Design

## 1. Purpose

FGSMH Metrix on Frisbeegolfseura Mulligan Hooligansin
kilpailutoiminnan tuloslaskentajärjestelmä.

Ohjelman tehtävänä on:

- hakea kilpailutulokset Disc Golf Metrixistä
- laskea viikkokisojen osakilpailupisteet
- muodostaa kvartaalisarjojen sarjataulukot
- laskea vuosittaisen Pro Tourin kokonaispisteet
- tuottaa ajantasaiset kilpailuraportit

## 2. Design principles

- Laskennan oikeellisuus ennen teknistä eleganssia.
- Yksinkertainen ja ylläpidettävä toteutus.
- RULES.md on sääntöjen normatiivinen lähde; tämä dokumentti kuvaa toteutuksen.
- Metrix on kilpailutulosten ensisijainen tietolähde.
- Laskennan tulee olla toistettavissa.
- Viralliset ja epäviralliset tulokset erotetaan toisistaan.
- Toimivaa toiminnallisuutta ei muuteta tarpeettomasti.
- Virheellinen aineisto ei saa korvata aiempaa ehjää aineistoa.

## 3. Competition model

Seitsemän osakilpailun rakenne ja niiden kilpailuluokat ovat
`templates/competitions_2027.json`-mallissa. Uuden kauden malli
alustetaan kaikilla kilpailuilla tilaan `upcoming` ja ilman
Metrix-tunnusta (`metrix_id: null`). Tunnuksia ei kopioida
historiallisesta testiaineistosta eikä arvata.

Vuoden 2026 Metrix-tunnukset ja niiden lähdetiedot säilytetään
erillään tiedostossa `tests/fixtures/historical_2026/registry.json`.
Se on testiaineiston provenienssia varten, ei sovelluksen
tuotantorekisteri. Vuonna 2026 Vuosikokous kuului Q2:n tapahtumiin
ja oli myös erillinen tulos; vuoden 2027 säännössä se on vain
itsenäinen Pro Tour -osakilpailu. Tämä 2027 sääntö ei muuta
historiallista Q2-aineistoa.

Sovellus hakee vain ajossa valitun kilpailun. Sarjakilpailuissa
`TourResults.EventResults` muodostaa tulosrivit. Yksittäiskilpailussa
suoraa henkilökohtaista loppusijoitusta käytetään, jos vastaus sisältää
sen; muuten sijoitus voidaan muodostaa hyväksytyistä alikierroksista.
Erillinen lopullinen tuloslähde kuvataan rekisterissä `result_metrix_id`-
kentällä, kun vuoden 2027 tunnus ja lähde on vahvistettu.

Historiallisessa Sjögren-aineistossa tour-parentin ID oli 3536676 ja
henkilökohtaisen pääkilpailun tuloslähteen ID 3536677. Historiallisen
Meikku-kilpailun parent-ID oli 3798596 ja hyväksytyt kierrokset olivat
alikilpailuissa 3798599, 3798601 ja 3798603. Nämä tunnukset ovat
testirekisterissä; niitä ei käytetä vuoden 2027 tuotantoasetuksina.

Vuoden 2026 Q4:n Metrix-jakso päättyi 21.12.2026 ja viimeinen listattu
tapahtuma oli 20.12.2026. Historiallisen rekisterin aiempi
`completed`-tila ei itsessään todista kilpailun vahvistusta.
Tämä huomio koskee vuoden 2026 aineistoa, ei vuoden 2027 oletustilaa.

Kilpailujen sääntörakenne on määritelty ensisijaisesti
[RULES.md](RULES.md)-tiedostossa. Tämä dokumentti kuvaa sen, miten
nykyinen ohjelma käsittelee rekisteriä ja tuloslähteitä.

Historiallisista aineistoristiriidoista tiedetään:

- Q2:n 1. Tali (3557965) palautti kvartaalissa tulosarvoja, mutta
  osakilpailun `Results` ja `SubCompetitions` eivät sisällä
  henkilökohtaisia rivejä. Tämän oikeaa henkilökohtaista tuloslähdettä
  ei ole vahvistettu.
- Q4:n 7. Talvi-Tali (3805827) palautti aikaisemmin osittaisen
  aineistoristiriidan, koska suora `Results`-aineisto oli tyhjä.
  Osakilpailun `TourResults` sisältää nyt vahvistetun 26 pelaajan
  henkilökohtaisen loppusijoituksen, kierrostulokset ja lopputulokset.
  API:ssa löytyvillä kierrostunnuksilla `3837521` ja `3837517` on
  sama 26 pelaajan UserID-joukko ja samat kierrosarvot. Tämä vahvistaa
  Talvi-Tali-tulokset, eikä niitä korvata `EventResults`-arvauksella.

Näitä ei korvata kvartaalin aggregaatilla. Jos myöhemmin osoitetaan
metodiin kuuluva erillinen tuloslähde, se lisätään rekisteriin eikä
historiallista tunnuspoikkeusta kovakoodata jäsennyspalveluun.

## 4. CLI implementation

Normaali terminaliajo käyttää luuppaavaa tekstipäävalikkoa.
Päävalikko lukee kilpailuvuoden ja oletuskilpailun kilpailurekisteristä.
Pysyvä oletus tallennetaan `config/competitions_2027.json`-tiedostoon
`default_metrix_id`-kenttään, kun tunnus ei ole rekisteröityyn
osakilpailuun kuuluva tunnus. Rekisteröity tunnus asettaa samalla
`default_competition`-kentän vastaavaan kilpailuun.

Valinta 2 käyttää nykyistä kilpailulaskentaa ja ohittaa sekä
Pro Tour -JSON-tallennuksen että Excelin Pro_Tour-välilehden.
Valinta 3 päivittää vain käsiteltävän rekisteröidyn osakilpailun
aineiston. Valinta 4 käyttää ainoastaan paikallisia JSON-tiedostoja.
`--protour-only` säilytetään erillisenä komentorivitoimintona.

### 4.1 Pro Tour -raportin visuaalinen esitys

Terminaali käyttää kilpailutilan 24-bittisiä ANSI-teksti‌värejä.
Väritys poistetaan `NO_COLOR`-ympäristömuuttujalla tai kun stdout ei ole
interaktiivinen. Sarakekohtainen näkyvä leveys lasketaan ANSI-koodeista
riippumatta.

Excelin otsikot ja pistesolut käyttävät tilakohtaisia täyttö- ja
tekstivärejä. Tavalliset pistemäärät säilytetään numeerisina; tilamerkinnät
eivät muuta pisteytyssääntöä eikä tallennettavaa tulosaineistoa.

### 4.2 Aktiivisen kilpailuvuoden nollaus

Päävalinnan valinta 5 nollaa vain rekisterin aktiivisen vuoden
tulosaineiston. Toteutus käyttää kiinteää nykyistä vuosipolkua
`data/<vuosi>/`. Arkisto luodaan aikaleimattomana hakemistona
`data/archives/<vuosi>/`.

Arkistohakemisto tarkistetaan ennen tiedostojen kopiota. Jos kohde on
jo olemassa, vanhaa arkistoa ei korvata eikä aktiivista aineistoa
muuteta. Kopiointi epäonnistuessa aktiiviset JSON-tiedostot säilytetään
sellaisenaan ja osittain luotu arkisto poistetaan.

Nollaus säilyttää kilpailurekisterin, pistekonfiguraation,
Metrix-tunnukset, kilpailutilat ja oletuskilpailun. Se ei tee API-hakua
eikä koske muita vuosihakemistoja. Uuden vuosinumeron alustaminen ei ole
kuulunut tähän toteutukseen, koska nykyiset asetus- ja tulospolut ovat
kiinteässä 2027-muodossa.

### 4.3 Todellisen aineiston hyväksymistestaus 27.12.2026

Todellisella vuoden 2026 Q4-aineistolla testattiin vuoden 2027 1–100-
pisteytys. Q4:n sarjataulukko, Pro Tour -taulukko ja Excel-raportti
muodostuivat onnistuneesti.

Meikun aiemmin tallennettu vanhentunut JSON-aineisto ei sisältänyt
uuden DNF-pisteytyksen edellyttämiä sijoituksia. Uudelleenlaskennan
jälkeen Antti Sukava sai 165 DNF-pistettä ja 2005 kokonaispistettä;
Jani Huttunen sai 165 DNF-pistettä ja 1140 kokonaispistettä.
Sarjasijoitukset päivittyivät ja DNF-merkintä näkyi raportissa.

Tulos on todellisen aineiston hyväksymistestaus, ei vuoden 2026
virallinen takautuva tulos.

## 5. Weekly series scoring implementation

Lähdekoodi erottaa eksplisiittisesti vuoden 2026 historiallisen
101–1-vertailumallin kaavalla
`round((100 * (N - rank + 1) / N) + 1)` ja vuoden 2027 1–100-mallin
kaavalla `round(1 + 99 * (N - rank) / (N - 1))`.
Tapahtumakohtaisessa
`Results`-aineistossa N muodostuu hyväksytysti suorittaneista ja
DNF-pelaajista; DNF:t sijoitetaan hyväksyttyjen jälkeen. DNS ja DSQ
eivät kerrytä sijoitus- tai osallistumispisteitä. Tasatulokset
muodostetaan `method="min"`-sijoituksella.

Vuoden 2027 normaali viikkokisalaskenta käyttää 1–100-kaavaa.
Vanha vuosimallin 101–1-kaava säilytetään vertailufunktiona.
Vanha `Sarjapisteet`-laskenta säilyttää erillisen `N - rank`-
määrittelyn, eikä sitä sekoiteta 2026-historialliseen 101–1-kaavaan.

Sarjan viikkokisan henkilökohtainen tulos ja tila haetaan, kun
käytettävässä kvartaalissa tapahtuu tulos ja tapahtuma ei ole
peruutettu tai Q2:n Vuosikokous-poissulun kohteena. Päättyneen
osakilpailun `Competition.Results` on ensisijainen henkilökohtainen
lähde. Tulokset yhdistetään `UserID`-tunnisteella. Kvartaalin
`TourResults.EventResults` käytetään täsmäytykseen ja sarjan
rakennekohdistukseen, ei suoran tilan päättelemiiseen. Viikkonumeron
perusteella rakennettu järjestys säilyttää aikajärjestyksen myös
tapauksissa, joissa Metrixin `Events`-lista on eri järjestyksessä.

Metrixin kvartaalin `TourResults.EventResults`-kenttä sisältää
kilpailukohtaisia numeerisia arvoja, mutta tarkastetuissa vastauksissa
ei ole kuhunkin tapahtumaan kuuluvaa DNF/DNS/DSQ-tilaa. Tästä
aggregoidusta kentästä ei voi luotettavasti päätellä pelaajatilaa
nollan tai puuttuvan arvon perusteella. Nykyinen 2026-vertailupolku
säilyttää sen vanhan numeerisen tulkinnan; tilapohjaista
viikkokisalaskentaa ei voi turvallisesti soveltaa tähän lähteeseen
ennen kuin tapahtumakohtainen tilatieto saadaan.

Tämä on kuvaus toteutuksen nykyisestä toiminnasta ja 2026-historiallisesta
vertailumallista, ei vahvistus vuoden 2027 säännöksi. RULES.md:n
1–100-kaava on ehdotus eikä sitä ole toteutettu. Toteutusta ei muuteta,
ennen kuin kyseinen sääntöpäätös on hyväksytty.

Nykyinen `Sarjapisteet`-välilehti sisältää myös aiemman
`N - rank`-laskennan osallistumislisineen. `uusi_Pisteet`-välilehden
101–1-sarakkeet ja tämä vanha malli ovat historiallisia vertailuja;
kumpikaan Excel-välilehti ei yksinään ole riippumaton virallinen
vuoden 2026 hyväksymislähde.

## 5. Pro Tour scoring implementation

Sovellus lukee D-pisteasteikon asetuspohjasta
`templates/scoring_2027.json` ja paikallisesta konfiguraatiosta.
Arvot ja kilpailusäännöt ovat [RULES.md](RULES.md)-tiedostossa.
Laskenta muuntaa hyväksytyn positiivisen sijoituksen pisteiksi,
käyttää sijojen 1–40 pistekarttaa ja `default_finish_points`-arvoa
sen jälkeisille sijoituksille. Puuttuva tai virheellinen sijoitus
ei itsessään saa pisteitä.

Q1–Q4:n Pro Tour -sijoitus luetaan tallennetusta `SarjaSijoitus`-
arvosta. `single`-kilpailussa ohjelma käyttää ensisijaisesti suoraa
`Results.Place`- tai `TourResults.Place`-sijoitusta; ilman suoraa
loppusijoitusta se muodostaa sijoituksen hyväksyttyjen kierrosten
kokonaistuloksista UserID:n perusteella.

Suorissa `Results.Place`- ja `TourResults.Place`-tuloksissa DNF:t
sijoitetaan hyväksyttyjen sijoitusten jälkeen; useat DNF:t jakavat
viimeisen sijan min-sijoitusperiaatteella. DNS ja DSQ säilytetään
ilman sijoitusta tai pisteitä. Alikierroksista muodostettaessa
hyväksytyt kierrokset summataan, DNF-kierroksen nollasummaa ei lisätä
suoritustulokseen, ja puuttuva tai tuntemattoman tilan kierros ei
muutu hyväksytyksi tulokseksi. UserID ja keskeytystiedot säilyvät.

Jos alikierroksissa ei ole yhtään hyväksyttyä loppusuoritusta,
DNF-rivit tallennetaan ilman sijoitusta. Pro Tour -pisteitä ei
vahvisteta automaattisesti, ja raporttiin tulee huomautus. Tämä
kaikki-DNF-erikoistapaus on edelleen pisteytyksen osalta avoin sääntö.

Metrixin `DNF`-kentän koodit tulkitaan teknisesti seuraavasti:

| API-arvo | Sisäinen tila | Huomio |
|---|---|---|
| `null` | FINISHED | Suoritus hyväksytään vain, jos tarvittava tulos/sijoitus on olemassa. |
| `"DNF"` | DNF | Aloitti, mutta keskeytti. |
| `"DNS"` | DNS | Ei aloittanut. |
| `"DQ"` | DSQ | Hylätty. |
| `0`, `"0"` | FINISHED | Yhteensopivuus vanhan Metrix-aineiston kanssa. |
| `2`, `"2"` | DNF | Yhteensopivuus vanhan Meikku-aineiston kanssa. |
| `1`, `"1"` | DNF | Tutkittu live-aineistossa; tarkka koodi ilman kirjainmerkkiä. |
| `"DQ"`, `"DSQ"` | DSQ | Synteettisissä testeissä; ei ole vielä live-aineistosta varmennettu viikkokisakoodeiksi. |
| muu arvo tai puuttuva kenttä | UNKNOWN | Ei päätellä hyväksytyksi tulokseksi; tuntematon status säilytetään tai aiheuttaa selkeän virheilmoituksen kyseisessä polussa. |

Metrixin julkinen tulosrajapinnan kuvaus ei määrittele kaikkia
`DNF`-arvoja; yllä olevat tulkinnat perustuvat tarkastettuun API-
aineistoon ja historiallisiin testifixtureihin. Tekninen tilatulkinta
ei korvaa RULES.md:n kilpailusääntöä.

Meikun hyväksymiskriteereissä voittajan kierrokset 39+45+45 tuottavat
129 heittoa ja sijan 1; seitsemänneksi sijoittuvan kierrokset 48+47+47
tuottavat 142 heittoa ja sijan 7. Versionhallittu regressiokoe käyttää
anonymisoituja tunnisteita ja synteettisiä väliin sijoittuvia tuloksia.
Keskeytystiedot säilyvät testatussa tapauksessa, jossa kilpailussa on
myös hyväksytysti suoritettuja tuloksia. Fixture ei ole virallinen
lopputulos eikä itsessään määritä kaikkien DNF-tapausten pisteitä;
kaikki-DNF-erilliskilpailu on erikseen avoin rajatapaus.

## 6. Competition registry

Vuoden 2027 versionhallittu asetuspohja määrittelee:

- kilpailuvuoden
- Pro Tour -osakilpailun tunnisteen
- Metrix-kilpailutunnuksen
- kilpailun tyypin
- kilpailun tilan
- oletuskilpailun

Kaikki tunnetut kilpailut alkavat asetuspohjassa tilassa `upcoming`
ja ilman `metrix_id`-tunnusta. Todellinen ID ja mahdollinen erillinen
tuloslähde lisätään vasta Metrixistä vahvistamisen jälkeen. Historialliset
vuoden 2026 tunnukset ovat vain testirekisterissä.

Toteutuksessa käytetyt kilpailutilat:

| Status    | Merkitys |
|-----------|----------|
| upcoming  | Kilpailu ei ole alkanut |
| ongoing   | Kilpailu on kesken |
| completed | Tulokset on vahvistettu |
| cancelled | Järjestäjän eksplisiittisesti peruuttama |

Kilpailun tila määritellään eksplisiittisesti paikallisessa
kilpailurekisterissä. Rekisterin `completed`-tila määrittää, lasketaanko
aineisto VIR.-pisteisiin; paikallisen tallenteen tilan tulee täsmätä.
Toteutus ei päättele vahvistusta päivämäärästä.

Peruutettu kilpailu ohitetaan Pro Tour -pisteiden laskennassa myös silloin,
kun vanha JSON-tulosaineisto on olemassa. Se näkyy taulukossa ilman
laskennallisia pisteitä eikä aiheuta puuttuvan aineiston varoitusta.
Peruutus ei poista tulostiedostoa eikä käynnistä API-hakua. Sarjarekisterin
`cancelled_event_ids`-lista poistaa yksittäisiä viikkotapahtumia ilman,
että koko kvartaalisarja peruutetaan. Peruutetun Pro Tour -osakilpailun
teoreettinen enimmäispistemäärä pienenee 1000 pisteellä.

Vuoden 2027 Q2:sta Vuosikokous suodatetaan pois kilpailuvuoden ja
rekisteriin asetetun VUOSIKOKOUS-Metrix ID:n perusteella. Vuoden 2026
historiallisessa Q2:ssa samaa suodatusta ei tehdä.

Tämä rekisteritila on tekninen raportointikytkin. RULES.md:n mukainen
ihmisen suorittama tulosten vahvistus on sitä edeltävä toiminnallinen
vastuu.

## 7. Data model

### Toteutuksen nykyinen tiedostorakenne

`metrix_fgsmh.py` yhdistää tämänhetkisessä versiossa
seuraavat vastuualueet:

- Metrix API -kutsu
- Competition-tietorakenteen tunnistaminen
- sarjakilpailun ja yksittäisen kilpailun tulosten purku
- vanha pistelaskenta
- nykyinen 101–1-pistelaskenta
- Pro Tour -rekisteri ja pistekonfiguraatio
- kilpailukohtainen JSON-tallennus ja uudelleenlaskenta
- terminaalitulosteet
- Excel-raportointi

```text
fgsmh_metrix/
├── metrix_fgsmh.py
├── config/  # paikalliset, gitignore-ohitetut asetukset
├── templates/
│   ├── competitions_2027.json
│   └── scoring_2027.json
├── data/
│   └── 2027/  # paikallinen, Gitistä ohitettava tulosdata
│       └── <event_id>.json
├── excel-export/
│   └── FGSMH_Sarjataulukko_<Metrix ID>.xlsx
├── tests/
│   └── fixtures/
│       └── historical_2026/
├── RULES.md
├── README.md
├── IDEAS.md
└── DESIGN.md
```

Paikalliset asetukset kopioidaan `templates/`-malleista
`config/`-hakemistoon, joka ohitetaan versionhallinnassa.
Excel-raportit luodaan myös paikallisesti. Testien hyväksymisdataa
ei siksi pidä perustaa pelkästään paikallisiin Excel-tiedostoihin.

### Flight of data

```mermaid
flowchart TD
    A[Metrix API] --> B[Competition results]
    B --> C[Weekly series calculation]
    C --> D[Series standings]
    B --> E[Single event standings]
    D --> F[Local result storage]
    E --> F
    F --> G[Pro Tour scoring]
    G --> H[Reports]
```

Sarjakilpailuissa API:n `TourResults.EventResults` muodostaa
101–1-laskennan lähtöaineiston. Yksittäiskilpailuissa käytetään
suoraa lopullista `Place`-tulosta tai, kun sitä ei ole saatavilla,
hyväksyttyjen alikierrosten yhteistulosta. Valitun kilpailun
Pro Tour -aineisto tallennetaan paikallisesti ennen taulukon
uudelleenlaskentaa ja raportointia.

Tarkastettu kvartaalin `TourResults.EventResults` ei sisällä
osakilpailukohtaista DNF/DNS/DSQ-tilaa. Ohjelma ei täydennä sitä
nollasta tai puuttuvasta arvosta, eikä tee ylimääräisiä API-kutsuja
automaattisesti. Tämän lähdepolun pelaajakohtainen statuspohjainen
viikkopisteytys vaatii erillisen tietolähderatkaisun.

### Player identity

Pelaajat yksilöidään Metrix UserID:n perusteella.

Pelaajan nimeä käytetään näyttötietona.

RegistrationID ei ole pelaajan pysyvä tunniste.

### Competition results

Jokaisen osakilpailun viimeisin hyväksytty
tulosaineisto tallennetaan erilliseen JSON-tiedostoon.

Tulosaineisto sisältää vähintään:

- season
- event_id
- metrix_id
- status
- fetched_at
- tarvittaessa result_metrix_id
- players:
    - user_id
    - name
    - rank
    - status ja alkuperäinen metrix_status tarvittaessa
    - sum ja place, jos API palauttaa ne
    - withdrawals: keskeytys-/kierrostiedot

Tallennettu sijoitus on Pro Tour -pisteiden lähtötieto.

Pro Tour -pisteet johdetaan sijoituksesta
käyttämällä aktiivista pisteytyskonfiguraatiota.

## 8. Storage and persistence

Kilpailurekisterin ja pisteasteikon versioidut mallit ovat
`templates/`-hakemistossa. Ohjelman käyttämät paikalliset tiedostot
kopioidaan niistä `config/competitions_2027.json`- ja
`config/scoring_2027.json`-polkuihin; `config/` ohitetaan Gitissä.
Tulokset ovat tiedostoissa `data/2027/<event_id>.json`.
Excel-tiedosto luodaan kansioon `excel-export/` nimellä
`FGSMH_Sarjataulukko_<Metrix ID>.xlsx` ja sisältää välilehdet:

- `Sarjapisteet`
- `Heitetyt_Tulokset`
- `uusi_Pisteet`
- `Pro_Tour`

Tulosaineiston päivitys korvaa aina saman
osakilpailun edellisen tulosjoukon.

Tuloksia ei lisätä kumulatiivisesti vanhan
tulosaineiston päälle.

Päivitys tehdään atomisesti validoidusta aineistosta.

Puutteellinen API-vastaus, ristiriitainen aineisto
tai epäonnistunut tallennus ei saa tuhota
edellistä käyttökelpoista tulosaineistoa.

Tallennus tehdään väliaikaistiedoston ja `os.replace`-päivityksen
kautta. Aineisto validoidaan ennen tallennusta, joten virheellinen
päivitys säilyttää aiemman käyttökelpoisen tiedoston. Pelaajan
yksilöivä tunniste on Metrix `UserID`; uusi ajo korvaa vain valitun
kilpailun aineiston. Tunnistamaton kilpailu ei päivitä Pro Tour -dataa.

## 9. Execution model

Ajokerta säilyttää interaktiivisen kilpailutunnuksen
tai käyttää kilpailurekisteriin määritettyä oletustunnusta, jos se
on olemassa. Tyhjä rekisterin oletustunnus ei laukea historialliseen
Metrix ID:hen, vaan vaatii käyttäjältä tunnuksen. Se hakee vain valitun kilpailun
tiedot ja hakee tarvittaessa rekisterissä määritellyn erillisen
tuloslähteen. Vuoden 2027 erilliset lähde-ID:t lisätään vasta niiden
vahvistamisen jälkeen; historiallinen Sjögrenin lähde-ID on testifixtureissa.

Normaali ajokerta:

1. Valitse kilpailu.
2. Hae valitun kilpailun tiedot Metrixistä.
3. Tunnista rekisteröity osakilpailu ja sen tyyppi.
4. Laske sarjakilpailun 101–1-sijoitus tai yksittäiskilpailun
   lopullinen sijoitus; yksittäiskilpailuille ei ajeta
   viikkokisojen 101–1-laskentaa.
5. Päivitä vain kyseisen kilpailun paikallinen aineisto.
6. Laske Pro Tour muiden kilpailujen paikallisesta aineistosta.
7. Muodosta Excel- ja terminaaliraportit.

Jos tunnus ei kuulu kilpailurekisteriin, kilpailu käsitellään
tavanomaisena viikkokisana eikä paikallisia Pro Tour -tiedostoja
päivitetä.

`--protour-only` lukee paikalliset JSON-tiedostot eikä tee
Metrix-hakua.

## 10. Reporting

Q1–Q4 tuottavat nykyiset viikkokisaraportit ja niiden yhteydessä
Pro Tour -taulukon. Rekisteröityjen yksittäiskilpailujen
ajossa viikkokisojen 101–1-taulukkoa ei lasketa; yksittäiskilpailun
välilehdet sisältävät tulossijoituksen ja tästä kertovan huomautuksen.
Pro Tour -taulukko säilyy erillisenä osiona.

Pro Tour -sarjataulukko sisältää seitsemän
osakilpailukohtaista pistesaraketta.

Lisäksi esitetään:

- pelaajan sijoitus
- pelaajan nimi
- viralliset kokonaispisteet (VIR.)
- ajantasaiset kokonaispisteet (YHT.)

Viralliset pisteet sisältävät vain vahvistettujen
kilpailujen pisteet.

Ajantasaiset pisteet sisältävät myös keskeneräisten
kilpailujen tämänhetkiset pisteet.

Keskeneräisen kilpailun pisteet esitetään harmaalla
tai muulla yksiselitteisellä epävirallisuusmerkinnällä.

Tuleva kilpailu, osallistumatta jättäminen ja
puuttuva tulosaineisto erotetaan toisistaan.

Sarjataulukko järjestetään ajantasaisten
kokonaispisteiden perusteella.

Raportit erottavat DNF:n sijoituksen ja pisteet DNF-merkinnällä.
DNS ja DSQ näkyvät omilla tilamerkinnöillään; tuleva kilpailu,
keskeneräinen tulos, peruutettu kilpailu sekä puuttuva tai ristiriitainen
tulosaineisto erotetaan. Peruutetun kilpailun pistesolu jätetään tyhjäksi.
VIR.- ja YHT.-sarakkeiden merkitys säilyy.

## 11. Error handling

Ohjelman tulee tunnistaa ainakin:

- epäonnistunut API-haku
- virheellinen JSON-aineisto
- puutteellinen kilpailuaineisto
- puuttuva pelaajatunniste
- ristiriitaiset pelaajarivit
- virheellinen sijoitus
- virheellinen kilpailukonfiguraatio
- epäonnistunut tiedoston tallennus

Virheistä annetaan ymmärrettävä ilmoitus.

Virhetilanne ei saa johtaa automaattisesti
pisteiden myöntämiseen, tietojen häviämiseen
tai virheellisen tuloksen vahvistamiseen.

## 12. Testing strategy

Automaattiset testit ajetaan komennolla `uv run pytest -q`.
Testit käyttävät mockattuja API-vastauksia, `templates/`-asetuspohjia
ja versionhallittuja fixtureja. Testien ei pidä lukea paikallisia
`config/`- tai `data/`-tiedostoja, hakea Metrixistä eikä lukea
`excel-export/`-raportteja.

### Testiaineistojen luokittelu

1. **Vuoden 2026 viikkokisalaskenta vuoden 2026 säännöillä:**
   `tests/fixtures/historical_2026/weekly_101_1_synthetic_input.json`
   ja vastaava `*_expected.json` ovat anonymisoituja, käsin laadittuja
   laskentaregressioita. Ne eivät ole todellisia Metrix-tuloksia tai
   virallisia hyväksymistuloksia. Aiemmat paikalliset Excel-vertailut
   eivät ole puhtaasta Git-kloonista toistettavia lähteitä.
2. **Vuoden 2026 virallinen Pro Tour vuoden 2026 säännöillä:**
   riippumatonta, versionhallittua virallista lopputulosjulkaisua ei
   ole saatavilla. Odotettuja virallisia pisteitä ei muodosteta
   ohjelman omasta tulosteesta.
3. **Vuoden 2026 sijoitusten rinnakkaislaskenta vuoden 2027 D-asteikolla:**
   aiemmat 2026 Excel/API-vertailut ovat epävirallista
   mallianalyysiä. Niitä ei käytetä vuoden 2026 virallisina
   pisteodotuksina eikä versionhallittuna hyväksymisaineistona.

`tests/fixtures/historical_2026/registry.json` säilyttää vuoden 2026
Metrix-kilpailutunnukset ja lähdetiedot ilman pelaajatietoja. Se ei
ole sovelluksen tuotantorekisteri. Vuoden 2027 asetuspohjat sisältävät
vain tulevan kauden tunnisteet, `upcoming`-tilan ja toistaiseksi
vahvistamattomat/null Metrix-tunnukset.

### Historialliset hyväksymishavainnot ja niiden rajat

- Meikun hyväksymishavainto: 39+45+45 = 129 sijoittuu ensimmäiseksi
  ja 48+47+47 = 142 seitsemänneksi. Keskeyttäneiden rivit säilyvät
  testatussa tapauksessa, jossa muilla pelaajilla on hyväksyttyjä
  suorituksia. Nämä havainnot eivät määritä kaikkien DNF-tapausten pisteitä.
- Sjögrenin vertailussa käytettiin vuoden 2026 pääkilpailua ID 3536677,
  ei parent-ID:n 3536676 yleisrankingia.
- Q1:n tallennettu `SarjaSijoitus` vastasi paikallisen Excelin
  `uusi_Pisteet`-välilehteä 29/29 pelaajalla, Q2:n 46/46.
  Nykyiset API-kierrostulokset vastasivat kyseisten paikallisten
  Excelien raakatasoa; tämä ei ole riippumaton tai versionhallittu
  hyväksymisvertailu.
- Uusi 101–1-malli ja vanha `Sarjapisteet`-malli antoivat eri
  sijoituksen Q1:ssä 12 pelaajalle ja Q2:ssa 27 pelaajalle.
  Metrixin `TourResults.Place` erosi seuran `SarjaSijoitus`-arvosta
  Q1:ssä 21/29 ja Q2:ssa 40/46 pelaajalla; rankingit eivät ole sama
  vertailuperuste.
- Aiemmin toimitetun, ei-riippumattoman Pro Tour -taulukon Q1-pisteet
  vastasivat vuoden 2027 D-asteikolla uudelleenlaskettuja Q1-sijoituksia
  29/29 ja Q2-pisteet 46/46. Tämä on nimenomaan vuoden 2027 asteikon
  rinnakkaislaskenta 2026-sijoituksista, ei vuoden 2026 virallinen tulos.
- Vuonna 2026 Q2 sisälsi Vuosikokouksen tapahtumana ja se laskettiin
  myös erillisenä kilpailuna. Vuonna 2027 Vuosikokous ei kuulu Q2:een;
  tulevan Q2:n aineiston tulee vastata tätä sääntöä.

### Testauksen kattavuus

Vahvistettuja sääntöjä kuvaavat automaattiset testit käyttävät
synteettisiä tai anonymisoituja tuloksia ja mockattuja API-vastauksia.
Niissä katetaan muun muassa 2026/2027 Vuosikokous/Q2-erottelu,
viikkokisalaskennan nykyinen regressiokaava, yksittäisen kilpailun
suorat ja alikierroksista johdetut sijoitukset, yhden pelaajan ja
tasatulosten rajatapaukset, DNF/DNS/DSQ, nollan DNF-kierrokset,
puuttuvat kierrokset, kaikki-DNF-aineisto, osallistumispisteet,
peruutukset, DNF/DNS/DSQ-raportointi sekä VIR./YHT.-pisteet.

Vuoden 2027 ehdotettu 1–100-kaava ei ole käytössä. Kaikki-DNF-
erilliskilpailun lopullinen sijoitus ja pisteytys on avoin; testit
varmistavat keskeytystietojen säilymisen ja sen, ettei ohjelma vahvista
voittajalle pisteitä automaattisesti.

Koko testipaketti sisältää 98 testiä (lähtötilanteen 78 testiin nähden
20 lisätestiä). Testit eivät hae Metrixistä eivätkä käytä paikallisia
Excel- tai config-tiedostoja.

Aiempaan 80 testin laskentaan verrattuna testimäärä laski 78:aan, kun
neljä paikalliseen Exceliin sidottua parametrisoitua vertailutapausta
poistettiin ja korvattiin yhdellä synteettisellä kaavaregressiolla
(netto −3), samalla kun yksi rekisteritesti lisättiin (+1). Tämä poisti
puhtaasta kloonista riippumattoman Excel-vertailun, mutta ei poistanut
versionhallittuja laskentaregressioita. Sääntö- ja raportointivaiheen jälkeen testimäärää kasvatettiin vielä
kahdella rekisterin oletustunnusta käsittelevällä integraatiotestillä.

## 13. Implementation decisions

Tämä taulukko kuvaa teknistä nykytilaa, ei uusia kilpailusääntöjä.

| ID | Toteutuspäätös / tila |
|---|---|
| DD-01 | Nykyinen 101–1-kaava säilyy 2026-historiallisena vertailumallina; 2027-kaavamuutos ei ole käytössä |
| DD-02 | Pro Tour käyttää JSONista luettavaa D-pisteasteikkoa |
| DD-03 | Kilpailut tunnistetaan Metrix ID:llä; 2027-ID lisätään vasta vahvistuksen jälkeen |
| DD-04 | Pelaajat yhdistetään UserID:llä |
| DD-05 | Kilpailukohtaiset tulokset tallennetaan paikallisiin JSON-tiedostoihin |
| DD-06 | Uusi ajo korvaa valitun kilpailun tulosaineiston atomisesti |
| DD-07 | Normaaliajossa haetaan vain valitun kilpailun tulokset |
| DD-08 | Rekisteri- ja tallennetun tuloksen tilojen täsmääminen vaikuttaa VIR./YHT.-laskentaan |
| DD-09 | Pro Tour voidaan laskea paikallisesta aineistosta ilman API-hakua |
| DD-10 | DNS/DNF/DSQ-tilat säilytetään erillään Metrixin tuloksista ja pisteytyssäännöistä |
| DD-11 | `cancelled` ohittaa vanhan tulosaineiston ja yksittäiset peruutetut viikkotapahtumat suodatetaan ID:n avulla |
| DD-12 | Vuosikokous suodatetaan Q2:sta vain vuoden 2027 rekisteritiedon perusteella |

## 14. Open decisions and implementation gaps

1. Vuoden 2027 todelliset Metrix-ID:t ja mahdolliset erilliset
   tuloslähteet lisätään asetuksiin vasta niiden vahvistamisen jälkeen.
2. Kvartaalin `TourResults.EventResults` ei sisällä tarkastetussa
   API-vastauksessa osakilpailukohtaista pelaajatilaa. Ratkaistaan
   hyväksyttävä lähde/ajotapa ennen kuin vuoden 2027 viikkotuloksissa
   voidaan luotettavasti soveltaa DNF/DNS/DSQ-käsittelyä.
3. Etsitään vuoden 2026 virallinen Pro Tour -lopputulosjulkaisu.
   Jos riippumatonta lähdettä ei löydy, virallisen vertailutestin
   puuttuminen dokumentoidaan eikä pisteitä päätellä ohjelman tulosteista.
4. Testataan ehdotettu 1–100-malli rinnakkain 2026-historiallisella
   aineistolla, mutta otetaan se käyttöön vasta sääntöpäätöksen jälkeen.
5. Kaikki-DNF-erilliskilpailun pisteytys jää erikseen vahvistettavaksi;
   toteutus säilyttää tiedot, mutta ei vahvista sijoitusta tai pisteitä.

## 15. Maintenance

Toteutus on haarassa `feature/protour-2027`; tätä työtä ei yhdistetä
`main`-haaraan. Kilpailusääntöihin liittyvät ratkaisut vahvistetaan
kilpailutoiminnasta vastaavan henkilön kanssa, eivät teknisen
toteutuksen sivutuotteena. `DESIGN.md` päivitetään, kun hyväksytyt
säännöt tai toteutuksen toiminta muuttuvat.

## 16. Milestone-version hyväksymistarkastus (2026-12-21)

Tarkastettu sisältö:

- RULES.md v0.3:n DNS-, DNF-, DSQ- ja peruutussäännöt.
- Vuoden 2026 historiallinen 101–1-vertailukaava ja vuoden 2027 D-pisteasteikko.
- Pelaajatilojen käsittely, viralliset ja epäviralliset Pro Tour -pisteet,
  aineiston validointi sekä atominen tiedostopäivitys.
- Vuoden 2027 Vuosikokous/Q2-suodatus ja 2026-historiallisen rakenteen säilyminen.
- Rekisteripohjainen oletuskilpailun ID; historiallista tunnusta ei käytetä oletuksena.
- 98 automaattista testiä sekä dokumentoidut API- ja hyväksymisrajoitteet.

Katselmoinnissa löytyi ja korjattiin virhe: all-DNF-tuloksessa
tallennettu positiivinen DNF-sijoitus saattoi tuottaa D-pisteitä,
vaikka yhtään hyväksyttyä loppusuoritusta ei ollut. Nyt pisteet
kerätään vain, jos kilpailussa on vähintään yksi hyväksytty
loppusuoritus; DNF-rivit ja niiden tiedot säilyvät. Kohdennettu
regressiotesti varmisti ennen korjausta virheen (DNF-rivit saivat
1000 ja 850 pistettä); lopullinen 98 testin koko testipaketti läpäisi.

Myös normaaliajon tyhjä syöte käytti aiemmin koodiin kovakoodattua
vuoden 2026 Q4-tunnusta, vaikka vuoden 2027 mallin oletus-Q1:n ID on
tyhjä. Oletus haetaan nyt rekisteristä; jos sitä ei ole asetettu,
ohjelma ei tee API-kutsua vaan pyytää Metrix ID:n. Kahdella
integraatiotestillä varmistetaan sekä asetetun oletuksen käyttö että
historiallisen varatunnuksen puuttuminen.

### Hyväksymisen estävät havainnot

- Gitin seurannassa on `data/2027/`-hakemiston seitsemän tulos-JSONia,
  joissa on yhteensä 234 pelaajariviä ja sekä `name`- että `user_id`-
  kentät. Näitä tunnisteita ei ole tulostettu raporttiin. Aineistojen
  Metrix-tunnukset vastaavat vuoden 2026 historiallista rekisteriä,
  vaikka tiedostoissa `season` on 2027. Kaikilta riveiltä puuttuu
  pelaajan `status`; 232 rivillä on sijoitus.
- Tämä on sekä julkisen repositorion henkilötietojen minimoinnin että
  kilpailuvuoden ja aineiston provenienssin kannalta vapautuseste.
  `.gitignore` ohittaa nyt `/data/`-polun tulevilta seuraamattomilta
  tiedostoilta, mutta se ei poista jo seurattuja tiedostoja tai niiden
  aiempaa historiaa. Käyttäjän tulee hoitaa Gitin seurannan/historian
  siivous ja päättää aineiston poistosta tai anonymisoinnista ennen
  julkista milestonea.
- Statuskentättömän vanhan tallenteen yhteensopivuustulkinta käsittelee
  sijoituksen sisältävän rivin hyväksyttynä. Näitä nykyisiä,
  vuoden 2026 tunnisteita sisältäviä tuloksia ei tule käyttää vuoden
  2027 tuotantoaineistona tai riippumattomana hyväksymisvertailuna.

### Tunnetut, dokumentoidut rajoitteet

- Kvartaalin `TourResults.EventResults` ei sisällä tarkastetussa
  Metrix-vastauksessa tapahtumakohtaista DNF/DNS/DSQ-tilaa. Lisähakuja
  ei tehty; aggregaattipolku säilyttää vanhan laskennan eikä raportointi
  väitä kaikkien viikkosuoritusten tilojen olevan varmennettuja.
- Kaikki-DNF-erilliskilpailun lopullinen sijoitus/pisteytys on sääntöjen
  mukaan avoin; tiedot säilytetään eikä voittajan pisteitä vahvisteta.
- Riippumatonta, versionhallittua vuoden 2026 virallista Pro Tour
  -lopputulosjulkaisua ei ole käytettävissä. Paikallinen tulosaineisto
  on ohjelman tallentamaa eikä kelpaa itsenäiseksi odotusarvoksi.

Synteettiset, käsin lasketut regressiot kattavat nykyisen kaavan,
tasatulokset, pelaajatilat, peruutukset, tallennuksen ja raportoinnin,
mutta eivät korvaa riippumatonta virallista vuoden 2026 hyväksymisdataa.
Milestonea voidaan pitää teknisesti testattuna ehdokkaana; julkisen
milestone-version hyväksyntä estyy, kunnes yllä oleva tulosaineistojen
versionhallinta- ja yksityisyysasia on käyttäjän toimesta ratkaistu.
