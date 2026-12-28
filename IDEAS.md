# FGSMH Metrix – kehitysideat

**Päiväys:** 21.12.2026  
**Tila:** Kehitysjono / ehdotus toteutettavaksi myöhemmin

## 1. Tarkoitus

Kehittää tuloslaskentasovelluksen päivittäistä käytettävyyttä
ja raportointia. Tämä dokumentti ei muuta RULES.md:n kilpailusääntöjä
eikä korvaa DESIGN.md:n järjestelmämäärittelyä.

Vahvistetut kilpailusäännöt ja niiden automaattiset hyväksymistestit
on käsitelty omassa työvaiheessaan. IDEAS.md sisältää vain tulevia
käyttöliittymä- ja raportointiehdotuksia; se ei muuta RULES.md:n sääntöjä.
Jokainen muutos hyväksytään ja toteutetaan omana rajattuna kokonaisuutenaan.

## 2. CACHE-01 – Metrix-osakilpailujen tulosvälimuisti

**Tavoite:** Tämän toteutuksen osakilpailukohtaisten API-hakujen määrä
vähenee toistuvissa ajokerroissa.

- Välimuisti voi koskea vain peruttuja, aiemmin pelattuja tai muuten
  vahvistettuja osakilpailuja.
- Tulevia ja kesken olevia tuloksia ei cachedataan pitkäaikaisesti.
- Välimuistin tulee säilyttää Metrix Competition ID, API-vastaus,
  noutoaika sekä mahdollinen validointivirhe.
- Käytettyjen ja tallennettujen tulosten tulee säilyä yhtenäisinä
  myös välimuistin kanssa.
- Käyttöönottoa ei toteuteta tässä työvaiheessa.

## 3. CLI-01 – Luuppaava päävalikko

**Tila:** Toteutettu nykyisessä toiminnassa.

**Tavoite:** Toistuvat kilpailulaskennat onnistuvat käynnistämättä
ohjelmaa aina uudelleen.

Esimerkki käyttöliittymästä:

```text
=================================================
 FGSMH METRIX
 Kilpailuvuosi: 2027
 Oletuskilpailu: FGSMH 2027/Q1 (Metrix ID: ...)
=================================================
 1. Aseta oletuskilpailu
 2. Laske kilpailun tulokset
 3. Laske kilpailun ja Pro Tourin tulokset
 4. Laske vain Pro Tour
 0. Lopeta
-------------------------------------------------
 Valinta:
```

Oletuskilpailun nimi näytetään, jos se on saatavilla paikallisesta
aineistosta tai rekisteristä. Muussa tapauksessa näytetään tunnus.
Valikon avaaminen ei itsessään aiheuta Metrix API -kutsua.

### 3.1 Valintojen toiminta

| Valinta | Toiminta | Metrix-haku | Pro Tour -aineiston päivitys |
|---|---|---|---|
| 1 | Aseta oletuskilpailun tunnus | Ei | Ei |
| 2 | Laske valitun kilpailun tulokset | Kyllä, valitulle kilpailulle | Ei |
| 3 | Laske valitun kilpailun tulokset ja Pro Tour | Kyllä, valitulle kilpailulle | Kyllä, vain valitulle kilpailulle |
| 4 | Laske Pro Tour paikallisesta aineistosta | Ei | Ei |
| 0 | Lopeta ohjelma | Ei | Ei |

Valinta 1:
- Kysy Metrix-kilpailutunnus.
- Tarkista tunnuksen muoto (positiivinen kokonaisluku).
- Tallenna tunnus paikalliseen konfiguraatioon, jotta se säilyy ajokertojen välillä.
- Älä muuta kilpailujen tilaa tai kilpailurekisterin osakilpailutunnuksia.
- Tyhjä syöte peruuttaa muutoksen.

Valinnat 2 ja 3:
- Kysy kilpailutunnusta siten, että Enter käyttää oletuskilpailua.
- Manuaalisesti annettu tunnus koskee vain kyseistä ajokertaa,
  ellei käyttäjä erikseen vaihda oletuskilpailua.
