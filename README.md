# Pénzügyek – Home Assistant integráció

Háztartási pénzügyi nyilvántartás a Home Assistantban: több számla, felosztható bizonylatok,
megerősítéses ütemezés, kimutatások partner, költséghely és kategória szerint.

Verzió: 1.11.0

## Képernyőképek

A képek kitalált mintaadatokkal készültek.

<img src="docs/img/nyito.jpg" width="250" alt="Nyitóképernyő: a területek csempéi a bankjegyes háttérkép előtt">

A panel a nyitóképernyővel indul: innen egy koppintással nyílik bármelyik terület, a fejléc jobb
szélén lévő ház ikon pedig visszahoz ide. Az Ütemezések csempén piros szám jelzi az esedékes tételeket.

| Számlák | Bizonylatok | Bizonylat több tételsorral |
| --- | --- | --- |
| <img src="docs/img/szamlak.png" width="250" alt="Számlák fül: egyenlegek, hitelkeret, alsó eszközsor"> | <img src="docs/img/bizonylatok.png" width="250" alt="Bizonylatlista futó egyenleggel"> | <img src="docs/img/bizonylat.png" width="250" alt="Megosztott bizonylat három tételsorral"> |

| Kimutatás | Költségvetés és célok | Számla egyenleggrafikonja |
| --- | --- | --- |
| <img src="docs/img/kimutatas.png" width="250" alt="Cash flow és kategóriánkénti bontás"> | <img src="docs/img/koltsegvetes.png" width="250" alt="Havi keretek és megtakarítási célok"> | <img src="docs/img/grafikon.png" width="250" alt="Egy számla egyenlegének alakulása"> |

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

1. **Törzsadatok** fül: vedd fel a számlákat (nyitó egyenleggel és pénznemmel), a kategóriákat
   (főkategória alá rendezhetők), a költséghelyeket és a helyeket – vagy importáld a Financistóból.
   A partnereket nem kell előre felvenni, bizonylat rögzítésekor új név is beírható.
2. **+ Új bizonylat**: add meg a számlát, a partnert és a végösszeget, majd oszd fel tételekre.
   Minden tételnek saját kategóriája és költséghelye lehet. Mentés csak akkor lehetséges,
   ha a tételek összege megegyezik a végösszeggel.
3. **Ütemezett** fül: az ismétlődő tételek itt élnek. Az ütemezett tétel **nem számít bele
   az egyenlegbe és a kimutatásokba**, amíg meg nem erősíted. A tételre koppintva megnyílik a
   **fizetési áttekintés**: minden lejárt alkalom külön sorban látszik (hány napja késik), és
   mellette a következő esedékes. Alkalmanként választható:
   - **Megerősítés**: bizonylat készül belőle; a nap, az összeg és a számla módosítható.
     Az alkalmak tetszőleges sorrendben megerősíthetők.
   - **Halasztás**: csak ez az alkalom új napot kap, a sorozat többi része változatlan.
   - **Kihagyás**: nem készül bizonylat.

   A **Lezárás** az egész ütemezést zárja le: nincs több fizetés, a tétel lezártként megmarad.
4. **Kimutatások** fül, **Havi körkép** nézet (ez nyílik meg): a hónap mérlege egy mondatban, pénzfolyam-ábra a
   bevételektől a kategóriákig, és a szokásostól való eltérések. A „szokásos” a legfeljebb 12 korábbi hónap középső
   értéke, legalább két korábbi hónap kell hozzá. A többi nézet a „Nézet” listából választható.
5. **Kimutatások** fül, **Jelentés** nézet: cash flow tábla (darabszám, napi és bizonylatonkénti
   átlag, összesen, pénzforgalom), alatta a bevételek és kiadások lenyitható kategóriafán, az előző
   időszakhoz mért változással. Az összegre koppintva megjelennek a mögötte lévő bizonylatok.
6. **Kimutatások** fül, **Csoportosítás** nézet: időszak, típus, csoportosítás (főkategória, kategória, költséghely, partner,
   hely, számla, hónap), második szintű bontás, számlaszűrő, pénznemválasztó,
   összehasonlítás az előző időszakkal, havi bontás táblázatban.
