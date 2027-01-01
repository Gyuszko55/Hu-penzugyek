# Fejlesztési ütemterv

A cél: a Financisto teljes értékű, továbbfejlesztett utódja egy háztartás pénzügyeihez, a Home
Assistantban futva. A meglévő adatbázisra és funkciókra építünk; semmit nem írunk újra egyszerre.

Alapelvek:

1. Egyetlen hiteles adatforrás (a `config/hu_penzugyek.db`).
2. A pénzügyi logika független a Home Assistanttól és a felülettől (Home Assistant nélkül tesztelhető).
3. Minden művelet visszakövethető; az adatok nem változhatnak észrevétlenül.
4. Frissítés nem veszélyeztethet meglévő adatot: sémaváltás előtt mentés készül.
5. Minden kiadás előtt: az előző verzió eredményeinek változatlanul kell kijönniük.

## Állapot

| Csomag | Tartalom | Állapot |
| --- | --- | --- |
| 0.16.0 | Pénzügyi alapmotor és adatbiztonság: `Decimal`-alapú pénzkezelés, Home Assistant-időzóna, mentés és visszaállítás, épségellenőrzés, tesztek a tárolóban | kész |
| 0.17.0 | Az adatréteg szétbontása területenkénti modulokra (`engine/`: számlák, bizonylatok, ütemezések, kimutatások, keretek, árfolyamok, importálás…) – változatlan működéssel | kész |
| 0.18.0 | Változásnapló (mikor, mit, honnan módosítottak vagy töröltek), törölt bizonylat visszahozása; Home Assistant-események bizonylatokról és keretátlépésről | kész |
| 0.19.0 | Költségvetés: áthozott maradvány, megtakarítási célok; cash-flow előrejelzés számlánként, hiányjelzéssel | kész |
| 0.20.0 | Banki CSV-importálás: formátumfelismerés, előnézet, duplikációszűrés, partnerfelismerés, visszavonás (külön szabályszerkesztő még nincs) | kész |
| 0.21.0 | Vagyon: eszközök, kötelezettségek, dátumozott értékelések, nettó vagyon havi alakulása, szenzor | kész |
| 0.22.0 | Dokumentumok (fénykép, PDF) csatolása bizonylathoz, tartalom szerinti típusellenőrzéssel | kész |
| 0.23.0 | Kiadásjelölt: feltöltési méretkorlát a Home Assistant üzenethatárához igazítva, rendszergazdai védelem a visszaállításra és az importálásra, az integráció saját kódjának tesztje helyettesítő Home Assistanttal, teljes körút-teszt, próbalista | kész |
| 0.23.1 | Külső átvilágítás nyomán: a változásnapló a művelet része (hiba esetén a művelet sem történik meg), a dokumentumfájlok az adatbázis-tranzakció sorsát követik, bővebb épségellenőrzés, becsült árfolyam jelzése, régi kiadások adatbázisainak frissítési tesztje | kész |
| 0.24.0 | Számlák fül alsó sávja (új számla, sorrend, keresés, összeg), képernyőképek | kész |
| 1.0.0 | Stabil, dokumentált kiadás. A kód azonos a 0.24.0-val; a valódi Home Assistantban végzendő ellenőrzés a [próbalistán](PROBA.md) van | kész |

## Tudatos döntések, eltérések az eredeti javaslattól

- **A forint is két tizedessel tárolódik.** A Financisto-adatokban van fillér (pl. 6 788,46 Ft), ezért
  minden pénznem századrészben tárolódik. Nulla tizedesű pénznemek (pl. JPY) külön kezelése nem készült el.
- **Nincs WAL mód.** A hagyományos naplózással az adatbázis egyetlen fájl, amit a Home Assistant saját
  mentése is következetesen visz el.
- **Kettős könyvelési tábla (`postings`) nincs.** Az egyenleg egyetlen forrásból, a bizonylatokból
  számolódik, és teszt ellenőrzi, hogy egyenleg = nyitó + mozgások. A vagyonmodul (0.21.0) sem igényelte:
  az eszközök és kötelezettségek értéke külön, dátumozott értékelésként tárolódik, mert az értékváltozás
  nem pénzmozgás. Második nyilvántartás csak eltérési kockázatot hozna.
- **Törlés helyett sztornó nem kötelező.** Személyes nyilvántartásban a hibás bizonylat javítása és
  törlése megmarad; a visszakövethetőséget a változásnapló adja. A naplóbejegyzés a művelettel egy
  tranzakcióban készül: ha a napló nem írható, a módosítás sem történik meg (0.23.1).
- **Az első árfolyamnál régebbi devizás tétel nem marad ki az összesítésből.** A legkorábbi ismert
  árfolyammal számol, és a kimutatás „Becslés"-ként jelzi. A kihagyás pontosabbnak látszana, de a
  költés eltűnne a kimutatásból – egy háztartási nyilvántartásban ez a nagyobb hiba.
- **A megjelenített összegek lebegőpontos számok** (a felület felé), de számolás és tárolás csak egész
  századrészekkel történik.
- **A tesztek a tároló gyökerében vannak** (`tests/`), nem az integráció mappájában, hogy a HACS ne
  telepítse őket. Kizárólag kitalált mintaadattal dolgoznak; személyes adat nem kerül a tárolóba.
