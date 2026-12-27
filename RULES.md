# FGSMH – kilpailusäännöt 2027

**Versio:** 0.3  
**Päiväys:** 21.12.2026  
**Tila:** Vahvistetut vuoden 2027 säännöt sekä erikseen merkityt ehdotukset.

## 1. Tarkoitus ja soveltamisala

Tämä dokumentti määrittelee Frisbeegolfseura Mulligan Hooligansin (FGSMH)
viikkokisasarjojen ja Pro Tourin kilpailullisen rakenteen,
pisteytyksen ja tulosten vahvistamisperiaatteet.

RULES.md kuvaa **mitä kilpailusäännöt tarkoittavat**, riippumatta siitä,
miten tuloslaskenta toteutetaan. DESIGN.md kuvaa järjestelmän toiminnallisen
ja teknisen toteutuksen. README.md sisältää ohjelman käyttöohjeet.

Säännöt koskevat kilpailuvuotta 2027. Vuoden 2026 aineistoa käytetään
tietoisesti vertailu- ja hyväksymistestauksessa. Vuoden 2027 sääntöjä
ei sovelleta takautuvasti vuoden 2026 virallisiin tuloksiin.

Tässä dokumentissa päätetty sääntö ja ehdotus erotetaan toisistaan.
Avoin sääntö ei ole lupa tehdä automaattista teknistä ratkaisua.

## 2. Kilpailuvuoden rakenne – päätetty

Pro Tour muodostuu seitsemästä samanarvoisesta osakilpailusta.

| Tunniste | Kilpailu | Luonne |
|---|---|---|
| Q1 | Ensimmäinen viikkokisakausi | Sarjakilpailu |
| Q2 | Toinen viikkokisakausi | Sarjakilpailu |
| Q3 | Kolmas viikkokisakausi | Sarjakilpailu |
| Q4 | Neljäs viikkokisakausi | Sarjakilpailu |
| VUOSIKOKOUS | Vuosikokouskilpailu | Erilliskilpailu |
| SJOGREN | Sjögrenin pääkilpailu | Erilliskilpailu |
| MEIKKU | Meikku Challenge | Erilliskilpailu |

Jokainen viikkokisakausi muodostuu useasta osakilpailusta. Koko
viikkokisakauden lopullinen sijoitus on yksi Pro Tour -suoritus.

Erilliskilpailun lopullinen henkilökohtainen sijoitus on yksi
Pro Tour -suoritus riippumatta kilpailun kierrosten lukumäärästä.

Vuodesta 2027 alkaen Vuosikokous on ainoastaan itsenäinen Pro Tour
-osakilpailu. Sen tulosta ei lasketa mukaan Q2:n viikkokisapisteisiin.
Vuonna 2026 Vuosikokous kuului sekä Q2:een että Pro Touriin;
tämä oli tuolloin käytössä ollut kilpailurakenne.

Erilliskilpailuja ei lasketa viikkokisasarjojen osakilpailuiksi.
Sjögrenin mahdolliset joukkue- ja lämmittelykilpailut eivät ole
Pro Tour -suorituksia.

## 3. Viikkokisasarjojen pisteytys

### 3.1 Säilytettävät periaatteet – päätetty

- Jokaisella viikkokisalla on sama enimmäispistemäärä osallistujamäärästä riippumatta.
- Oma sijoitus suhteessa kilpailun osallistujajoukkoon määrittää sijoituspisteet.
- Neljänneksen sarjapisteisiin lasketaan kahdeksan parasta osakilpailutulosta.
- Osallistumisesta saa edelleen yhden osallistumispisteen.
- Osallistumispisteet kertyvät kaikista laskentaan hyväksytyistä osallistumiskerroista,
  myös niistä, joiden sijoituspisteet eivät kuulu kahdeksaan parhaaseen.
  DNF lasketaan osallistumiseksi; DNS ja DSQ eivät.
- Peruutettua viikkokisaa ei lasketa osallistumiskerraksi eikä kahdeksan
  parhaan tuloksen valintaan.
