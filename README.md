# Pénzügyek – Home Assistant integráció

Háztartási pénzügyi nyilvántartás a Home Assistantban: több fiók, felosztható számlák,
megerősítéses ütemezés, kimutatások partner, költséghely és árucsoport szerint.

Verzió: 0.3.0 (kísérleti változat)

## Telepítés HACS-szel

1. HACS → jobb felső menü → **Egyéni tárolók** → add hozzá ezt a tárolót, típus: **Integráció**.
2. Keresd meg a **Pénzügyek** integrációt a HACS-ben, és telepítsd.
3. Indítsd újra a Home Assistantot.
4. Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → **Pénzügyek**.

## Kézi telepítés

1. Másold a `custom_components/hu_penzugyek` mappát a Home Assistant `config/custom_components/` mappájába.
2. Indítsd újra a Home Assistantot.
3. Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → **Pénzügyek**.
4. Az oldalsávban megjelenik a **Pénzügyek** menüpont.

## Első lépések

1. **Törzsadatok** fül: vedd fel a fiókokat (nyitó egyenleggel és pénznemmel), az árucsoportokat
   (főcsoport alá rendezhetők), a költséghelyeket és a helyeket – vagy importáld a Financistóból.
   A partnereket nem kell előre felvenni, számlarögzítéskor új név is beírható.
2. **+ Új számla**: add meg a fiókot, a partnert és a végösszeget, majd oszd fel tételekre.
   Minden tételnek saját árucsoportja és költséghelye lehet. Mentés csak akkor lehetséges,
   ha a tételek összege megegyezik a végösszeggel.
3. **Ütemezett** fül: az ismétlődő tételek itt élnek. Az ütemezett tétel **nem számít bele
   az egyenlegbe és a kimutatásokba**, amíg a „Kifizetve” gombbal meg nem erősíted.
   Megerősítéskor a nap, az összeg és a fiók módosítható.
4. **Kimutatások** fül: időszak, típus, csoportosítás (főcsoport, árucsoport, költséghely, partner,
   hely, fiók, hónap), második szintű bontás, fiókszűrő, pénznemválasztó,
   összehasonlítás az előző időszakkal, havi bontás táblázatban.

## Diagramok

- **Áttekintés**: az utolsó 12 hónap bevétele és kiadása havonta.
- **Kimutatások**, havi bontás: halmozott oszlopok a hét legnagyobb csoporttal, a többi „Egyéb”.
- **Kimutatások**, hónap szerinti csoportosítás: havi oszlopdiagram.

Az oszlopra koppintva a diagram alatt megjelenik a pontos érték.

## Több pénznem és árfolyamok

Minden fióknak saját pénzneme van. A **Törzsadatok** fül **Árfolyamok** kártyáján adható meg,
hogy 1 egység deviza hány egységet ér a fő pénznemben, és melyik naptól érvényes.
Ha minden használt devizához van árfolyam, a kimutatások és a diagramok alapból
a fő pénznemre váltva, összevonva készülnek (a tétel napján érvényes árfolyamon),
az áttekintés pedig mutatja az átszámított mindösszesent is.
Az árfolyamokat kézzel kell karbantartani, automatikus letöltés nincs.

## Importálás Financistóból

1. A Financistóban készíts biztonsági mentést (.backup fájl).
2. A panelen: **Törzsadatok** fül alja → **Importálás Financistóból** → válaszd ki a fájlt.
3. Az importálás minden meglévő adatot lecserél, ezért megerősítést kér, a végén összesítőt mutat.

Átkerül: fiókok (pénznemmel és nyitó egyenleggel), számlák a felosztásukkal, átvezetések,
partnerek, árucsoportok a teljes fával, projektek (költséghelyként), helyek, árfolyamok,
ütemezett tételek.
Az ütemezett tételek a következő, még le nem könyvelt esedékességgel jönnek át, és innentől
csak megerősítés után számítanak bele az egyenlegbe.
Nem kerül át: a Financisto sablonjai és költségkeretei.

## Szenzorok

- fiókonként egy egyenleg-szenzor
- Összes egyenleg (fő pénznem), Összes egyenleg átszámítva, Havi kiadás, Havi bevétel
- Esedékes tételek (darabszám, a tételek listája attribútumban)

## Beállítások

Az integráció „Beállítás” gombja alatt:

- **Értesítő szolgáltatás**: pl. `notify.mobile_app_telefonom`. Reggel 8-kor értesítést küld,
  ha van megerősítésre váró tétel. Enélkül csak a Home Assistant saját értesítése jelenik meg.
- **Nem adminisztrátor felhasználók is használhatják**: alapból csak adminisztrátor látja a panelt.

## Adatok és mentés

Minden adat a `config/hu_penzugyek.db` SQLite fájlban van, így a Home Assistant
mentéseibe is bekerül. A mentéseket ennek megfelelően kezeld.

## Ismert korlátok (0.3.0)

- Az árfolyamok kézi karbantartásúak.
- Nincs export, költségkeret és sablon.
- A rögzítéshez kapcsolat kell a Home Assistanttal (nincs offline mód).