- Jos oletuskilpailua ei ole määritelty, pyydä kelvollinen tunnus.
- Käytä olemassa olevaa sarja- ja erilliskilpailujen käsittelyä.
- Muodosta kyseisen kilpailun raportti.
- Valinta 2 ei laske eikä päivitä Pro Touria; sen Excel-raporttiin
  ei lisätä uutta Pro Tour -välilehteä.
- Valinta 3 päivittää valitun rekisteröidyn osakilpailun aineiston,
  laskee kokonaissarjataulukon ja lisää Pro Tour -raportin.
- Rekisterin määrittelemät erilliset tuloslähteet ja alikierrokset
  haetaan tarvittaessa kuten nykyisessä toteutuksessa.
- Jos valittu kilpailu ei kuulu Pro Touriin, raportoi siitä selkeästi.
  Älä muuta Pro Tour -aineistoa. Kilpailun raportti voidaan silti muodostaa.
- Jos päivitys epäonnistuu, älä esitä vanhaa tulosta uutena onnistuneena
  päivityksenä. Aiemman ehjän aineiston voi näyttää tilamerkinnällä.

Valinta 4:
- Käytä nykyisen `--protour-only`-toiminnon laskentalogiikkaa.
- Lue vain kilpailurekisteri, pistekonfiguraatio ja paikalliset tulosaineistot.
- Tulosta Pro Tour -sarjataulukko.
- Ehdotus: muodosta haluttaessa myös erillinen Pro Tour -Excel
  ilman viikkokisavälilehtiä. Esimerkiksi `FGSMH_Pro_Tour_2027.xlsx`.
  Tämä lisäys voidaan toteuttaa erillisenä työvaiheena.
- Älä vahvista keskeneräisiä tuloksia tai muuta osakilpailujen aineistoa.

### 3.2 Valikon yleinen toiminta

- Palaa päävalikkoon jokaisen toiminnon jälkeen.
- Virheellinen valinta tai syöte antaa lyhyen, ymmärrettävän
  virheilmoituksen ja mahdollisuuden yrittää uudelleen.
- Käyttäjä voi lopettaa valinnalla 0. Ctrl+C ja EOF käsitellään hallitusti;
  keskeytetty tallennus ei saa rikkoa aiempaa ehjää aineistoa.
- Älä tyhjennä terminaalia automaattisesti laskennan jälkeen,
  sillä käyttäjän pitää voida palata aiempiin tulosteisiin.
- Säilytä nykyinen `--protour-only` ja muut olemassa olevat
  komentorivitoiminnot. Valikko ei saa estää automatisoitua käyttöä.
- Käytä ensisijaisesti nykyisiä riippuvuuksia. Tavallinen tekstivalikko
  riittää; erillistä TUI-kehystä ei tarvitse lisätä.

### 3.3 Hyväksymiskriteerit

- Oletustunnus säilyy ohjelman uudelleenkäynnistyksen yli.
- Enter käyttää oikein oletuskilpailua.
- Vaihtoehto 2 ei muuta Pro Tourin JSON-aineistoa.
- Vaihtoehto 3 muuttaa vain valitun osakilpailun aineistoa ja
  muodostaa ajantasaisen Pro Tour -raportin.
- Vaihtoehto 4 tekee nolla Metrix API -kutsua.
- Toistuvat ajot, virhesyötteet, peruutus ja lopetus toimivat hallitusti.
- Aiemmat regressiotestit läpäisevät edelleen.

## 4. REPORT-01 – Pro Tour -raportin väritys

**Tila:** Toteutettu nykyisessä terminaali- ja Excel-raportissa.

**Tavoite:** Kilpailun tila tunnistetaan nopeasti yhdellä silmäyksellä.
Väri ilmaisee kilpailun tilaa, ei pistemäärää tai pelaajan menestystä.

