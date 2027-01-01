# Változások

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
