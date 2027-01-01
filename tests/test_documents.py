"""Dokumentumok csatolása bizonylathoz: típusellenőrzés, tárolás, törlés, visszahozás."""

import base64
import importlib
import os

import pytest

import sample
from loader import db

documents = importlib.import_module("hp_engine.engine.documents")

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64 + b"blokk-foto"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
PDF = b"%PDF-1.4\n%szamla\n" + b"0" * 200
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 20
HEIC = b"\x00\x00\x00\x18ftypheic" + b"\x00" * 20


def b64(data):
    return base64.b64encode(data).decode()


@pytest.fixture
def database(tmp_path):
    d = db.Database(str(tmp_path / "hu_penzugyek.db"), "HUF", now=lambda: sample.NOW)
    d.open()
    d.ids = sample.build(d)
    d.docs = str(tmp_path / documents.DOCS_DIR)
    yield d
    d.close()


@pytest.mark.parametrize(("data", "mime"), [(JPEG, "image/jpeg"), (PNG, "image/png"), (PDF, "application/pdf"), (WEBP, "image/webp"), (HEIC, "image/heic"),
                                            (b"GIF89a" + b"\x00" * 10, "image/gif")])
def test_type_is_taken_from_the_content(data, mime):
    assert documents.sniff(data)[0] == mime


@pytest.mark.parametrize("data", [b"MZ\x90\x00" + b"\x00" * 50, b"<html><script>alert(1)</script>", b"PK\x03\x04zip", b"#!/bin/sh\nrm -rf /", b"\x00" * 40, b"%PD", b"RIFF1234WAVE"])
def test_other_content_is_not_recognised(data):
    assert documents.sniff(data) is None


def test_attach_list_get_delete(database):
    c = database.call
    tx = database.ids["split"]
    first = c("doc_add", {"tx_id": tx, "name": "blokk.jpg", "data_b64": b64(JPEG)}, "panel")
    second = c("doc_add", {"tx_id": tx, "name": "szamla.pdf", "data_b64": b64(PDF)})
    assert first["mime"] == "image/jpeg" and first["size"] == len(JPEG) and second["mime"] == "application/pdf"
    listed = c("doc_list", {"tx_id": tx})
    assert [(d["name"], d["image"], d["missing"]) for d in listed] == [("blokk.jpg", True, False), ("szamla.pdf", False, False)]
    assert sorted(os.listdir(database.docs)) == sorted(f for f in os.listdir(database.docs)) and len(os.listdir(database.docs)) == 2
    got = c("doc_get", {"id": first["id"]})
    assert base64.b64decode(got["data_b64"]) == JPEG and got["mime"] == "image/jpeg" and got["name"] == "blokk.jpg"
    # a bizonylat listájában és adatlapján látszik, hány csatolmánya van
    assert c("tx_get", {"id": tx})["doc_count"] == 2
    assert next(t for t in c("tx_list", {"limit": 1000}) if t["id"] == tx)["doc_count"] == 2
    assert next(t for t in c("tx_list", {"limit": 1000}) if t["id"] == database.ids["fx"])["doc_count"] == 0
    c("doc_delete", {"id": first["id"]})
    assert [d["name"] for d in c("doc_list", {"tx_id": tx})] == ["szamla.pdf"] and len(os.listdir(database.docs)) == 1
    with pytest.raises(db.ValidationError):
        c("doc_get", {"id": first["id"]})
    labels = [r["label"] for r in c("audit_list", {"limit": 5})["items"]]
    assert labels[:3] == ["Dokumentum törölve", "Dokumentum csatolva", "Dokumentum csatolva"]
    assert c("audit_list", {"limit": 1})["items"][0]["summary"] == "blokk.jpg"
    assert c("health")["ok"]


def test_rejections_leave_nothing_behind(database):
    c = database.call
    tx = database.ids["split"]
    big = b"\xff\xd8\xff" + b"\x00" * documents.MAX_BYTES
    for params, msg in (
        ({"tx_id": tx, "name": "virus.exe", "data_b64": b64(b"MZ\x90\x00" + b"\x00" * 50)}, "Csak kép"),
        ({"tx_id": tx, "name": "kep.jpg", "data_b64": b64(b"<html>nem kep</html>")}, "Csak kép"),   # a név és a tartalom eltér: a tartalom dönt
        ({"tx_id": tx, "name": "nagy.jpg", "data_b64": b64(big)}, "túl nagy"),
        ({"tx_id": tx, "name": "ures.jpg", "data_b64": ""}, "üres"),
        ({"tx_id": tx, "name": "rossz.jpg", "data_b64": "%%%"}, "nem olvasható"),
        ({"tx_id": 99999, "name": "a.jpg", "data_b64": b64(JPEG)}, "bizonylat nem található"),
    ):
        with pytest.raises(db.ValidationError, match=msg):
            c("doc_add", params)
    assert c("doc_list", {"tx_id": tx}) == [] and not os.path.isdir(database.docs) or os.listdir(database.docs) == []
    c("doc_add", {"tx_id": tx, "name": "a.jpg", "data_b64": b64(JPEG)})
    with pytest.raises(db.ValidationError, match="már csatolva"):
        c("doc_add", {"tx_id": tx, "name": "masik-nev.jpg", "data_b64": b64(JPEG)})
    assert len(os.listdir(database.docs)) == 1