- Kauden sijoitus perustuu kokonaispisteisiin, suurimmasta pienimpään.
- Nykyinen jaetun sijoituksen periaate säilytetään: esimerkiksi
  1, 2, 2, 4. Samalle sijalle päätyneet saavat samat sijoituspisteet.

### 3.2 Sijoituspisteiden tarkennus – hyväksytty vuoden 2027 säännöksi

Vuoden 2027 erilliset sijoituspisteet skaalautuvat välille 1–100:

- Ensimmäinen sija: 100 pistettä.
- Yksin viimeiseksi sijoittunut: 1 piste.
- Muut sijoitukset skaalataan tasavälisesti näiden välille.
- Osallistumispiste on erillinen lisä, ei osa sijoituspistekaavaa.

Kun hyväksyttyyn sijoitusjärjestykseen kuuluu N pelaajaa (N >= 2)
ja pelaajan sijoitus on s, käytetään kaavaa:

```text
sijoituspisteet = round(1 + 99 * (N - s) / (N - 1))
```

Pyöristyssääntönä käytetään Pythonin round-käytäntöä
(tasan puolivälissä lähimpään parilliseen kokonaislukuun).

Esimerkki ilman tasatuloksia, kun kilpailussa on 20 pelaajaa:

| Sijoitus | Sijoituspisteet |
|---:|---:|
| 1 | 100 |
| 2 | 95 |
| 3 | 90 |
| 10 | 53 |
| 20 | 1 |

Jos viimeinen sijoitus on jaettu, yhteinen sijoitus määrää pisteet;
tällöin viimeiseksi päätyneet eivät välttämättä saa tasan yhtä pistettä.

Yhden pelaajan kilpailussa annetaan 100 sijoituspistettä, jos
kilpailu hyväksytään muutoin laskentaan.

Kauden kokonaispisteet vuoden 2027 mallilla:

```text
sarjapisteet = kahdeksan parhaan sijoituspistemäärän summa
               + hyväksyttyjen osallistumiskertojen lukumäärä
```

Jos pelaajalla on alle kahdeksan sijoitustulosta, kaikki hänen
hyväksytyt sijoituspistemääränsä lasketaan mukaan.

Esimerkiksi 12 hyväksyttyä osallistumista ja kahdeksan voittoa
tuottaisivat 812 pistettä.

Vuoden 2026 nykyinen 101–1-toteutus ja sen regressiotestit säilytetään
vertailukohtana. Vuoden 2027 normaali ajo käyttää 1–100-kaavaa.
Molempia kaavoja voidaan käyttää rinnakkaislaskennassa eksplisiittisellä
sääntöversion perusteella; kaavaa ei johdeta tiedostonimestä tai
Metrix-tunnuksesta.

## Hyväksymistestaus 27.12.2026

Todellisella vuoden 2026 Q4-aineistolla testattiin vuoden 2027 1–100-
pisteytys ja Pro Tour -raportti. Q4:n sarjataulukko, Pro Tour -taulukko
ja Excel-raportti muodostuivat onnistuneesti.

Meikun uudelleenlaskennassa:

- Antti Sukava sai 165 DNF-pistettä ja kokonaispisteet 2005.
- Jani Huttunen sai 165 DNF-pistettä ja kokonaispisteet 1140.
- Sarjasijoitukset päivittyivät.
- DNF-merkintä ja pisteet näkyivät yhdessä raportissa.

Tämä on todellisen kilpailuaineiston hyväksymistestaus, ei vuoden 2026
virallisten tulosten takautuva muutos.

## 4. Pro Tour -pisteytys – päätetty

Vuodesta 2027 alkaen kaikissa seitsemässä osakilpailussa käytetään
samaa D-pisteasteikkoa. Aiemmasta kilpailutasojen mukaisesta
pisteytyksestä luovutaan.

Kaikki seitsemän osakilpailua lasketaan kokonaispisteisiin;
heikointa tulosta ei pudoteta. Enimmäispistemäärä on 7000.

