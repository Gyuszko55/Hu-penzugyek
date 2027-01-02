# Változások

## 1.11.0

- **Bizonylatok szűrése:** a tölcsér gomb ablakot nyit, ahol időszakra, számlára, típusra (kiadás, bevétel, átvezetés),
  kategóriára (az alkategóriáival együtt), partnerre, költséghelyre, helyre, pénznemre, állapotra és felosztásra is
  szűrhetsz, egyszerre többre is. Kereshetők a „nincs megadva” tételek is, pl. a kategória nélküliek.
- A lista fölött látszik, mi van beállítva, és egy gombbal törölhető. Az exportálás is a szűrt listát menti.

## 1.10.1

- **Tömörebb bizonylatlista:** a tételek közti választóvonal előtt és után alig marad hely, így több fér a képernyőre.

## 1.10.0

- **Költséghely / projekt nyomtatása:** harmadik elrendezés a Nyomtatás ablakban. Egy költséghelyre vagy mindre készül,
  a választott időszakra: összesítve kategóriánként, vagy tételesen, költséghelyenként részösszeggel.

## 1.9.0

Kétirányú kapcsolat a Rezsikövetővel (**Rezsikövető 2.18.0 kell hozzá**; régebbivel az eddigiek működnek):

- **Mindegy, hol jelölöd a fizetést:** a másik program is megkapja, dátummal együtt. Később a dátum javítása is átmegy.
- **Törölt bizonylat:** a számla a Rezsikövetőben újra fizetendő lesz. Ha ott vonod vissza a fizetést, itt a program
  megkérdezi, törlöd-e a bizonylatot.
- **Magától elkészülő bizonylat:** ha egy fióknál már könyveltél, a Rezsikövetőben kifizetett következő számlájáról a
  bizonylat magától elkészül, ugyanarra a számlára és kategóriára. A Törzsadatok fülön kikapcsolható. Ami a frissítéskor
  már könyvelésre várt, az kézi marad.
- **Kifizettem:** a még meg nem érkezett, várható számla is kifizetettnek jelölhető. Amikor a számla megjön, a fizetés
  rákerül; ha más az összege, a program szól. A várható sor azt is mutatja, miből számolta a Rezsikövető.
- Ha a Rezsikövető épp nem érhető el, a program megjegyzi a változást, és később küldi el.
- A Rezsikövető változásai pár másodperc alatt megjelennek, nem óránként.

## 1.8.1

- **Ikon:** a programnak saját ikonja van a Home Assistantban és a HACS-ben.
- **Licenc:** mostantól GNU AGPL-3.0 (`LICENSE`), a korábbi CC BY-NC-SA 4.0 helyett. A program nem változott.

## 1.8.0

- **Gépelős listamezők:** a bizonylat, az ütemezés és a tételsor űrlapján a számla, a partner, a kategória, a hely és a
  költséghely sima beviteli mező. A második betűtől felajánlja a találatokat; az ékezet és a kis- és nagybetű nem számít.
  A mező végén a nyíl a teljes listát, a kategóriánál a kategóriafát nyitja.
- Ismeretlen nevet a program nem ment el csendben: a mező piros lesz, és szól. Új partner továbbra is szabadon beírható.

## 1.7.1

- **Egyszerűbb utalványos fizetés:** a pénztárnál levont utalványhoz (pl. palackvisszaváltás) elég a vásárlás összege és
  az utalvány összege. Külön bevételt nem kell rögzíteni, azt a program könyveli, a korábbi visszaváltások partnerével és
  kategóriájával. Az űrlap nagy számmal mutatja, mennyit kell még fizetni.
- A korábban számlára vett utalvány (pl. ajándékutalvány) továbbra is kiválasztható.

## 1.7.0

- **Ebből utalvánnyal:** a kiadás űrlapján megadható, mennyit fizettél utalvánnyal, és melyik számláról. A kiadás a teljes
  árral szerepel a kimutatásokban, a fizető számláról csak a különbözet megy le. Az ehhez szükséges átvezetést a program
  készíti el, és a vásárlással együtt módosítja, törli és hozza vissza.
- A banki kivonat importálása az ilyen vásárlást a ténylegesen levont különbözetről ismeri fel.
- **A nyomtatott fájl neve a fejléc szövege**, például „Pénztárkönyv – Folyószámla (HUF) – 2026. december.pdf”.
- Az adatbázis szerkezete bővült; a frissítés előtt automatikus mentés készül.

## 1.6.0

- **Nyomtatás kétféle elrendezésben**, a Bizonylatok, a Kimutatások és a megnyitott számla **Nyomtatás** gombjával:
  - **Pénztárkönyv:** egy számla bevételei és kiadásai időrendben, nyitó, futó és záró egyenleggel (álló A4).
  - **Naplófőkönyv:** minden bizonylat egy táblázatban, számlánként Tartozik és Követel oszloppal, a kiadás
    kategóriánként, egyeztető sorral (fekvő A4, a fő pénznemben).