7. **Nyomtatás** gomb (Bizonylatok, Kimutatások, megnyitott számla): **pénztárkönyv** egy számláról, **naplófőkönyv**
   minden számláról vagy **költséghely-kimutatás** (egy projekt vagy mind; összesítve vagy tételesen), a választott
   időszakra. Számítógépen nyomtatási ablak, telefonon PDF-fájl.

## Együttműködés a Rezsikövetővel

Ha a [Rezsikövető](https://github.com/Gyuszko55/rezsikoveto) (`hu_rezsi`) integráció is fut, a fizetendő
számlák onnan jönnek: azok az adatok az elsődlegesek, és amit a Rezsikövető ismer, ahhoz itt nem kell
saját ütemezés. Rezsikövető nélkül ezeket ütemezett tételként kell felvenni.

Az **Ütemezett** fül tetején a „Rezsikövető – fizetendők” kártya három csoportban mutatja őket:
**Rezsi**, **Előfizetések** és **Egyéb** (hitel, üzemanyag). Csak a ki nem fizetett tételek látszanak:
a lejártak mind, a többi a következő 30 napból. Az ennél később fizetendők (a Rezsikövető a várható számlákat
nagyjából két hónapra előre kiszámolja) alatta, a **Később várható** kártyán állnak; a várható egyenlegekben ezek is
benne vannak. Egy sor lehet:

- **fizetendő számla**: megérkezett, még nincs kifizetve; a **Megerősítés** előre kitöltött bizonylatot nyit
  (partner, összeg), és kérésre a Rezsikövetőben is fizetettnek jelöli a számlát;
- **várható**: a számla még nem érkezett meg; zárójelben áll, miből számolta a Rezsikövető (mérés, átalány, ütemezés).
  Ha előre kifizetted, a **Kifizettem** gombbal könyvelheted (Rezsikövető 2.18.0-tól).

A **Kifizetve, könyvelésre vár** kártyán azok a számlák állnak, amelyeket a Rezsikövető már kifizetettnek tud (beszedés,
bankkártya vagy ottani jelölés), de itt még nincs bizonylatuk. A **Könyvelés** kitöltött bizonylatot nyit; ha
valószínűleg már rögzítetted, az „Ez az, összekötöm” a meglévőhöz köti; a „Nem kell könyvelni” leveszi a listáról
(a Törzsadatok fülön visszaállítható). Hogy melyik naptól kifizetett számlák jelenjenek meg, ugyanott állítható.

A saját ütemezések listája ugyanígy alapból a lejárt és a következő 30 napban esedékes tételeket mutatja;
a teljes lista (a lezártakkal) a lista alján kérhető.

Több háztartásnál a **Törzsadatok** fül „Rezsikövető” kártyáján választható ki, melyik háztartás számít;
„Mind” esetén az összes.

A mentett bizonylat számlája, kategóriája és költséghelye megjegyződik az adott fiókhoz (előfizetésnél a
tételhez), így legközelebb már ki van töltve. A lekönyvelt számla eltűnik a listából; ha a bizonylatot
törlöd, újra megjelenik.

### A fizetés mindkét programban ugyanaz

Rezsikövető 2.18.0-tól a fizetés ténye és napja oda-vissza átmegy, pár másodpercen belül:

| Mi történik | Mi lesz a másik programban |
|---|---|
| Itt könyveled a számlát (vagy meglévő bizonylathoz kötöd) | a Rezsikövetőben kifizetett, a bizonylat napjával |
| Itt átírod a bizonylat dátumát | ott is az új nap áll |
| Itt törlöd a bizonylatot | ott újra fizetendő (a beszedéssel fizetett számla kifizetett marad) |
| Ott jelölöd kifizetettnek | ha a fióknál már könyveltél, a bizonylat magától elkészül; az első alkalommal könyvelésre vár |
| Ott átírod a fizetés napját | a bizonylat dátuma követi |
| Ott visszavonod a fizetést | a **Döntésre vár** kártya megkérdezi, törlöd-e a bizonylatot |

- Az összeg és a határidő mindig a Rezsikövetőé. Ha a dátumot mindkét helyen átírták, a bizonylaté számít.
- Ha a könyveléskor kiveszed a „Jelölje fizetettnek a Rezsikövetőben is” pipát, a Rezsikövető nem kap jelzést.
- Ha már van hasonló bizonylatod, a program nem készít másodikat, hanem megkérdezi, az-e.
- Az előre kifizetett számla megérkezésekor a fizetés átkerül rá. Ha más az összege, a **Döntésre vár** kártya szól.
- A magától készülő bizonylat a **Törzsadatok** fül „Rezsikövető” kártyáján kikapcsolható. A naplóban ezek forrása
  „Rezsikövető”.
- A kapcsolat bevezetése előtt könyvelt tételek dátumát a program nem írja át, és az addig kifizetett számlákról nem
  készít magától bizonylatot.

## Számlák és bizonylatlista

- **Hitelkeret**: a számlánál megadható hitelkeret; az Áttekintésben sáv mutatja, mennyi fogyott
  el belőle és mennyi a szabad keret.
- A számla sorára koppintva megnyílnak a számla bizonylatai.
- A **bizonylatlista** soraiban felül a számla és a költséghely, középen a kategória, a partner,
  a hely és a megjegyzés, jobbra az összeg és alatta a számla egyenlege a bizonylat után.
- A bizonylat **fejlécében** a Financisto mintájára egy sorban három gomb áll: a fizetési állapot ikonja, a
  dátum és az időpont; bármelyikre koppintva szerkeszthető. Állapotok: nem egyeztetett, függőben, elszámolva, egyeztetve; a listában a sor bal szélén
  színes sáv jelzi. Az állapot tájékoztató jellegű, az egyenleget nem befolyásolja.
- A napon belüli sorrend és az egyenleg az időponthoz igazodik.
- Az **űrlap törzse** is a Financisto szerint épül fel: soronként felirat, alatta az érték, jobbra ikonok.
  A piros mínusz törli a mező értékét, a zöld plusz új partnert, kategóriát, helyet vagy költséghelyet vesz
  fel, a kék megosztás ikon több tételsorra bontja a bizonylatot (a kategória helyén ekkor „[Megosztás…]”
  áll, alatta a megosztatlan összeg és a tételsorok). Az összeg előtti gomb a kiadás és a bevétel között
  vált, az összeg utáni számológép ikon mini számológépet nyit – a tételsoroknál is.
- **Ebből utalvánnyal:** ha a vásárlás egy részét utalvánnyal fizeted, a kiadás összege a teljes ár, alatta pedig
  megadható az utalványos rész. Az éppen kapott utalványt (pl. palackvisszaváltás) a program bevételként könyveli. A
  korábban számlára vett utalványnál a számla választható ki (azonos pénznemű legyen), ekkor átvezetés készül. Ha az utalvány mindent fedez, elég az utalványszámláról rögzített kiadás.
- **Gépelős listamezők:** a számla, a partner, a kategória, a hely és a költséghely mezőjébe a név elejét kell beírni;
  a második betűtől megjelennek a találatok, koppintással választható ki. A mező végén a nyíl a teljes listát nyitja.
- **Kategória kiválasztása fából:** a mezőben csak a kiválasztott szint neve áll (pl. „Áram (villany)”).
  A mező végén lévő nyílra a kategóriafa nyílik: a nyíl kibontja az alkategóriákat (Lakás → Rezsi → Áram), a névre
  koppintva az a szint lesz kiválasztva – főkategória is választható, és később tovább bontható.
- **A Számlák fül alsó sávja:** plusz – új számla; nyilak – a számlák sorrendje (a beállított sorrend
  minden számlaválasztó listában érvényes, a „Névsor" gomb visszaállítja az ábécérendet); nagyító –
  keresés a számlák között; jobbra a rendelkezésre álló pénz összesen, rákoppintva pénznemenkénti
  bontás az árfolyamokkal.
- **Számla megnyitása – lista vagy grafikon:** a Számlák fülön egy számlára koppintva a számla ugyanott
  nyílik meg: felül az egyenlege, mellette két kerek gomb – bizonylatlista vagy egyenleggrafikon. A grafikon
  az időszak az alsó sávon választható (gyors gombok, léptethető nap–hét–hónap–év, vagy egyéni napok); a fejléc az időszak változását mutatja
  összegben és százalékban. A görbén ujjal vagy egérrel végighaladva az adott nap egyenlege látszik.
- **Bizonylatok fül:** alapból minden bizonylatot mutat (300-asával tölti be). A fejléc, a fülek és az
  alsó sáv rögzített, csak a lista gördül. Az alsó sáv:
  nagy plusz (új bizonylat), oda-vissza nyíl (átvezetés), nagyító (keresés), tölcsér (szűrés időszakra,
  számlára, típusra, kategóriára, partnerre, költséghelyre, helyre, pénznemre, állapotra, felosztásra; egyszerre többre
  is – ha van beállított szűrő, a gomb színes, különben szürke). A sáv jobb szélén a rendelkezésre
  álló pénz összesen; rákoppintva pénznemenkénti bontás nyílik az árfolyamokkal.
  Ha a telefon navigációs sávja eltakarná a gombsort, a Törzsadatok fül alján a „Megjelenítés” kártyán
  megemelhető (képpontban).
- **Gyors rögzítés:** új bizonylatnál az utoljára használt számla az alapérték. A „Mentés és új” gomb
  mentés után rögtön új bizonylatot nyit ugyanazzal a számlával, dátummal és időponttal. Ismert partner
  kiválasztásakor az üres kategória, költséghely és hely a partner legutóbbi bizonylata alapján töltődik ki.
  Az űrlap alján a törlés kuka, a másolat dupla lap ikon.
- **Exportálás:** a Bizonylatok fülön az „Exportálás” gomb a szűrt bizonylatokat CSV-fájlba menti,
  tételsoronként (pontosvesszővel tagolva, tizedesvesszővel – az Excel közvetlenül megnyitja).
- **Devizában fizetett tétel:** a „Pénznem” sor alapértéke „A számláéval megegyező”; a listából megadható, miben fizettél, ha az eltér a számla
  pénznemétől (pl. EUR számláról forintban). Ilyenkor két összeg és az átváltási árfolyam látszik; bármelyik
  kettőből kiszámolja a harmadikat. Mentéskor az árfolyam a nap árfolyamaként is rögzül, ha a két pénznem
  egyike a fő pénznem. A listában az eredeti összeg áll, zárójelben a számláról levont összeg:
  `−11 400 Ft (−31,45 €)`. A Financisto-importálás az ilyen tételek eredeti összegét is átveszi.
- Meglévő bizonylatból a **Másolat** gombbal új készíthető.

## Kategóriák lefúrása

A **Kimutatások** fül „Kategóriák lefúrása” nézete: szintenként sávok mutatják a bevételt és a kiadást,
a névre koppintva egy szinttel lejjebb lépsz, a legalsó szinten a bizonylatok jelennek meg.

## Költségvetés

Az **Áttekintés** fülön kategóriánként (több kategóriára is) adható meg havi keret; az alkategóriák
beleszámítanak. A sáv az eddigi költést mutatja, alatta az állapot:

- **A tervezett szerint**: a hó végére várható költés belefér a keretbe.
- **Túlköltés várható**: a várható költés meghaladja a keretet.
- **Túllépve**: már most több a költés, mint a keret.

A keret költséghelyekre is szűkíthető: ilyenkor csak a kiválasztott költséghelyekre könyvelt
tételek számítanak bele. Soronként látszik az elköltött összeg és a maradék, alul a keretek
összesítése. A nyilakkal a korábbi hónapok is visszanézhetők.

A várható költés = eddigi költés + a hónapban még esedékes ütemezett tételek + az eseti
(nem ütemezésből származó) költés napi üteme a hátralévő napokra.

## Diagramok

- **Áttekintés**: az utolsó 12 hónap bevétele és kiadása havonta.
- **Kimutatások**, havi bontás: halmozott oszlopok a hét legnagyobb csoporttal, a többi „Egyéb”.
- **Kimutatások**, hónap szerinti csoportosítás: havi oszlopdiagram.

Az oszlopra koppintva a diagram alatt megjelenik a pontos érték.

## Több pénznem és árfolyamok

Minden számlának saját pénzneme van. A **Törzsadatok** fül **Árfolyamok** kártyáján adható meg,
hogy 1 egység deviza hány egységet ér a fő pénznemben, és melyik naptól érvényes.
Ha minden használt devizához van árfolyam, a kimutatások és a diagramok alapból
a fő pénznemre váltva, összevonva készülnek (a tétel napján érvényes árfolyamon),
az áttekintés pedig mutatja az átszámított mindösszesent is.
Az árfolyamokat kézzel kell karbantartani, automatikus letöltés nincs.

Ha egy devizás bizonylat régebbi, mint a pénznem legelső rögzített árfolyama, az átváltott
kimutatás a legkorábbi ismert árfolyammal számolja, és ezt „Becslés" megjegyzéssel jelzi
(hány bizonylat, melyik pénznem). Kihagyni nem hagyja ki, mert akkor a költés eltűnne az
összesítésből; pontosítani egy korábbi árfolyam felvételével lehet.

## Importálás Financistóból

1. A Financistóban készíts biztonsági mentést (.backup fájl).
2. A panelen: **Törzsadatok** fül alja → **Importálás Financistóból** → válaszd ki a fájlt.
3. Az importálás minden meglévő adatot lecserél, ezért megerősítést kér, a végén összesítőt mutat.
   Bármikor megismételhető: ha a Financistóban javítasz valamit, készíts új mentést és töltsd be újra.
   Ha nem sikerül, a hiba oka ablakban jelenik meg, és a meglévő adatok változatlanok maradnak.

Átkerül: számlák (pénznemmel és nyitó egyenleggel), bizonylatok a felosztásukkal, átvezetések,
partnerek, kategóriák a teljes fával, projektek (költséghelyként), helyek, árfolyamok,
költségkeretek, ütemezett tételek.
Az ütemezett tételek a következő, még le nem könyvelt esedékességgel jönnek át, és innentől
csak megerősítés után számítanak bele az egyenlegbe.
Nem kerül át: a Financisto sablonjai.

## Szenzorok

- számlánként egy egyenleg-szenzor
- Összes egyenleg (fő pénznem), Összes egyenleg átszámítva, Havi kiadás, Havi bevétel
- Esedékes tételek (darabszám, a tételek listája attribútumban)
- Túllépett keretek (darabszám, a keretek állapota attribútumban)

## Beállítások

Az integráció „Beállítás” gombja alatt:

- **Értesítő szolgáltatás**: pl. `notify.mobile_app_telefonom`. Reggel 8-kor értesítést küld,
  ha van megerősítésre váró tétel. Enélkül csak a Home Assistant saját értesítése jelenik meg.
- **Nem adminisztrátor felhasználók is használhatják**: alapból csak adminisztrátor látja a panelt.

## Adatok és mentés

Minden adat a `config/hu_penzugyek.db` SQLite fájlban van, így a Home Assistant
mentéseibe is bekerül. A mentéseket ennek megfelelően kezeld.

## Adatbiztonság

- **Mentés magától készül:** naponta egyszer (08:00-kor), minden sémát érintő verziófrissítés előtt,
  Financisto-importálás előtt és visszaállítás előtt. A fájlok a `config/hu_penzugyek_backups` mappában
  vannak, önálló SQLite-adatbázisként; fajtánként csak a legújabbak maradnak meg (napi: 14, kézi: 30).
- **Dokumentumok:** a csatolmányok (`config/hu_penzugyek_docs`) minden mentéskor átmásolódnak a
  `hu_penzugyek_backups/dokumentumok` mappába, visszaállításkor a hiányzó fájlok onnan pótlódnak. A véglegesen törölt
  dokumentum másolata addig marad meg, amíg van rá hivatkozó mentés.
- **Kimaradt nap:** ha a Home Assistant 8:00-kor nem futott, a napi mentés és értesítés a következő indulás után pótlódik.
- **Ki mit lát:** a szenzorokat és a Home Assistant értesítéseit minden felhasználó látja. Az összegek szenzorai az
  integráció beállításaiban kikapcsolhatók; az értesítés csak darabszámot ír, ha a panel csak rendszergazdáké.
- **Kézi mentés, letöltés, visszaállítás:** a Törzsadatok fül „Adatbiztonság” kártyáján. A visszaállítás
  megerősítést kér, és előtte a pillanatnyi állapotról is mentést készít, tehát visszacsinálható.
- **Épségellenőrzés:** induláskor és a kártya megnyitásakor fut. Jelzi, ha az adatbázisfájl sérült, ha
  egy bizonylat tételsorainak összege eltér a végösszegtől, vagy ha egy átvezetés hiányos.
- **Pontos számolás:** a bevitt összegből `Decimal` számítással lesz tárolt egész szám (fillér, cent),
  félnél felfelé kerekítve; lebegőpontos kerekítési hiba nem keletkezhet.
- **Időzóna:** a „ma” a Home Assistant időzónája szerint értendő, nem a rendszeróra szerint.
- **Újabb adatbázis:** ha az adatbázist újabb verzió készítette, mint a telepített integráció, az
  integráció nem nyitja meg (és nem módosítja), hanem frissítést kér.

## Tervezés

- **Áthozott keretmaradvány:** egy költségkeretnél bekapcsolható, hogy a hó végi maradék – vagy a
  túlköltés – átmenjen a következő hónapra. A bekapcsolás hónapjától számít; a kártyán a havi keret és az
  áthozott összeg külön látszik, a sáv és az állapot a kettő összegéhez mér.
- **Megtakarítási célok** (Költségvetés fül): célösszeg és nem kötelező határidő. A cél köthető egy
  számlához (ekkor a számla egyenlege a megtakarítás), vagy kézzel vezethető. Határidővel megmutatja,
  havonta mennyit kell félretenni.
- **Várható egyenlegek** (Ütemezett fül): számlánként a mai egyenlegből és a még ki nem fizetett
  ütemezett tételekből számolt egyenleg 30, 90 vagy 180 napra, a legalacsonyabb ponttal és annak okával.
  Figyelmeztet, ha egy számlán nem lesz fedezet (hitelkártyánál a hitelkeretig). A lejárt tételek a mai
  napra számítanak. A Rezsikövető ki nem fizetett számlái is beleszámítanak, ha már ismert, melyik
  számláról szoktad fizetni őket (a párosított ütemezésből vagy az első könyvelésükből).

## Csatolmányok

A bizonylat űrlapjának alján fénykép (a telefon kamerájával) vagy fájl csatolható: blokk, számla, garancia.

- **Típusok:** kép (JPEG, PNG, GIF, WebP, HEIC) és PDF, fájlonként legfeljebb 2,5 MB, bizonylatonként 10 darab.
  A típust a fájl tartalma dönti el, nem a neve. A fényképet a panel feltöltés előtt lekicsinyíti.
- **Hol vannak:** a `config/hu_penzugyek_docs` mappában; az adatbázis a nevüket, méretüket és
  ujjlenyomatukat őrzi, megnyitáskor ellenőrzi, hogy a fájl nem változott-e. A Pénzügyek saját mentései
  ezeket a fájlokat **nem** tartalmazzák – a Home Assistant teljes mentése igen.
- **A listában** gemkapocs jelzi, ha egy bizonylatnak van csatolmánya.
- **Törölt bizonylat:** a csatolmányai megmaradnak, és a bizonylat visszahozásakor (Változásnapló) újra
  hozzá kerülnek. Ha már nem kellenek, a Törzsadatok fül Adatbiztonság kártyáján véglegesen törölhetők.

## Vagyon

A Vagyon fülön a **nettó vagyon** látszik: a számlák egyenlege + az eszközök értéke − a kötelezettségek,
a fő pénznemben, havi bontású grafikonnal (6 hónap, 1, 3 vagy 10 év).

- **Eszközök** (ingatlan, jármű, befektetés, értéktárgy) és **kötelezettségek** (lakáshitel, kölcsön,
  tartozás) külön listán, dátumozott értékelésekkel. Új értéket bármikor rögzíthetsz; a korábbiak
  megmaradnak, ebből rajzolódik a múlt.
- Az érték változása **nem bevétel és nem kiadás**: a számlákat és a havi kimutatásokat nem érinti.
- A számlák egyenlege – a hitelkártya tartozása is – már a „Számlák összesen” sorban szerepel; a listákba
  csak az kerüljön, ami nem számla, különben kétszer számolódna.
- A múltbeli pontok az akkori egyenleggel, az akkor ismert értékeléssel és az akkori árfolyammal
  számolnak. Ha egy pénznemhez nincs árfolyam, az abban lévő érték kimarad, és ezt a fül jelzi.
- Új szenzor: `Nettó vagyon` (nem mutat értéket, ha hiányzik hozzá árfolyam).

## Banki kivonat importálása (CSV)

A Törzsadatok fül „Banki kivonat importálása” kártyáján: válaszd ki a számlát, majd a bank vagy a Revolut
által exportált CSV-fájlt.

- **Felismerés:** az elválasztót (pontosvessző, vessző, tabulátor), a karakterkódolást, a fejlécet (a
  kivonat eleji tájékoztató sorok után is), a dátum- és az összegformátumot, valamint az oszlopokat
  (dátum, előjeles összeg vagy külön terhelés és jóváírás, díj, megnevezés, közlemény, pénznem, állapot)
  magától felismeri. Ha téved, az előnézetben az oszlopok kézzel átállíthatók.
- **Előnézet:** semmi nem kerül be jóváhagyás nélkül. Soronként kipipálható, mi legyen bizonylat, és
  megadható a kategória.
- **Duplikációszűrés:** ami ebből a fájlból már be lett importálva, az nem vehető fel újra. A kézzel már
  rögzített tételt (azonos összeg, legfeljebb 3 nap eltéréssel) „hasonló bizonylat már van” jelzéssel
  mutatja, és alapból nem jelöli ki.
- **Partner és kategória:** a megnevezésben felismeri az ismert partnert (egész szóként), és a legutóbbi
  bizonylata alapján kitölti a kategóriát, a költséghelyet és a helyet. Az eredeti szöveg a megjegyzésbe
  kerül.
- **Kimarad:** a nem teljesült (visszavont, függő) tétel, a nulla összegű sor, és ami más pénznemben van,
  mint a számla.
- **Visszavonás:** importálás előtt mentés készül, és a „Legutóbbi importálások” listában az egész
  importálás egy gombbal visszavonható.

Az importált bizonylatok „CL” (banknál teljesült) állapotot kapnak. Az átvezetéseket az importálás nem
ismeri fel: a két számla közti mozgás kiadásként vagy bevételként jön be, és utólag írható át.

## Változásnapló és események

- **Változásnapló:** minden rögzítés, módosítás és törlés bekerül (mikor, mi, honnan: panel vagy
  szolgáltatás), a módosítás előtti állapottal együtt. A Törzsadatok fül „Változásnapló” kártyáján
  olvasható; a **törölt bizonylat innen visszahozható**. A napló a művelettel egy adatbázis-tranzakcióban
  íródik, a legutóbbi 5000 bejegyzés marad meg.
- **Home Assistant-események** (automatizmus indítható róluk):
  `hu_penzugyek_transaction_created`, `hu_penzugyek_transaction_updated`,
  `hu_penzugyek_transaction_deleted` (adatok: `transaction_id`, `kind`, `amount`, `currency`, `date`,
  `account`, `partner`, `category`), valamint `hu_penzugyek_budget_warning` és
  `hu_penzugyek_budget_exceeded`, amikor egy költségkeret egy bizonylat hatására kerül figyelmeztető vagy
  túllépett állapotba (`budget_id`, `name`, `amount`, `spent`, `projected`).

```yaml
trigger:
  - platform: event
    event_type: hu_penzugyek_budget_exceeded
action:
  - action: notify.mobile_app_telefon
    data:
      message: "Túllépted a(z) {{ trigger.event.data.name }} keretet."
```

## Tesztek

A pénzügyi motor Home Assistant nélkül is fut. A `tests/` mappa kitalált mintaadattal ellenőrzi a
pénzkezelést, a mentést és visszaállítást, a sémafrissítést, és azt, hogy az új verzió ugyanazt számolja,
mint az előző (`tests/fixtures/golden_0_15_0.json`). Futtatás: `python -m pytest tests`. A GitHub minden
feltöltéskor lefuttatja. A tervekről: [docs/UTEMTERV.md](docs/UTEMTERV.md).

## A Rezsikövető elsőbbsége

Ha a Rezsikövető (`hu_rezsi`) is fut, a fizetendő számlák onnan jönnek. Az itt felvett ütemezés **nem
számít**, ha ugyanarra szól, mint a Rezsikövető egy fiókja vagy előfizetés-tétele: nem vár megerősítésre,
és kimarad az előrejelzésből, a költségkeretek várható értékéből, az értesítésből és a szenzorokból.

Az egyezést a háttér állapítja meg (induláskor, óránként és a panel nyitásakor): a fiók vagy a tétel neve, illetve a szolgáltató egyezik az ütemezés
nevével vagy partnerével, vagy az ütemezés nevében szerepel a közmű fajtája (áram, villany, gáz, víz,
csatorna, távhő, hulladék, szemét). Az Ütemezett fülön ezek egyáltalán nem jelennek meg. A listájuk
a Törzsadatok fül Rezsikövető kártyáján nyitható le; ha egy találat téves, ott a „Mégis itt” gombbal
visszavehető. Csak a Törzsadatoknál kiválasztott
háztartás fiókjai számítanak. Ha a Rezsikövető megszűnik, a jelölések maguktól törlődnek.

A költségkeretek külön fülön vannak (Költségvetés).

## Bizonylat felvétele automatizmusból

A `hu_penzugyek.add_transaction` szolgáltatással szkriptből, automatizmusból (pl. NFC-címke) vagy
hangvezérlésből is rögzíthető kiadás vagy bevétel. A számla, a kategória, a költséghely és a hely név
szerint adható meg; ismert partnernél a hiányzó mezők a legutóbbi bizonylatából töltődnek ki.

```yaml
action: hu_penzugyek.add_transaction
data:
  account: Revolut HUF
  amount: 1240
  partner: Európa Pékség
```

A napi értesítés az esedékes tételeket két csoportban mutatja (lejárt, ma esedékes), csoportonként
darabszámmal és végösszeggel; utánuk a Rezsikövető lejárt, ma esedékes és könyvelésre váró számláit.

## Ismert korlátok (1.11.0)

- **Mi van gépi teszttel ellenőrizve, és mi nincs.** A számolás, a mentés, a visszaállítás, az
  importálás és a régi adatbázisok frissítése automatikus teszteken fut. A Home Assistanttal való
  együttműködést (indulás, panel, értesítés, szolgáltatás) ezek csak helyettesítő környezetben
  próbálják; frissítés után érdemes végigmenni a [próbalistán](docs/PROBA.md).
- Feltölteni (dokumentum, banki kivonat, Financisto-mentés) fájlonként legfeljebb 2,5 MB-ot lehet,
  mert a Home Assistant ennél nagyobb üzenetet nem fogad.
- A visszaállítás, a mentés letöltése és törlése, a Financisto-importálás és az árván maradt
  dokumentumok végleges törlése mindig rendszergazdai jogot kér, akkor is, ha a panel mindenkinek
  engedélyezve van.
- Az árfolyamokat kézzel vagy devizás bizonylattal lehet rögzíteni; automatikus letöltés nincs.
- A költségkeret havi; heti vagy éves keret nincs.
- A banki importálás két kitalált formátumon lett kipróbálva; valódi kivonatnál az oszlopok
  hozzárendelését érdemes az előnézetben ellenőrizni. Átvezetést nem ismer fel.
- A mentés letöltése csak az adatbázist adja; a csatolt dokumentumok másolata a szerveren marad.
- A rögzítéshez kapcsolat kell a Home Assistanttal (nincs offline mód).

## Licenc

© Gyuszko55. A projekt a [GNU AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html) licenc alatt érhető el:
szabadon használható, másolható és módosítható, de aki továbbadja vagy módosítva hálózaton szolgáltatja,
annak a forráskódot is elérhetővé kell tennie ugyanezzel a licenccel. A teljes szöveg a
[LICENSE](LICENSE) fájlban van.