Kvartaalikilpailujen Pro Tour -pisteet määräytyvät seuran oman
viikkokisalaskennan sarjasijoituksesta, eivät Metrixin
omasta tour-rankingista. Erilliskilpailujen pisteet määräytyvät
henkilökohtaisen loppusijoituksen perusteella.

### 4.1 D-pisteasteikko

| Sija | Pisteet | Sija | Pisteet |
|---:|---:|---:|---:|
| 1 | 1000 | 21 | 215 |
| 2 | 850 | 22 | 205 |
| 3 | 750 | 23 | 195 |
| 4 | 675 | 24 | 185 |
| 5 | 625 | 25 | 175 |
| 6 | 575 | 26 | 165 |
| 7 | 550 | 27 | 155 |
| 8 | 525 | 28 | 145 |
| 9 | 500 | 29 | 135 |
| 10 | 475 | 30 | 125 |
| 11 | 450 | 31 | 115 |
| 12 | 425 | 32 | 105 |
| 13 | 400 | 33 | 95 |
| 14 | 375 | 34 | 85 |
| 15 | 350 | 35 | 75 |
| 16 | 325 | 36 | 65 |
| 17 | 300 | 37 | 55 |
| 18 | 275 | 38 | 45 |
| 19 | 250 | 39 | 35 |
| 20 | 225 | 40 | 25 |

- Hyväksytty sijoitus 41 tai huonompi: 25 pistettä.
- Ei osallistumista, DNS tai DSQ: 0 pistettä.
- DNF: pisteet määräytyvät DNF:lle annetun sijoituksen mukaan.
- Peruutettu osakilpailu: ei pisteitä.
- Jaettu sijoitus: jokainen samalle sijalle sijoittunut saa kyseisen
  sijan täydet pisteet (esimerkiksi jaettu toinen sija: 850 pistettä
  kummallekin). Pisteitä ei jaeta pelaajien kesken eikä keskiarvoisteta.

Täydellinen pisteasteikko ylläpidetään myös ohjelman
pisteytyskonfiguraatiossa. Konfiguraation ja tämän dokumentin tulee
vastata toisiaan.

### 4.2 Kokonaissijoitukset

Pelaajat järjestetään seitsemän osakilpailun yhteenlaskettujen
Pro Tour -pisteiden perusteella.

Nykyinen toimintatapa on jaettu kokonaissijoitus tasapisteissä
(esimerkiksi 1, 2, 2, 4). Mahdollinen erillinen tasapisteiden
ratkaisusääntö on vielä avoin; sellaista ei oteta käyttöön ilman
sääntöpäätöstä.

## 5. Hyväksytyt kilpailusuoritukset

Erilliskilpailun henkilökohtainen vahvistettu loppusijoitus on
ensisijainen Pro Tour -pisteiden peruste. Jos monikierroksiselle
kilpailulle ei ole suoraa loppusijoitusta, hyväksytysti kaikki
vaaditut kierrokset pelanneiden sijoitukset määräytyvät
kokonaisheittomäärän perusteella. Pienin kokonaistulos on paras.

Puuttuva tai keskeytetty kierros ei ole nollan heiton tulos.
Kesken jättäneen suoritusta ei sijoiteta hyväksytyn täyden
kilpailutuloksen edelle.

### 5.1 DNF, DNS ja DSQ – vahvistetut säännöt

- DNF: pelaaja aloitti mutta ei suorittanut kilpailua loppuun.
- DNS: pelaaja ei aloittanut kilpailua.
- DSQ: pelaajan kilpailusuoritus hylättiin.

