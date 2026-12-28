# Metrix API -kilpailujen perustaminen ja tulosten vahvistus

## 1. Kilpailun tunnistaminen

Vuoden 2027 kilpailut perustetaan paikalliseen kilpailurekisteriin
eksplisiittisesti. Rekisterissä määritellään:

- kilpailuvuosi
- kilpailutunniste
- Metrix Competition ID
- kilpailutyypi (`series` tai `single`)
- tila (`upcoming`, `ongoing`, `completed`, `cancelled`)
- mahdollinen erillinen lopputuloksen Metrix-tunnus

Metrix-tunnuksia ei johda tiedostonimen, tapahtuman järjestysnumeron
tai vuoden 2026 testiaineiston perusteella automaattisesti.

## 2. Sarjan osakilpailut

Sarjaan kuuluvat osakilpailut tunnistetaan kvartaalivastauksen
`Competition.Events[].ID`-kentästä. Haku tehdään vain:

- pelatuille tapahtumille
- ei-peruutetuille tapahtumille
- laskentaan kuuluville tapahtumille

Tulevia tapahtumia ei haeta. Vuoden 2027 Q2:ssa Vuosikokous
poissuljetaan rekisterissä määritellyn erilliskilpailun tunnuksella.

## 3. Henkilökohtainen tulosaineisto

Pelaajakohtainen tuloslähde haetaan osakilpailun omalla tunnuksella:

```text
api.php?content=result&id=<osakilpailun ID>
```

Ensisijainen tulosaineisto on `Competition.Results`.

Jos suora `Results`-aineisto puuttuu ja `SubCompetitions` sisältää
tulokset, kierrokset yhdistetään `UserID`-tunnisteella:

- Hyväksytyt kierrokset summataan.
- Puuttuva kierros tai tuntematon tila merkitään UNKNOWN.
- Osittaisia kierrostuloksia ei vahvisteta kokonaiseksi suoritukseksi.
- DNF/DNS/DSQ-säännöt sovelletaan kierros- ja suoritustasolla.

Jos suora `Results`-aineisto ja `SubCompetitions` puuttuvat, mutta
osakilpailun `TourResults` sisältää henkilökohtaisen loppusijoituksen,
lopputuloksen ja kierrostulokset, voidaan käytettävyys vahvistaa näistä
riveistä. Pelkkä sijoitus ei johda DNF/DNS/DSQ-koodiin; DNF-kentän
merkintä tarvitaan erilliseen tilatulkintaan.

Jos molemmat tuloslähteet puuttuvat, kilpailun suoritus ei ole
vahvistettu.

## 4. Kvartaalin täsmäytys

Kvartaalin `TourResults.EventResults` on täsmäytysaineisto.
Se ei ole henkilökohtaisen tilan ensisijainen lähde.

Yhdistäminen tapahtuu:

- tapahtumakohtaisella Metrix-tunnuksella
- viikkonumerolla
- `UserID`-tunnisteella

Älä yhdistä `Events`- ja `EventResults`-rivistöjä pelkän listan
indeksin perusteella.

Aggregaatti- ja yksittäistulosten erot erotellaan:

- Aggregaatti non-null, yksittäistulos puuttuu: aineistoristiriita.
- Molemmat non-null mutta arvot eroavat: raportoitu ristiriita.
- Aggregaatti null, yksittäistulos puuttuu: pelaaja ei osallistunut.
- Aggregaatti puuttuu, yksittäistulos löytyy: raportoitu
  aggregaatin puute, ei käytetä aggregaattia henkilökohtaisena korvikkeena.
- Yksittäistulos puuttuu tai kierrokset ovat osittaiset: UNKNOWN.

## 5. Suoritustilat

`DNF`-kentän tunnistettavat arvot ovat:

- `null`, `0`, `"0"`: FINISHED vain tarvittavan tuloksen ollessa olemassa
- `1`, `"1"`, `2`, `"2"`, `"DNF"`: DNF
- `"DNS"`: DNS
- `"DQ"`, `"DSQ"`: DSQ
- puuttuva tai tuntematon koodi: UNKNOWN

Tilakoodi ei johdu tulosarvosta. Nollaa tai puuttuvaa tulosta ei
käytetä yksin DNS-/DNF-/DSQ-päätelmään.

## 6. Aineiston vahvistus

Puutteellista tai ristiriitaista aineistoa ei vahvisteta.
Epäonnistunut API-haku erotetaan osallistumatta jättämisestä.
Aiempaa toimivaa tallennetta säilytetään, jos uusi aineisto puuttuu
tai vahvistus epäonnistuu.

Tälle dokumentille kuuluu samat rajat kuin [DESIGN.md](DESIGN.md)
ja [RULES.md](RULES.md)-tiedostoille; Metrix-tiedot eivät yksin
korvaa sääntöpäätöstä.