### 4.1 Ehdotettu väripaletti

Käytä alla olevia täsmällisiä värejä lähtökohtana. Terminaalin värit
ovat tekstin värejä, eivät taustavärejä. Excelissä värit ovat
sarakeotsikon täyttövärejä; pistetekstin värit valitaan erikseen.

| Tila | Merkitys | Terminaali, tumma tausta (HEX / RGB) | Excel-otsikko (HEX) | Excel-otsikkoteksti |
|---|---|---|---|---|
| completed | Vahvistettu | #6496D8 / 100,150,216 | #244A83 | #FFFFFF |
| ongoing | Keskeneräinen | #B1D7FF / 177,215,255 | #BDDDFB | #17365D |
| upcoming | Tuleva | #858B94 / 133,139,148 | #545B66 | #FFFFFF |
| cancelled | Peruutettu | #858B94 / 133,139,148 | #545B66 | #FFFFFF |

Vahvistettu on tummemman sininen suhteessa keskeneräiseen.
Terminaalin tummansinistä on kuitenkin vaalennettu tarkoituksellisesti,
jotta teksti säilyy luettavana tummalla taustalla.

Ehdotettu vaalean terminaalitaustan paletti, jos käyttäjä valitsee sen:

| Tila | HEX | RGB |
|---|---|---|
| completed | #244A83 | 36,74,131 |
| ongoing | #326FA8 | 50,111,168 |
| upcoming | #606770 | 96,103,112 |

Excelissä säilytä pistesolujen normaali vaalea tausta ja käytä
tekstiväreinä vaalean terminaalitaustan palettia. Älä käytä vaaleaa
sinistä tekstiä valkoisella taustalla. Otsikot erottavat tilat
myös täyttövärillään.

### 4.2 ANSI-toteutus

24-bittinen ANSI-väritys tummalle terminaalitaustalle:

```python
STATUS_COLORS = {
    "completed": "\033[38;2;100;150;216m",
    "ongoing":   "\033[38;2;177;215;255m",
    "upcoming":  "\033[38;2;133;139;148m",
}
RESET = "\033[0m"
```

Koodiesimerkki ilmaisee tavoitevärityksen, ei vaadittua sisäistä
toteutustapaa. Hyödynnä nykyistä raportointikoodia.

- Väritä kilpailun sarakeotsikko ja kilpailukohtaiset pistesolut
  yhtenäisesti tilan mukaan.
- Muotoile sarakkeen leveys ennen ANSI-värikoodien lisäämistä;
  värikoodeja ei lasketa mukaan näkyvän tekstin leveyteen.
- Nollaa väri jokaisen väritetyn kentän jälkeen.
- Älä muuta viikkokisojen nykyistä vihreä/punainen/harmaa-värisemantiikkaa.
- Käytä väritöntä tulostetta, kun stdout ei ole interaktiivinen
  terminaali tai käyttäjä on pyytänyt värittömyyttä (esim. NO_COLOR).
- Ehdotus: lisää tarvittaessa `--no-color`-valitsin. Älä edellytä
  uusia ulkoisia kirjastoja tämän toteuttamiseksi.

### 4.3 Merkinnät ilman värejä

Väri ja tieto kilpailun tilasta perustuvat samaan raporttimalliin.
Älä johda kilpailun vahvistustilaa pelkästään päivämäärästä.

- Keskeneräinen sarake: tähti otsikossa, esimerkiksi Q2*.
- Tuleva kilpailu: viiva pistesoluissa.
- Osallistumatta jättäminen: ehdotuksena 0 tai viiva, mutta selitteessä
  on erotettava se tulevasta kilpailusta (esim. tuleva sarake otsikolla Q3–).
- Puuttuva tai ristiriitainen aineisto: ehdotuksena ? ja selkeä varoitus.
- Peruutettu kilpailu: oma otsikkomerkintä ja tyhjä pistesolu.
- Keskeytys/hylkäys: näytä soveltuva tilamerkintä, jos tieto on saatavilla;
  älä ratkaise avoimia pisteytyssääntöjä raportointimuutoksen yhteydessä.