| Tilanne | Viikkokisan sijoitus ja pisteet | Osallistumispiste | Erilliskilpailun ja Pro Tourin sijoitus/pisteet | Tallennus ja raportointi |
|---|---|---|---|---|
| Hyväksytty suoritus | Hyväksytty sijoitus ja kauden mukaiset sijoituspisteet. | 1 piste. | Vahvistettu sijoitus ja D-asteikon pisteet. | Tulos ja sijoitus näytetään normaalisti. |
| Osallistumatta | Ei sijoitusta eikä sijoituspisteitä. | 0. | Ei sijoitusta, 0 Pro Tour -pistettä. | Puuttuvaa pelaajariviä ei luoda; erotetaan tulevasta tai puuttuvasta aineistosta. |
| DNS | Ei sijoitusta eikä sijoituspisteitä. | 0; ei osallistumiseksi. | Ei sijoitusta, 0 Pro Tour -pistettä. | DNS-tila ja saatavilla olevat alkuperäiset tiedot säilytetään ja näytetään. |
| DNF | Sijoitetaan hyväksytysti suorittaneiden jälkeen. Useat DNF:t jakavat viimeisen sijan min-sijoitusperiaatteella. Pisteet vastaavat sijoitusta. | 1 piste. | Sijoitetaan hyväksytysti suorittaneiden jälkeen; D-pisteet määräytyvät DNF-sijoituksesta. | DNF-merkintä, UserID, sijoitus, tulokset ja keskeytystiedot säilytetään. |
| DSQ | Ei sijoitusta eikä sijoituspisteitä. | 0; ei osallistumiseksi. | Ei sijoitusta eikä Pro Tour -pisteitä. | Hylkäystila ja saatavilla olevat alkuperäiset tiedot säilytetään ja näytetään. |
| Puuttuva tai virheellinen aineisto | Sijoitusta tai pisteitä ei vahvisteta. | Ei lisätä osallistumista. | Sijoitusta tai Pro Tour -pisteitä ei vahvisteta. | Merkitään puuttuvaksi/ristiriitaiseksi; aiempaa ehjää aineistoa ei korvata virheellisellä. |

Jos alikierroksista ei saada yhtään hyväksyttyä loppusuoritusta eikä
kilpailua ole peruutettu, DNF-tiedot säilytetään, mutta ohjelma ei
automaattisesti vahvista voittajaa eikä Pro Tour -pisteitä. Tämän
erityistapauksen pisteytys vaatii erillisen sääntöpäätöksen.

Metrixin tekniset tilakoodit eivät yksin määritä seuran sääntöä.
Toteutuksen nykyinen varmennettu tulkinta on dokumentoitu DESIGN.md:ssä.
Tuntematon tilakoodi ei muutu hyväksytyksi tulokseksi.

## 6. Tulosten vahvistaminen ja sarjatilanne – päätetty

Kilpailulla on neljä rekisteriin asetettavaa tilaa:

| Tila | Merkitys |
|---|---|
| Tuleva (`upcoming`) | Kilpailu ei ole vielä alkanut. |
| Keskeneräinen (`ongoing`) | Kilpailusta voidaan laskea ajantasainen, epävirallinen tulos. |
| Vahvistettu (`completed`) | Kilpailun lopullinen tulos on tarkastettu ja vahvistettu. |
| Peruutettu (`cancelled`) | Järjestäjä on eksplisiittisesti peruuttanut kilpailun. |

Kilpailun päättymispäivä tai ajantasaisen aineiston saatavuus
ei yksin merkitse tulosten vahvistamista. Kilpailutoiminnasta
vastaava henkilö vahvistaa tulokset.

Pro Tourin raportoinnissa erotetaan:

- **VIR.**: vahvistettujen osakilpailujen viralliset kokonaispisteet.
- **YHT.**: viralliset pisteet ja keskeneräisistä kilpailuista
  saatavat ajantasaiset epäviralliset pisteet yhteensä.

Keskeneräisen kilpailun pisteet merkitään selvästi epävirallisiksi.
Ajantasainen sarjataulukko järjestetään YHT.-pisteiden mukaan.
Kauden lopullinen järjestys määräytyy vahvistetuista tuloksista.

Tuleva kilpailu, osallistumatta jättäminen, keskeytetty suoritus
ja puuttuva tulosaineisto eivät ole sama asia. Puuttuva tai
ristiriitainen aineisto ei oikeuta vahvistamaan tulosta.
Vanhentunutta keskeneräistä tulosta ei vahvisteta automaattisesti.

