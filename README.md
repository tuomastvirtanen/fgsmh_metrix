# FGSMH Metrix-Laskuri 🏆

Automaattinen pistelaskuri **Frisbeegolfseura Mulligan Hooligans ry**:n viikkokisoihin. Ohjelma hakee tiedot suoraan Discgolf Metrixin rajapinnasta ja laskee sarjapisteet seuran sääntöjen mukaan.

Tuomas Virtanen 2026-03-27

## Pistelaskusäännöt

Ohjelma tukee kahta rinnakkaista pistelaskujärjestelmää. Lopullisissa tulostaulukoissa huomioidaan molemmat mallit omilla sarakkeillaan.

### Uusi pistelaskumalli (101-1)
* **Sijoituspisteet:** Lasketaan jokaisessa osakilpailussa sijoituksen (**S**) ja osallistujamäärän (**N**) perusteella:

  \(ROUND\left(\frac{100 \times (N - S + 1)}{N} + 1\right)\)

  Esimerkiksi 20 pelaajan kilpailussa 3. sija tuottaa 91 pistettä. Voittaja saa aina 101 pistettä.

* **Tasatulokset:** Jaetut sijat saavat parhaan sijoituksen mukaiset pisteet.

* **8 parasta:** Loppupisteisiin lasketaan pelaajan 8 parasta osakilpailua.

* **Osallistumisbonus:** Jokaisesta pelatusta osakilpailusta saa lisäksi +1 pisteen loppusummaan.

### Vanha pistelaskumalli (vain Google Sheets, ei ole käytössä CLI-versiossa)
* **Sijoituspisteet:** Laskettu kaavalla `Osallistujat - Sija`.
* **Tasatulokset:** Jaetut sijat saavat molemmat parhaan sijoituksen mukaiset pisteet (esim. jaetulla 2. sijalla molemmat saavat 2. sijan pisteet).
* **8 Parasta:** Lopulliseen pistepottiin huomioidaan vain pelaajan 8 parasta sijoituspistesuoritusta kauden ajalta.
* **Osallistumisbonus:** Jokaisesta pelatusta kierroksesta saa +1 pisteen, joka lisätään suoraan loppusummaan.

## Käyttöönotto
Varmista, että koneellasi on [uv](https://docs.astral.sh/uv/) asennettuna.

```bash
# Kloonaa repo
git clone git@github.com:tuomastvirtanen/fgsmh_metrix.git
cd fgsmh_metrix

# Aja ohjelma (uv asentaa riippuvuudet automaattisesti)
uv run metrix_laskuri.py

# Onnistuu myös pythonin venv:llä lisäämällä pandas ja openpyxl modulet (esim. pip:lla)
```