- Vanhentunutta keskeneräistä aineistoa ei saa näyttää vahvistettuna,
  vaikka kilpailurekisterissä olisi jo completed-tila.

Pidä merkintätapa yhtenäisenä terminaalissa ja Excelissä.
Säilytä nykyinen erottelu tulevan kilpailun, osallistumatta
jättämisen sekä puuttuvan aineiston välillä myös värittömänä.

Esimerkkiselite:
```text
* = epävirallinen tulos | – = tuleva kilpailu
0 = ei osallistunut | ? = tulosaineisto puuttuu tai on ristiriitainen
```

Merkintöjen lopullinen esitystapa tarkistetaan nykyisen toteutuksen
ja RULES.md:n kanssa ennen käyttöönottoa.

### 4.4 Hyväksymiskriteerit

- Neljä kilpailutilaa ovat visuaalisesti erotettavissa.
- Teksti on luettavissa tummalla terminaalitaustalla.
- Taulukon sarakkeet pysyvät linjassa värien kanssa ja ilman värejä.
- Putkitettuun tai värittömään tulosteeseen ei jää ANSI-koodeja.
- Excel-otsikot ja pistesolut käyttävät sovittua tilapalettia.
- Epävirallinen ja puuttuva aineisto eivät näytä vahvistetuilta.
- Väritys ei vaikuta pisteisiin, sijoituksiin eikä tallennettuun aineistoon.

## 4. REPORT-02 – VIR.-sarakkeen tarpeellisuus

**Tila:** Ehdotus, vaatii hyväksynnän.

VIR. sisältää vahvistettujen kilpailujen pisteet. YHT. sisältää lisäksi
ajantasaiset epäviralliset pisteet. Ajantasaisen sarjatilanteen
seurannassa YHT. on useimmiten käytettävämpi tieto.

Ehdotus:
- Oletustulosteessa esitetään vain YHT.-kokonaispisteet.
- Epävirallisuus ilmaistaan sarakeotsikoissa, väreissä ja selitteessä.
- Virallisten kokonaispisteiden laskenta säilyy ennallaan.
- VIR. voidaan näyttää laajennetussa raportissa, esimerkiksi
  erikseen määriteltävällä `--show-official`-valitsimella.
- Excelissä VIR. voidaan säilyttää toistaiseksi, jotta raportin
  sisältämä virallinen vertailutieto on edelleen käytettävissä.

Ehdotettu normaalin terminaalitulosteen rakenne:

```text
SIJA  PELAAJA  Q1  Q2*  Q3–  Q4–  VUOSIKOKOUS  SJÖGREN  MEIKKU  YHT.
```

Jos jokin osakilpailu on epävirallinen tai aineisto puutteellinen,
raportista tulee edelleen käydä ilmi, ettei YHT. ole lopullinen
vahvistettu vuositulos.

Hyväksymiskriteeri: raportin sarakkeiden muuttaminen ei muuta laskentaa,
järjestystä, virallisten pisteiden arvoa eikä paikallisia JSON-tiedostoja.

## 5. Myöhempi kehitys

- Yleiskäyttöinen kilpailuvuoden vaihtaminen ja vuosikohtainen
  asetusten, tulosaineistojen ja arkistojen hallinta.
- `schema_version`-kenttä tulosaineistoihin ja
  yhteensopivuuden sekä vanhojen tiedostojen migrointihallinta.
- Osakilpailujen API-tulosvälimuisti, jossa noudon
  onnistuminen, ajanhetki ja invalidointiperuste säilyvät.
- Laajempi lähdekoodin refaktorointi erillisiin API-, laskenta-,
  tallennus- ja CLI-kerroksiin.