- Számítógépen a nyomtatási ablak nyílik meg, telefonon és a Home Assistant alkalmazásban PDF-fájl készül.

## 1.5.0

- **Új időszakválasztó az alsó sáv helyén:** oldalra lapozható, három részből áll: gyors időszakok (7 nap, 30 nap, 12 hét,
  6 hónap, 1 év), nyilakkal léptethető nap, hét, hónap vagy év, és egyéni kezdő és záró nap. A Kimutatásokban, a számla
  grafikonjánál és a Bizonylatok szűrésében működik; a Havi körkép és a Költségvetés hónapját ugyanitt lehet léptetni.
- A számla grafikonja korábbi, lezárt időszakra is kérhető. Az 5 éves gyorsgomb megszűnt, helyette évek léptethetők.

## 1.4.0

- **Havi körkép:** a Kimutatások új, első nézete. Egy mondatban a hónap mérlege, hat hónap oszlopai, pénzfolyam-ábra a
  bevételektől a kategóriákig, és hogy mi tért el a szokásostól (a korábbi hónapok középső értékétől). Hónaponként
  lapozható; a kategóriára koppintva az alkategóriák, az összegre koppintva a bizonylatok látszanak.
- A hónap első tíz napjában az előző hónap nyílik meg. A korábbi nézetek a „Nézet” listából érhetők el.

## 1.3.2

- **Telefonon a panel az értesítési és a navigációs sáv között marad:** megszűnt a fejléc fölötti üres rész, és a
  felugró ablakok (pl. bizonylat) sem lógnak a sávok alá; ha nem férnek ki, a két sáv között görgethetők.

## 1.3.1

- **A Rezsikövető minden előre kiszámolt számlája megjelenik:** eddig csak a 30 napon belül fizetendők látszottak, a
  későbbiek a várható egyenlegekből is hiányoztak. Az ezen túliak külön, „Később várható” kártyára kerülnek, összeggel.
- A várható egyenlegek (cash-flow) ezekkel is számolnak; a hónapot továbbra is a fizetési határidő adja.

## 1.3.0

- **Importálás után is ugyanazok a szenzorok:** az azonos nevű és pénznemű számla megtartja az azonosítóját, a már nem
  létező számlák szenzorai maguktól törlődnek (korábban minden importálás után `_2`, `_3` végű szenzorok jöttek létre).
- **Láthatóság:** a `hu_penzugyek.add_transaction` szolgáltatást felhasználó csak akkor hívhatja, ha a panelt is
  használhatja (automatizmusból változatlan). A Home Assistantban megjelenő értesítés csak darabszámot ír, ha a panel
  csak rendszergazdáké; a telefonos értesítés részletes marad. Új beállítás: az egyenlegek és összegek szenzorai
  kikapcsolhatók. A szenzorok tételes listái nem kerülnek az előzmények közé.
- **Napi mentés és értesítés pótlása:** ha a Home Assistant 8:00-kor nem futott, a következő indulás után pótolja.
- **A csatolt dokumentumok is a mentés részei:** a `hu_penzugyek_backups/dokumentumok` mappába másolódnak,
  visszaállításkor a hiányzó fájlok onnan pótlódnak.

## 1.2.0

- **Kifizetett számla sem vész el:** amit a Rezsikövető magától kifizetettnek vesz (beszedés, bankkártya), vagy amit
  ott jelölsz fizetettnek, az itt „Kifizetve, könyvelésre vár” kártyán marad, amíg bizonylat nem készül róla. Ha
  hasonló bizonylat már van, összeköthető vele; ha nem kell ide, „Nem kell könyvelni”. Kezdőnapja a Törzsadatoknál
  állítható (alapból az első használat hónapjának eleje).
- **A Rezsikövető figyelése a háttérben fut** (induláskor, óránként, a napi értesítés előtt és a panel nyitásakor): az
  „Esedékes tételek” szenzor, az értesítés és a költségkeretek nyitott panel nélkül is tudnak a számláiról.
- **Pontosabb párosítás:** a fiók szolgáltatójának neve is azonosít; egy szolgáltató több díjánál a tétel neve, majd az
  összeg dönt. Az előfizetéses fiók gyűjtőneve már nem jelent egyezést.
- A könyvelés a párosított saját ütemezés számláját és kategóriáját ajánlja fel, amíg nincs megjegyzett besorolás.
- Költségkeret: a Rezsikövetőből könyvelt számla nem számít napi ütemű költésnek, ezért nem torzítja az előrejelzést.
- Adatbázisséma: 19; frissítés előtt mentés készül.

## 1.1.1

- Nyitóképernyő: új háttérkép (lebegő bankjegyek fényképszerű képe, `frontend/hatter.jpg`) a rajzolt
  bankjegyek helyett; a csempék 50%-ban áttetszők.

