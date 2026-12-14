# Ruokapäiväkirja – projektin ohjeet

Henkilökohtainen ruokapäiväkirja-PWA (kcal, makrot, paino, kaaviot), suomenkielinen käyttöliittymä, käytössä iPhonessa Safarin "Lisää Koti-valikkoon" -asennuksena. Ei build-vaihetta, ei kehyksiä: yksi `index.html` (vanilla JS), jota GitHub Pages palvelee.

## Tärkeimmät säännöt
1. **Tämä repo on julkinen. Älä koskaan lisää tänne henkilökohtaista dataa** (ruokakirjauksia, painoja, avaimia, tokeneita, vientitiedostoja). Käyttäjän data on erillisessä yksityisessä reposssa `ruokadata`, johon vain äppi kirjoittaa GitHub-avaimella. Älä pyydä pääsyä siihen reppoon äläkä lisää sen tietoja tähän.
2. GitHub-avain tallennetaan vain laitteen localStorageen (`rpk_sync`), tekoälyavain avaimeen `rpk_ai`. Ne eivät saa päätyä vienteihin, tilannekuviin eikä lokeihin.
3. Käyttöliittymä ja viestit suomeksi. Käyttäjä on tavallinen käyttäjä, ei kehittäjä: selitä muutokset selkeästi.
4. Jokaisen julkaistavan muutoksen yhteydessä: nosta `APP_VERSION` (index.html), nosta välimuistin nimi `C` tiedostossa `sw.js` jos tiedostolista muuttuu, aja testit.
5. Älä poista tai nimeä uudelleen tallennettuja kenttiä (`rpk_state_v1`, `data/*.json` yksityisessä reposssa) ilman migraatiota: käyttäjän vanhat tiedot pitää säilyä päivityksissä.

## Tiedostot
- `index.html` – koko äppi (HTML, CSS, JS).
- `sw.js` – service worker, verkko ensin ja välimuisti varalla. Tiedostolista `A` sisältää myös `fineli.json`.
- `manifest.json`, `icon-*.png` – PWA-asennus.
- `zxing.min.js` – viivakoodin luku (@zxing/library 0.21.3).
- `fineli.json` – Fineli-hakuindeksi (THL, Release 20, CC BY 4.0, lähdemerkintä Asetukset > Tietoa). Luodaan komennolla `python3 tools/build_fineli.py <Fineli_Rel20-kansio>`. Kentät: `i` id, `n` nimi, `k` kcal, `p` proteiini, `f` rasva, `c` imeytyvä hiilihydraatti, `fi` kuitu (kaikki per 100 g), `t` 1 = valmis ruoka, `d` g/dl, `r` g/rkl, `a` annoskoko g, `u` kappalepaino g.
- `tests/` – Playwright-testit, `tools/` – apuskriptit.

## Arkkitehtuuri lyhyesti
- Tila `S` localStoragessa `rpk_state_v1`: `{foods, recipes, log, goals, weights, meals, meta}`. Päivittäiset tilannekuvat `rpk_snap_YYYY-MM-DD` (14 kpl). UI-asetukset `rpk_ui`.
- Ruoka-aine: `{id,n,kw,kcal,p,f,c,fi,src,u,d,pk,bc,fid,po,ut}`. Hiilihydraatti = imeytyvä hiilihydraatti (kuitu ei sisälly), joten se vastaa nettohiilihydraattia. `src` on `oma`, `off`, `arvio` (minun karkea arvioni) tai `fineli`.
- Fineli: `fiLoad()` lataa indeksin laiskasti, `fiSearch()` hakee, `fiFood()` muodostaa "virtuaalisen" ruoan (`vr:1`, id `fi<id>`), `adopt()` kopioi sen omiin ruokiin kun se tallennetaan. Jokaisessa tallennuskohdassa (lgSave, qlSave, edSave) pitää kutsua `adopt`.
- Pikakirjaus: `qlParse` pilkkoo tekstin, `restQty`/`compRows` tulkitsevat annosmitat (kauha, lautanen, kourallinen, annos, kulho) ja "jossa oli" -koosteet, `findFoods` yhdistää omat ruoat ja Finelin, `toGrams`/`portG` laskee grammat. Ruokien oletusvalinnat: `FI_ALIAS`. Arviorivit merkitään `est:1`.
- Ateriat (`MEALS`, `DEF_MEALS`, `autoMeal`): aikarajat muokattavissa Asetuksissa, loppuaika ei kuulu aterialle.
- Synkronointi: GitHub Contents API, yksityinen repo, tiedostot `data/foods.json`, `recipes.json`, `settings.json`, `weights.json`, `data/log/YYYY-MM-DD.json`. Yhdistäminen id:n ja aikaleiman `ut` mukaan, PUT-kutsujen väli ≥ 1,1 s ja uudelleenyritys 409/422/403/429-virheissä. Äppi kieltäytyy synkronoimasta julkiseen reppoon.
- Kaaviot ovat käsin tehtyä SVG:tä (värit validoitu), ei kirjastoja.
- Tekoälytulkki (valinnainen): suora kutsu Anthropic API:in selaimesta käyttäjän omalla avaimella (`anthropic-dangerous-direct-browser-access`), vain ruokakuvaus lähtee. Tämän osan testit käyttävät mockattua vastausta, oikeaa avainta ei ole testattu.

## Testaus
```
pip install playwright && playwright install chromium
bash tests/run_all.sh
```
Skripti käynnistää paikallisen palvelimen portissa 8765 ja ajaa kaikki `tests/test_*.py`. GitHub ja Open Food Facts mockataan, joten testit eivät tarvitse verkkoa tai avaimia. `test_meals.py` kiinnittää kellon sunnuntaihin 13.12.2026.

## Julkaisu
GitHub Pages palvelee `main`-haaran juurta. Kun muutos on yhdistetty `main`iin, uusi versio näkyy puhelimessa kun äppi avataan uudelleen (Asetukset > Tietoa näyttää version).

## Tunnettuja rajoja ja ideoita
- Ravintola-arvio on sääntöpohjainen arvaus (annosmitat ja oletuspainot on valittu käsin), ei tekoälyä. Fineli on keskiarvoruokia.
- Ei taustatoimintoja: iOS ei salli PWA:lle luotettavia muistutuksia.
- Lykätyt ideat: kopioi ateria/edellinen päivä, usein syödyt ruoat, oppiminen ravintola-arvion korjauksista, hiilihydraattibudjetti päivänäkymään, viikkokeskiarvot ja lisäkaaviot Seuranta-välilehdelle, GitHub-avaimen vanhenemisvaroitus, ruokakuvasta arvio tekoälyllä.