def test_file_name_cannot_escape_the_folder(database):
    c = database.call
    tx = database.ids["split"]
    for i, name in enumerate(("../../etc/passwd", "..\\..\\windows\\system.ini", "/abs/path/szamla.pdf", "a\x00b.jpg", "", "x" * 400 + ".jpg")):
        doc = c("doc_add", {"tx_id": tx, "name": name, "data_b64": b64(JPEG + bytes([i]))})
        assert "/" not in doc["name"] and "\\" not in doc["name"] and "\x00" not in doc["name"] and 0 < len(doc["name"]) <= 120
    stored = os.listdir(database.docs)
    assert len(stored) == 6 and all(__import__("re").fullmatch(r"[0-9a-f]{16}_\d+\.jpg", f) for f in stored)
    # a tárolón kívül semmi nem jött létre
    parent = os.path.dirname(database.docs)
    assert sorted(os.listdir(parent)) == sorted(["hu_penzugyek.db", documents.DOCS_DIR])


def test_limit_per_entry(database):
    c = database.call
    tx = database.ids["fx"]
    for i in range(documents.MAX_PER_TX):
        c("doc_add", {"tx_id": tx, "name": f"{i}.jpg", "data_b64": b64(JPEG + bytes([i]))})
    with pytest.raises(db.ValidationError, match="legfeljebb"):
        c("doc_add", {"tx_id": tx, "name": "sok.jpg", "data_b64": b64(JPEG + b"x")})


def test_deleted_entry_keeps_documents_and_restore_reattaches_them(database):
    c = database.call
    tx = database.ids["split"]
    c("doc_add", {"tx_id": tx, "name": "blokk.jpg", "data_b64": b64(JPEG)})
    c("doc_add", {"tx_id": tx, "name": "szamla.pdf", "data_b64": b64(PDF)})
    c("tx_delete", {"id": tx})
    orphans = c("doc_orphans")
    assert orphans["count"] == 2 and orphans["size"] == len(JPEG) + len(PDF) and len(os.listdir(database.docs)) == 2
    row = next(r for r in c("audit_list", {"limit": 5})["items"] if r["can_restore"])
    new_id = c("tx_restore", {"audit_id": row["id"]})["id"]
    assert [d["name"] for d in c("doc_list", {"tx_id": new_id})] == ["blokk.jpg", "szamla.pdf"]
    assert c("doc_orphans")["count"] == 0 and c("tx_get", {"id": new_id})["doc_count"] == 2
    # másodszor törölve és véglegesen takarítva: a fájlok is eltűnnek
    c("tx_delete", {"id": new_id})
    assert c("doc_purge_orphans")["deleted"] == 2 and os.listdir(database.docs) == [] and c("doc_orphans")["count"] == 0
    assert c("health")["ok"]


def test_missing_or_changed_file_is_detected(database):
    c = database.call
    tx = database.ids["split"]
    a = c("doc_add", {"tx_id": tx, "name": "a.jpg", "data_b64": b64(JPEG)})
    b = c("doc_add", {"tx_id": tx, "name": "b.pdf", "data_b64": b64(PDF)})
    files = {f.split("_")[1].split(".")[0]: f for f in os.listdir(database.docs)}
    os.remove(os.path.join(database.docs, files[str(a["id"])]))
    with open(os.path.join(database.docs, files[str(b["id"])]), "ab") as handle:
        handle.write(b"hozzairva")
    with pytest.raises(db.ValidationError, match="hiányzik"):
        c("doc_get", {"id": a["id"]})
    with pytest.raises(db.ValidationError, match="megsérült"):
        c("doc_get", {"id": b["id"]})
    assert c("doc_list", {"tx_id": tx})[0]["missing"] is True
    health = c("health")
    assert not health["ok"] and any("1 csatolt dokumentum fájlja hiányzik" in p for p in health["problems"])
    c("doc_delete", {"id": a["id"]})   # a hiányzó fájlú bejegyzés is törölhető
    health = c("health")                # a megváltozott fájlt a méretéből is észreveszi
    assert not health["ok"] and any("megsérült vagy megváltozott" in p for p in health["problems"])
    c("doc_delete", {"id": b["id"]})
    assert c("health")["ok"]


def test_backup_keeps_documents_and_restore_brings_files_back(database):
    c = database.call
    tx = c("tx_list", {"limit": 1})["items"][0]["id"] if isinstance(c("tx_list", {"limit": 1}), dict) else c("tx_list", {"limit": 1})[0]["id"]
    doc = c("doc_add", {"tx_id": tx, "name": "szamla.pdf", "data_b64": b64(PDF)})["id"]
    saved = c("backup_create")["name"]
    copies = os.path.join(os.path.dirname(database.docs), "hu_penzugyek_backups", "dokumentumok")
    assert len(os.listdir(copies)) == 1
    c("doc_delete", {"id": doc})
    c("backup_create", {"reason": "napi"})
    assert os.listdir(database.docs) == [] and len(os.listdir(copies)) == 1      # a kézi mentés még hivatkozik rá
    assert c("backup_restore", {"name": saved})["health"]["ok"]
    assert base64.b64decode(c("doc_get", {"id": doc})["data_b64"]) == PDF
    # ha már sem az adatbázis, sem mentés nem hivatkozik rá, a másolat is törlődik
    c("doc_delete", {"id": doc})
    for item in c("backup_list")["items"]:
        c("backup_delete", {"name": item["name"]})
    c("backup_create", {"reason": "napi"})
    assert os.listdir(copies) == []
