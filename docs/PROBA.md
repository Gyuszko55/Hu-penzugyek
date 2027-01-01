# Próbalista az 1.0.0 előtt

Ezeket csak valódi Home Assistantban lehet kipróbálni. Ha mind rendben van, a 0.23.0 változtatás nélkül
lehet 1.0.0. Ami nem megy, azt elég a pont számával jelezni.

Előtte: **Beállítások → Rendszer → Biztonsági mentések** alatt készíts egy Home Assistant-mentést.

1. **Frissítés.** HACS-ben frissítés 0.23.0-ra, újraindítás. A panel megnyílik, a számlák egyenlege
   ugyanaz, mint előtte. A Törzsadatok → Adatbiztonság kártyán megjelent egy „frissítés" okú mentés.
2. **Napló.** Beállítások → Rendszer → Naplók: nincs `hu_penzugyek` hibaüzenet az indulás után.
3. **Épség.** Törzsadatok → Adatbiztonság → Ellenőrzés: „rendben".
4. **Rögzítés.** Új bizonylat két tételsorral, mentés; megjelenik a listában, a számla egyenlege változik,
   a `sensor` értékek frissülnek.
5. **Dokumentum.** A bizonylathoz fénykép csatolása a telefon kamerájával, majd megnyitása. Egy nagy
   (5 MB feletti) fotó is felmegy-e (a panel lekicsinyíti)?
6. **Mentés és visszaállítás.** Kézi mentés → egy próbabizonylat felvétele → visszaállítás a mentésből:
   a próbabizonylat eltűnik.
7. **Banki kivonat.** Egy valódi CSV betöltése előnézetig: jók-e a felismert oszlopok, összegek, dátumok?
   (Felvenni nem kötelező; ha felveszed, az importálás egyben visszavonható.)
8. **Rezsikövető.** Az Ütemezések fülön a Rezsikövető tételei látszanak, a nálunk duplán felvettek nem.
9. **Alsó sáv.** A Bizonylatok fülön az alsó eszközsor a telefon navigációs sávja fölött van, és
   görgetéskor a helyén marad.
10. **Napi feladat.** Másnap 8 óra után van „napi" okú mentés, és ha van esedékes tétel, értesítés.
11. **Szolgáltatás.** Fejlesztői eszközök → Műveletek: `hu_penzugyek.add_transaction` számlanévvel és
    összeggel felvesz egy bizonylatot.
12. **Nem rendszergazda** (csak ha engedélyezted): rögzíteni tud, de a visszaállítás hibát ad.
