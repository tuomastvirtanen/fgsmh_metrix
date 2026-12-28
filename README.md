# FGSMH Metrix-Laskuri 🏆

Automaattinen pistelaskuri **Frisbeegolfseura Mulligan Hooligans ry**:n viikkokisoihin. Ohjelma hakee tiedot suoraan Discgolf Metrixin rajapinnasta ja laskee sarjapisteet seuran sääntöjen mukaan.

Tuomas Virtanen 2026-03-27

## Dokumentaation vastuut

- [RULES.md](RULES.md) on kilpailusääntöjen ensisijainen lähde.
- [DESIGN.md](DESIGN.md) kuvaa nykyisen teknisen toteutuksen ja sen tunnetut erot sääntöihin.
- [METRIX.md](METRIX.md) kuvaa Metrix-kilpailujen perustamisen ja tulosten vahvistustarkistukset.
- [DEPLOYMENT.md](DEPLOYMENT.md) sisältää täsmällisen tuotantoonotto-, tarkistus- ja palautusohjeen.
- [IDEAS.md](IDEAS.md) sisältää ehdotetut tulevat kehitystyöt.
- Tämä README sisältää käyttöönotto- ja käyttöohjeet.

## Nykyinen pistelaskennan toteutus

Kvartaalisarjojen viikkokisojen henkilökohtaiset tulokset ja tilat
hankitaan osakilpailujen Metrix-tunnuksilla `api.php?content=result`.
Kvartaalin `TourResults.EventResults` käytetään täsmäytyksenä;
pelaajat yhdistetään `UserID`-tunnisteella. Tulosta ei vahvisteta,
jos osakilpailun haku epäonnistuu, kilpailu on tuleva/peruutettu
tai yksittäistulos on ristiriidassa aggregaatin kanssa.

Vuoden 2027 normaali viikkokisalaskenta käyttää hyväksyttyä 1–100-kaavaa:
`round(1 + 99 * (N - rank) / (N - 1))`. Yhden pelaajan kilpailussa
voittaja saa 100 pistettä; yksin viimeinen saa yhden pisteen. Kahdeksan
parhaan sijoituspistesumman lisäksi lisätään hyväksytyt osallistumispisteet.

Vuoden 2026 101–1-toteutus säilytetään historiallisena vertailumallina:
`round((100 * (N - rank + 1) / N) + 1)`. Rinnakkaislaskenta valitaan
eksplisiittisellä sääntöversiolla, ei tiedostonimen tai Metrix-tunnuksen
perusteella.

Vanha `Sarjapisteet`-välilehti ja nykyisen kaavan `uusi_Pisteet`-välilehti
ovat raportin vertailuja. Niitä ei pidä käsitellä itsenäisinä vuoden 2026
virallisina tuloksina.

## Käyttöönotto

