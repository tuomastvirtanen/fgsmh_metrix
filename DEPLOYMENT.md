# FGSMH Metrix v1.0.0 – tuotantoonotto

Tämä ohje on tarkoitettu käyttäjän käsin suoritettavaksi. Agentti ei saa
käyttää ohjeen komentoja todellisen aineiston nollaukseen, paikallisten
konfiguraatioiden muuttamiseen, Git-mergeen tai tagitukseen.

## 1. Ennakkovaatimukset

- Käytä hyväksyttyä v1.0.0-version lähdekoodia.
- On asennettu Python 3.14 tai uudempi ja `uv`.
- On varmuuskopio paikallisista `config/`, `data/` ja `excel-export/`-kansioista.
- Kilpailutunnukset on vahvistettu Metrixistä tai muusta virallisesta lähteestä.
- Puuttuvaa Metrix-ID:tä ei arvata.
- Oikea Q1-tunnus, pistekonfiguraatio, kilpailujen tilat ja oletuskilpailu
  vahvistetaan ennen käyttöönottoa.

Paikalliset `config/`-, `data/`- ja `excel-export/`-kansiot eivät ole
versionhallinnan tuotantosisältöä. Ei myöskään kopioida
`tests/fixtures/historical_2026/`-aineistoa tuotantoon.

## 2. Gitin hyväksyntä ja tarkistus

Suorita ennen mergeä:

```bash
git --no-pager status --short --branch
git --no-pager diff --check
uv run pytest -q
```

Vain puhtaassa hyväksytyssä työpuussa jatketaan. `git status` ei saa näyttää
tulevia paikallisia asetuksia, tulosaineistoja tai Excel-raportteja, jos ne
on jo seurattuja tai ne on luotu väärin. Paikalliset kansiot ohitetaan
versionhallinnassa, mutta jo seuratut tiedostot poistetaan versionhallinnan
seurannasta erillisellä hyväksytyllä menetelmällä, ei
tuhoutumiseen tarkoitettua Git-komentoa käyttäen.

## 3. Testiaineiston arkistointi

Älä suorita tuotantodataa nollaavaa valintaa 5 ennen tätä vaihetta.
Luonnollinen varmistus on testata nollaus väliaikaisilla tiedostoilla:

```bash
uv run pytest -q tests/test_integration.py -k "active_year_reset"
```

Jos todellista vuosinollaus tarvitaan myöhemmin, tee varmuuskopio ensin:

```bash
tar -czf "../fgsmh_data_$(date +%Y%m%d_%H%M%S).tar.gz" data/
tar -czf "../fgsmh_config_$(date +%Y%m%d_%H%M%S).tar.gz" config/
```

Todellinen nollaus tehdään vasta erillisessä hyväksynnässä ohjelman
päävalinnan valinnalla 5. Ohjelma:

1. näyttää arkistoitavat `data/2027/*.json`-tiedostot;
2. näyttää kohteen `data/archives/2027/`;
3. kysyy tarkan vahvistuksen `NOLLAA 2027`;
4. arkistoi aineiston ja poistaa vain aktiivisen vuoden tulostiedostot;
5. säilyttää kilpailurekisterin, pistekonfiguraation ja oletuskilpailun.

Nollaus ei saa poistaa vanhaa arkistoa. Jos `data/archives/2027/` on jo
olemassa, nollaus keskeytyy.

## 4. Tuotantokonfiguraation käyttöönotto

Jos koneella ei ole paikallisia asetuksia, kopioi asetuspohjat:

```bash
mkdir -p config
cp -n templates/competitions_2027.json config/
cp -n templates/scoring_2027.json config/
```

Jos tiedostot ovat jo olemassa, älä korvaa niitä `cp -n`-komennolla.
Tarkista asetukset ennen muokkausta:

```bash
uv run python - <<'PY'\nimport json\n\nwith open('config/competitions_2027.json', encoding='utf-8') as f:\n    registry = json.load(f)\nwith open('config/scoring_2027.json', encoding='utf-8') as f:\n    scoring = json.load(f)\n\nassert registry['season'] == 2027\nassert set(registry['competitions']) == {'Q1','Q2','Q3','Q4','VUOSIKOKOUS','SJOGREN','MEIKKU'}\nassert all(c['status'] == 'upcoming' for c in registry['competitions'].values())\nassert scoring['season'] == 2027\nassert scoring['scoring_system'] == 'unified'\nassert set(scoring['placement_points']) == {str(i) for i in range(1, 41)}\nprint('config ok')\nPY
```

Alustava pohja on:

- seitsemän osakilpailua;
- kaikkien Metrix-ID:t `null`;
- kaikkien tilojen `upcoming`;
- Oletuskilpailu `Q1`;
- D-pisteasteikon paikallinen mallin mukainen pistekonfiguraatio.

Kun Q1:n todellinen tunnus on vahvistettu, merkitään se vain
`config/competitions_2027.json`-tiedoston `Q1.metrix_id`-kenttään.
Samaa tunnusta ei lisätä muihin osakilpailuihin. Muut tunnukset lisätään
vain omien vahvistettujen Metrix-ID-tietojen perusteella.