Peruutetusta kilpailusta ei myönnetä sijoitus-, osallistumis- eikä
Pro Tour -pisteitä. Peruutus on järjestäjän päätös, ei Metrix API:n
automaattisesti määrittämä tila. Peruutettu viikkokisa ei vaikuta
osallistumiskertoihin eikä kahdeksan parhaan tuloksen valintaan.
Peruutettu Pro Tour -osakilpailu säilyy taulukossa ilman pistesolun
laskennallista arvoa; VIR. ja YHT. eivät muutu sen tuloksista ja
teoreettinen enimmäispistemäärä pienenee 1000 pisteellä.
Aiempi tulosaineisto voidaan säilyttää auditointia varten, mutta se
ei vaikuta pisteisiin. Peruutusta ei palauteta automaattisesti aktiiviseksi.

## 7. Sääntöjen ylläpito ja hyväksyntä

Kilpailusääntöjä voidaan kehittää kausien välillä. Muutosten tulee
olla perusteltuja kilpailutoiminnan kannalta, ei yksinomaan
ohjelmiston toteutuksen helpottamiseksi.

Sääntömuutoksille määritellään voimaantulokausi.
Historiallisten tulosten toistettavuus säilytetään käyttämällä
kyseisen kauden hyväksyttyjä sääntöjä ja lähtöaineistoja.
Uuden pisteasteikon kokeilu vanhalla aineistolla on rinnakkaislaskenta,
ei vanhan vuoden virallisten tulosten korjaus.

Kilpailutoiminnasta vastaava henkilö hyväksyy sääntöpäätökset.
RULES.md, tekninen määrittely, pistekonfiguraatiot ja testit
pidetään keskenään yhdenmukaisina.

## 8. Päätöslista ja jatkotyöt

| ID | Asia | Tila |
|---|---|---|
| R-01 | Seitsemän samanarvoista Pro Tour -osakilpailua | Päätetty, 2027 |
| R-02 | Yhtenäinen D-pisteasteikko; kaikki seitsemän tulosta lasketaan | Päätetty, 2027 |
| R-03 | Vuosikokous vain erilliskilpailuna, ei Q2:ssa | Päätetty, 2027 |
| R-04 | Kahdeksan parasta viikkokisatulosta ja osallistumispisteet | Säilytetään |
| R-05 | Sijoituspisteasteikon tarkennus välille 1–100 | Ehdotus; rinnakkaislaskenta ja hyväksyntä |
| R-06 | Pyöristys ja yhden pelaajan erityistapaus uudessa kaavassa | Ehdotus |
| R-07 | DNF-, DNS- ja DSQ-tapausten pisteytys ja sijoitus | Päätetty, versio 0.3 |
| R-08 | Erillinen kokonaissarjan tasapisteiden ratkaisusääntö | Avoin; toistaiseksi jaettu sijoitus |
| R-09 | Virallisten ja epävirallisten tulosten erottaminen | Päätetty |
| R-10 | DNS: ei osallistumista, sijoitusta, osallistumispistettä tai Pro Tour -pisteitä | Päätetty, versio 0.3 |
| R-11 | Kilpailun eksplisiittinen peruutustila ja peruutuksen pistevaikutukset | Päätetty, versio 0.3 |
| R-12 | Kaikki-DNF-erilliskilpailun voittajan/pisteiden vahvistaminen | Avoin erityistapaus |

Ennen tuotantoon hyväksymistä ratkaistaan avoimet erityistapaukset, erotetaan
vuoden 2026 virallinen vertailuaineisto vuoden 2027 säännöillä
lasketuista vertailutuloksista ja täydennetään hyväksymistestit.

Tämä dokumentti ei itsessään valtuuta muuttamaan laskentakoodia.
Ehdotukset ja avoimet asiat käsitellään erillisinä sääntöpäätöksinä.