Varmista, että koneellasi on [uv](https://docs.astral.sh/uv/) asennettuna.

```bash
# Kloonaa repo
git clone <repository-url> fgsmh_metrix
cd fgsmh_metrix

# Luo paikalliset asetustiedostot mallien pohjalta (vain jos ne puuttuvat)
mkdir -p config
cp -n templates/competitions_2027.json config/
cp -n templates/scoring_2027.json config/

# Aja normaali interaktiivinen ajokerra
uv run metrix_fgsmh.py

# Laske Pro Tour vain paikallisista JSON-tulosaineistoista
uv run metrix_fgsmh.py --protour-only

# Onnistuu myös pythonin venv:llä lisäämällä pandas ja openpyxl modulet (esim. pip:lla)
```

## Päävalikko

Normaali interaktiivinen ajo avaa luuppaavan päävalikon, joka näyttää
kilpailuvuoden ja oletuskilpailun. Valinnat ovat:

- 1: aseta pysyvä oletuskilpailun Metrix-tunnus
- 2: laske kilpailun tulokset päivittämättä Pro Tour -aineistoa
- 3: laske tulokset ja päivitä valitun rekisteröidyn osakilpailun aineisto
- 4: laske Pro Tour vain paikallisesta aineistosta
- 5: hallitse aktiivisen kilpailuvuoden paikallisia tulosaineistoja
- 0: lopeta

Kilpailutunnusta kysyttäessä Enter käyttää tallennettua oletustunnusta.
Manuaalisesti annettu tunnus koskee vain kyseistä ajokertaa.

`--protour-only` säilytetään erillisenä ei-interaktiivisena toimintona.

## Kilpailuvuoden hallinta

Päävalinnan 5 toiminnoista aktiivisen vuoden nollaus arkistoi paikallisen
`data/<vuosi>/`-tulosaineiston aikaleimattomaan
`data/archives/<vuosi>/`-hakemistoon. Nollaus ei tee Metrix API -kutsuja,
eikä muuta kilpailurekisteriä, pistetietoja tai oletuskilpailua.

Toiminto näyttää aktiivisen vuoden, arkistoitavat tiedostot, arkistokohteen
ja säilytettävät asetukset. Vahvistus vaaditaan muodossa `NOLLAA 2027`.
Jos kohde on jo olemassa tai arkistointi epäonnistuu, aktiivista
tulosaineistoa ei tyhjennetä.

Nykyinen toteutus tukee aktiivisen 2027-vuoden turvallista nollausta.
Yleiskäyttöinen uuden 2028- tai muun vuoden alustaminen on jätetty
erilliseksi jatkokehitystyöksi, koska tulos- ja asetustiedostopolut ovat
nykyisessä toteutuksessa vuoden 2027 kiinteitä polkuja.

## Pro Tour -raportin viimeistely

Terminaaliraportissa kilpailun tilaa vastaava 24-bittinen teksti väritetään
completed-, ongoing-, upcoming- ja cancelled-tiloissa. Terminaalin väri
poistetaan automaattisesti `NO_COLOR`-ympäristömuuttujan ollessa asetettu
tai kun tuloste ei ole interaktiivisessa terminaalissa.

Excelin Pro_Tour-välilehdessä sarakeotsikoille ja kilpailukohtaisille
pistesoluille asetetaan tilakohtainen täyttö- ja tekstiväri. Tavalliset
pisteet säilyvät numeerisina. DNF, DNS, DSQ, puuttuva ja ristiriitainen
aineisto säilytetään selkeinä tekstimerkintöinä.

## Pro Tour 2027

Vuoden 2027 seitsemän osakilpailun rakenne määritellään tiedostossa
[templates/competitions_2027.json](templates/competitions_2027.json).
Pohjan `metrix_id`-arvot ovat tarkoituksella `null` ja tilat `upcoming`.
Täytä paikalliseen `config/competitions_2027.json`-tiedostoon todellinen
Metrix Competition ID vasta, kun se on vahvistettu. Älä käytä arvauksia
tai vuoden 2026 kilpailutunnuksia.

Pisteasteikon malli on tiedostossa
[templates/scoring_2027.json](templates/scoring_2027.json).
Vuoden 2027 Pro Tourin D-pisteasteikko on määritelty RULES.md:ssä eikä
sitä pidä kovakoodata Python-lähdekoodiin.

`config/` sisältää paikalliset, Gitistä ohitetut asetustiedostot.
Yllä olevat `cp -n`-komennot eivät korvaa olemassa olevia asetuksia.
Älä kopioi `tests/fixtures/historical_2026/`-aineistoa tuotantokonfiguraatioksi.

Vuodesta 2027 Vuosikokous on itsenäinen Pro Tour -osakilpailu eikä kuulu
Q2-sarjaan. Vuoden 2026 päällekkäisyys on historiallista testikontekstia.
Sääntöpäätökset ovat RULES.md:ssä; toteutuksen poikkeamat ja DNF/DNS/DSQ:n
tekninen käsittely ja tunnetut Metrix API:n rajoitteet ovat DESIGN.md:ssä.

Kilpailutila on asetettava rekisterissä:

- `upcoming`: kilpailua ei ole alkanut.
- `ongoing`: tulokset ovat keskeneräisiä ja epävirallisia.
- `completed`: tulokset on vahvistettu.
- `cancelled`: järjestäjä on eksplisiittisesti peruuttanut kilpailun.

Peruutetusta kilpailusta ei lasketa pisteitä. Aiempi tulosaineisto
säilytetään, mutta ohitetaan Pro Tour -laskennassa. Yksittäisiä
peruutettuja viikkokisoja varten sarjarekisterissä voi käyttää
`cancelled_event_ids`-listaa ilman koko kvartaalin peruuttamista.

Tulokset tallennetaan tiedostoihin `data/2027/<osakilpailu>.json`.
Uusi onnistunut haku korvaa vain kyseisen osakilpailun tulosaineiston.
Keskeneräisen kilpailun tilan muuttaminen `completed`-tilaksi ei
vahvista vanhaa aineistoa: aineisto täytyy päivittää uudella haulla
tai erillisellä vahvistusmenettelyllä.
`data/` on paikallista tulosdataa eikä sitä pidä lisätä julkiseen
versionhallintaan. `.gitignore` ei poista jo Gitissä seurattuja tiedostoja.

Excel-raportit luodaan kansioon `excel-export/`.

Normaalilla ajokerralla syötetään Metrix Competition ID. Tyhjä syöte
käyttää kilpailurekisterin oletuskilpailun ID:tä vain, jos se on
määritetty; muutoin ohjelma pyytää käyttäjältä tunnuksen eikä käytä
historiallista oletustunnusta. Ohjelma hakee vain kyseisen kilpailun
tiedot. `--protour-only` ei tee Metrix API -kutsuja, vaan muodostaa
taulukon paikallisista JSON-tiedostoista.

VIR. sisältää vain `completed`-kilpailujen pisteet. YHT. sisältää lisäksi
`ongoing`-kilpailujen ajantasaiset pisteet.

Metrixin tulosriveillä `DNF`, `DNS` ja `DQ` käsitellään RULES.md:n
mukaisesti (sisäinen hylkäystila on `DSQ`). DNF:n sijoitus ja pisteet
näytetään DNF-merkinnän kanssa; DNS ja DSQ eivät saa sijoitusta tai
pisteitä. Kvartaalin `TourResults.EventResults` ei sisällä
osakilpailukohtaista tilatietoa kaikissa tarkastetuissa vastauksissa,
joten ohjelma ei päättele DNF/DNS/DSQ-tilaa pelkästä nollasta tai
puuttuvasta arvosta. Tämä API-lähteen rajoite on kuvattu DESIGN.md:ssä.

## Hyväksymistestaus 27.12.2026

Todellisella vuoden 2026 Q4-aineistolla testattiin vuoden 2027 1–100-
pisteytys:

- Q4:n sarjataulukko muodostui uudella pistekaavalla.
- Pro Tour -taulukko muodostui.
- Excel-raportti muodostui ja näytti DNF-pisteet.

Meikun aikaisemmin tallennettu vanhentunut JSON-aineisto ei sisältänyt
uuden DNF-pisteytyksen edellyttämiä sijoituksia. Uudelleenlaskennan
jälkeen todettiin:

- Pelaaja A: 165 DNF-pistettä, kokonaispisteet 2005.
- Pelaaja B: 165 DNF-pistettä, kokonaispisteet 1140.
- Sarjasijoitukset päivittyivät oikein.
- DNF-merkintä ja DNF-pisteet näkyivät raportissa yhdessä.

Nämä tulokset ovat todellisen aineiston hyväksymistestausta, eivät
vuoden 2026 virallisia tuloksia.

## Tuotantoonottotarkistus 4.1.2027

- [ ] Lopullinen koodikatselmointi.
- [ ] Koko `uv run pytest -q`-testipaketin ajaminen.
- [ ] Aloitusbannerin version ja sääntötekstin tarkistus.
- [ ] CLI-päävalikon, terminaalivärityksen ja Excel-raportoinnin tarkistus.
- [ ] Testiaineiston turvallinen arkistointi ja nollaus.
- [ ] Paikallisen vuoden 2027 tuotantokonfiguraation alustaminen.
- [ ] Vuoden 2026 testikilpailutunnusten poistaminen aktiivisesta konfiguraatiosta.
- [ ] Q1/2027-kilpailun tunnuksen ja oletuskilpailun asettaminen.
- [ ] Tulevien osakilpailujen tilojen tarkistaminen.
- [ ] Git-merge ja tuotantoversion tagitus käyttäjän toimesta.

## Uuden kilpailuvuoden käyttöönotto

1. Päivitä pistekonfiguraation malli `templates/`-hakemistossa ja kopioi
   se paikalliseksi tiedostoksi `config/`-hakemistoon. Älä ylikirjoita
   olemassa olevaa paikallista asetusta automaattisesti.
2. Luo tuotantorekisteri seitsemälle osakilpailulle. Käytä `upcoming`-tilaa
   ja jätä Metrix-ID tyhjäksi, kunnes se on vahvistettu.
3. Säilytä edellisten vuosien tunnukset ja testidata
   `tests/fixtures/<vuosi>/`-hakemistossa, ei tuotantomallissa.
4. Lisää vuosikohtaiset tulostiedostot `data/<vuosi>/`-hakemistoon.
5. Älä muuta aikaisempien vuosien tallennettuja tuloksia tai sääntöversioita.

## Testaus

```bash
uv run pytest -q
```

Testien tulee toimia ilman paikallisia Excel-raportteja tai
Metrix API -yhteyttä. Testiaineiston provenienssi ja puuttuvat riippumattomat
vertailuarvot on kuvattu `tests/fixtures/`-hakemistossa.