Päivitä tunnukset ja tilat manuaalisesti JSON-tiedostoon. Muuta `upcoming`
vain todellisen kilpailutilan perusteella. Ei saa käyttää
kilpailun päättymispäivää tai vanhaa aineistoa automaattisen vahvistuksen
todisteena.

## 5. Q1-tunnuksen ja oletuskilpailun asetus

Kun `Q1.metrix_id` on asetettu ja JSON on validoitu, aseta se pysyväksi
oletuskilpailuksi joko päävalikosta:

```text
uv run metrix_fgsmh.py
1
<vahvistettu Q1 Metrix Competition ID>
```

Valikko 1 tallentaa tunnuksen; se ei muuta muiden kilpailujen tiloja.
Älä täytä tätä vaihetta, jos Q1-tunnusta ei ole vahvistettu.

Varmista asetuksen luettava tulos:

```bash
uv run python - <<'PY'\nimport metrix_fgsmh\n\nregistry = metrix_fgsmh.lue_kilpailurekisteri()\nevent_id, name, metrix_id = metrix_fgsmh.lue_aktiivinen_oletuskilpailu(registry)\nassert metrix_id is not None\nassert event_id in registry['competitions']\nassert registry['competitions'][event_id]['metrix_id'] == metrix_id\nprint(f'default ok: {event_id} (Metrix ID {metrix_id})')\nPY
```

## 6. Savutestaus

Tarkista ensin aloitusbanneri ja Pro Tourin vain-paikallinen raportti.
Savutestit eivät saa tehdä Metrix API -kutsua:

```bash
uv run metrix_fgsmh.py --protour-only
```

Tarkista:

- bannerissa lukee `v1.0.0`;
- bannerissa kuvataan vuoden 2027 1–100-sääntö ja D-pisteasteikko;
- tulosta ei väritetään, kun `NO_COLOR=1` asetetaan;
- puuttuva ja ristiriitainen aineisto näkyy selkeinä tekstimerkintöinä;
- `completed`-, `ongoing`-, `upcoming`- ja `cancelled`-tilat eroavat.

```bash
NO_COLOR=1 uv run metrix_fgsmh.py --protour-only
```

Testaa CLI ilman API-kutsua valitsemalla valikosta 4. Testaa valikko 5
vain väliaikaisessa testikoneessa tai varmistauduttuaan; se on
vahvistettu käyttötilanne ja aktiivisen aineiston nollaus.

Tarvittaessa käyttöliittymän yksittäinen API-savutesti tehdään valmiin
Metrix-tunnuksen kanssa:

```text
uv run metrix_fgsmh.py
2
<vahvistettu Metrix Competition ID>
```

Valinta 2 ei päivitä paikallista Pro Tour -aineistoa. Uusi on vaadittu vain
valinnalla 3. Savutestin jälkeen tarkista syntynyt Excel:

```text
excel-export/FGSMH_Sarjataulukko_<Metrix ID>.xlsx
```

Lopullinen automaattinen testaus:

```bash
uv run pytest -q
git --no-pager diff --check
```

## 7. Git-merge ja v1.0.0-tagitus

Seuraavat komennot tekee käyttäjä vasta erillisen hyväksynnän jälkeen.
Agentti ei suorita niitä.

```bash
git --no-pager status --short --branch
git switch main
git pull --ff-only origin main
git merge --no-ff feature/protour-2027
git --no-pager diff --check
uv run pytest -q
git tag -a v1.0.0 -m "FGSMH Metrix v1.0.0"
git push origin main
git push origin v1.0.0
```

Jos push tarkistaa Gitin suojattuina, suorita hyväksytty merge ja tagitus
Git-hostauksen pull requestin kautta. Älä tee forced-pushia.

## 8. Palautuminen

### Koodin ja tagin virhe

Jos v1.0.0 on jo siirretty:

```bash
git switch main
git revert -m 1 <merge-commit-sha>
git push origin main
git tag -d v1.0.0
git push origin :refs/tags/v1.0.0
```

Poista tag vain, jos tagi ei ole vielä tuotannossa hyväksytty. Jos tagi on
julkaistu ja on käytettävä pysyvää palautusta, tee uusi korjaustagi sen sijaan.

### Paikallisen konfiguraation virhe

Palauta aikaisemmin varmuuskopioitu `config/`-kansio. Älä käytä
`git checkout`-komentoa paikallisten asetusten palautukseen.
Piste- ja kilpailurekisterin muutokset tehdään manuaalisesti hyväksytyin
arvoin; historia ei johda Metrix-tunnuksia tiedostonimestä.

### Paikallisen tulosaineiston virhe

Pysäytä uusi haku ja palauta varmuuskopio `data/2027/`-kohteeseen.
Jos nollaus arkistoi aineiston, palauta arkistoidut tiedostot:

```bash
cp -a data/archives/2027/. data/2027/
```

Älä korvaa tällaista aineistoa uudella virheellisellä API-haulla.
Varmista, että kilpailurekisterin tila vastaa todellista aineistoa:
puuttuva tai ristiriitainen aineisto ei saa muuttua vahvistetuksi.

### Excel-raportin virhe

Poista tai nimeä uudelleen virheellinen tuotettu tiedosto ja luo se uudelleen
vahvistetulla valinnalla 2 tai 3. Älä muokkaa Exceliä laskentatodisteena.