- Muut käyttöönoton kannalta tarpeettomat käyttöliittymä- ja
  raportointiparannukset, kuten yleiskäyttöinen välimuistiasetus
  ja erilliset tuotantoonottotyökalut.

## 6. Toteutusjärjestys

PRE-01:n sääntöjen yhdenmukaistaminen, historiallisen testiaineiston
erottaminen sekä DNS/DNF/DSQ- ja peruutussääntöjen testaus on toteutettu.
Kaikki-DNF-erilliskilpailun pisteytys ja kvartaalin API-tilatiedon lähde
jäävät dokumentoiduiksi avoimiksi asioiksi; ne eivät estä erillisten
käyttöliittymäideoiden arviointia, mutta niitä ei ratkaista käyttöliittymätyössä.

| ID | Tehtävä | Tila |
|---|---|---|
| PRE-01 | Kilpailusääntöjen vahvistaminen ja hyväksymistestaus | Toteutettu; avoimet rajatapaukset DESIGN.md:ssä |
| PRE-02 | Koodikatselmointi ja tarvittava refaktorointi | Omana työvaiheenaan |
| PRIV-01 | Paikallisten tulos-JSONien ja pelaajatunnisteiden poistaminen/anonymisointi julkisesta Git-aineistosta | Julkisen milestone-version vapautuseste; Git-toimet käyttäjälle |
| DATA-01 | Statuskentättömien vanhojen tulosaineistojen tuonti- ja vahvistuskäytäntö | Päätettävä; ei saa automaattisesti vahvistaa tilaa |
| CLI-01 | Luuppaava valikko ja pysyvä oletuskilpailu | Toteutettu |
| REPORT-01 | Pro Tour -väripaletti ja tilamerkinnät | Toteutettu |
| REPORT-02 | VIR.-sarakkeen esitystavan tarkennus | Päätettävä |
| REPORT-03 | Erillinen Pro Tour -Excel paikallisajosta | Valinnainen jatkoidea |
| REL-01 | Sovelluksen versionumeron automaattinen yhteys banneriin ja Python-pakettiin | Ehdotus; estää versionumeron ajantasaisuuden kuivumiseksi |
| REL-02 | Julkaisuversiolle erillinen smoke-testikomento bannerista, CLI-valikosta ja vain-paikallista Pro Touria käyttävästä raportista | Ehdotus; ei korvaa koko testipakettia |
| STORAGE-01 | Vanhan arkistopolun käsittelyyn vaihtoehtoinen aikaleimainen arkistonimi | Ehdotus; nykyinen varmistus estää vanhan aineiston ylikirjoituksen |

## 7. Ohje toteuttavalle agentille

1. Lue RULES.md, DESIGN.md, README.md, IDEAS.md sekä nykyinen lähdekoodi ja testit.
2. Selvitä, mitä tästä kehitysjonosta on jo toteutettu.
3. Raportoi ristiriidat ja ehdota pienet, erikseen hyväksyttävät muutokset.
4. Älä muuta pisteytyssääntöjä, kilpailujen vahvistustilaa tai
   vuoden 2026 hyväksymisvertailua käyttöliittymämuutosten yhteydessä.
5. Lisää hyväksytylle muutokselle automaattiset testit käyttäen
   mockattuja API-kutsuja, väliaikaisia tiedostoja ja
   versionhallittuja anonymisoituja tai synteettisiä fixtureja.
   Älä käytä paikallisia Excel-raportteja testien lähtöaineistona.
6. Aja koko testipaketti jokaisen työvaiheen jälkeen.
7. Päivitä RULES.md vain hyväksyttyjen sääntöpäätösten perusteella;
   päivitä DESIGN.md ja README.md vastaamaan toteutunutta toimintaa.
8. Raportoi muutos, testitulokset ja avoimet kysymykset.
9. Älä yhdistä muutoksia main-haaraan ilman erillistä hyväksyntää.

Tämä kehitysjono ei ole toimeksianto toteuttaa kaikkia ideoita kerralla.