## 1.1.0

- **Nyitóképernyő:** a panel csempés kezdőlappal indul (Bizonylatok, Számlák, Kimutatások,
  Költségvetés, Ütemezések, Vagyon, Törzsadatok), meleg sárgás-barnás színátmenettel, borostyán
  kerettel, a háttérben lebegő bankjegyekkel; a csempék 70%-ban fedők. Fent a rendelkezésre álló
  pénz, az Ütemezések csempén az esedékes tételek száma.
- A felső fülsor megszűnt: a területek a nyitóképernyőről nyílnak, a fejléc ház ikonja visz vissza.

## 1.0.0

- Az első stabilnak jelölt kiadás. A működés azonos a 0.24.0-val; csak a verziószám és a
  dokumentáció változott.
- Frissítés után érdemes végigmenni a `docs/PROBA.md` próbalistán (valódi Home Assistantban).

## 0.24.0

- **Számlák fül – alsó eszközsor** (mint a Bizonylatok fülön): új számla (plusz), a számlák
  sorrendje (nyilakkal állítható, „Névsor" gombbal visszaállítható), keresés a számlák között,
  jobbra a rendelkezésre álló pénz összesen – rákoppintva pénznemenkénti bontás az árfolyamokkal.
- A beállított sorrend minden számlaválasztó listában érvényes; új számla a sor végére kerül.
- Képernyőképek a README-ben (kitalált mintaadatokkal).
- Adatbázisséma: 18 (a számlák sorrendje); frissítés előtt mentés készül.

## 0.23.1 – külső átvilágítás javításai

- **Változásnapló:** a naplóbejegyzés a művelettel egy tranzakcióban készül. Eddig naplózási hiba
  esetén a módosítás napló nélkül is megtörtént; most ilyenkor a módosítás sem történik meg.
- **Dokumentumok:** megszakadt feltöltés után nem marad fájl bejegyzés nélkül, sikertelen törlés
  után nem marad bejegyzés fájl nélkül. A tárolóban maradt, bejegyzés nélküli fájlokat (pl. régebbi
  mentés visszaállítása után) az Adatbiztonság kártya jelzi, és törölhetők.
- **Épségellenőrzés:** megváltozott méretű vagy (a kártyán kért ellenőrzésnél) tartalmú dokumentum,
  összetartozás nélküli devizás összeg, nem pozitív árfolyam.
- **Árfolyam:** ha egy devizás bizonylat régebbi a legelső ismert árfolyamnál, a kimutatás
  „Becslés"-ként jelzi (a számolás nem változott).
- **Javítás:** képtelenül nagy összeg (pl. `1e400`) belső hiba helyett érthető hibaüzenetet ad.
- **Szolgáltatás:** az `add_transaction` összege szövegként is megadható; nincs előzetes
  lebegőpontos átalakítás.
- **Tesztek:** a 0.3.0, 0.5.0, 0.6.0 és 0.8.0 kiadás kódjával írt adatbázisok frissítése; hónapvégi
  és szökőévi ismétlődés; megosztott devizás bizonylat kerekítése.
- **Licenc:** CC BY-NC-SA 4.0 (`LICENSE`).

## 0.23.0 – kiadásjelölt

- Javítás: a feltölthető fájlok felső határa 3 MB-ról 2,5 MB-ra csökkent. A Home Assistant 4 MiB-nál
  nagyobb üzenetet nem fogad, a 2,5 és 3 MB közötti fájl feltöltése ezért megszakadt volna. A banki
  kivonat és a Financisto-mentés mérete is ellenőrzött, érthető hibaüzenettel.
- Biztonság: a visszaállítás, a mentés letöltése és törlése, a Financisto-importálás és az árva
  dokumentumok végleges törlése akkor is rendszergazdai jogot kér, ha a panel mindenkinek engedélyezett.
- Tesztek: az integráció indulása, a websocket-parancs, a szolgáltatás, a napi feladat és a leállítás
  helyettesítő Home Assistanttal fut; teljes körút-teszt mentéssel és visszaállítással.
- Dokumentáció: próbalista az 1.0.0 előtt (`docs/PROBA.md`), frissített „Ismert korlátok".

## 0.22.x

- Dokumentumok csatolása bizonylathoz; lenyíló törzsadat-listák; a Rezsikövető által kezelt
  ütemezések nem jelennek meg az Ütemezések fülön.

## 0.16.0 – 0.21.0

- 0.21.0 vagyon és nettó vagyon · 0.20.0 banki CSV-importálás · 0.19.0 áthozott keret, megtakarítási
  célok, cash-flow · 0.18.0 változásnapló, események · 0.17.0 modulokra bontott adatréteg ·
  0.16.0 pontos pénzkezelés, mentés, visszaállítás, épségellenőrzés.
