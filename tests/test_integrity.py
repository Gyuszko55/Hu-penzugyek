"""Adatsértetlenség hibák közben: a napló, a fájlok és az adatbázis együtt változnak, vagy sehogy."""

import base64
import json
import os
import shutil
import sqlite3

import pytest

import sample
from loader import backup, db

HERE = os.path.dirname(os.path.abspath(__file__))
PNG = b"\x89PNG\r\n\x1a\n" + b"\x01" * 80
PDF = b"%PDF-1.4\n" + b"\x02" * 80


def b64(data):
    return base64.b64encode(data).decode()


@pytest.fixture
def database(tmp_path):
    d = db.Database(str(tmp_path / "hu_penzugyek.db"), "HUF", now=lambda: sample.NOW)
    d.open()
    d.ids = sample.build(d)
    d.docs = str(tmp_path / "hu_penzugyek_docs")
    yield d
    d.close()


def _files(d):
    return sorted(os.listdir(d.docs)) if os.path.isdir(d.docs) else []


# --- változásnapló ---------------------------------------------------------------------------

def test_audit_failure_rolls_the_operation_back(database, monkeypatch):
    c, ids = database.call, database.ids
    before = (len(c("tx_list", {"limit": 5000})), c("audit_list", {"limit": 1})["total"])

    def broken(*args, **kwargs):
        raise sqlite3.OperationalError("a napló nem írható")

    monkeypatch.setattr(database, "_audit_after", broken)
    with pytest.raises(sqlite3.OperationalError):
        c("tx_save", {"tx": {"kind": "expense", "date": "2027-01-15", "account_id": ids["bank"], "amount": 500, "lines": [{"amount": 500}]}})
    with pytest.raises(sqlite3.OperationalError):
        c("tx_delete", {"id": ids["split"]})
    monkeypatch.undo()
    # sem a bizonylat, sem a törlés nem történt meg napló nélkül
    assert (len(c("tx_list", {"limit": 5000})), c("audit_list", {"limit": 1})["total"]) == before
    assert c("tx_get", {"id": ids["split"]})["id"] == ids["split"]


# --- dokumentumok ----------------------------------------------------------------------------

def test_failed_attach_leaves_no_file(database, monkeypatch):
    c, tx = database.call, database.ids["split"]
    monkeypatch.setattr(database, "_audit_after", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hiba a véglegesítés előtt")))
    with pytest.raises(RuntimeError):
        c("doc_add", {"tx_id": tx, "name": "a.png", "data_b64": b64(PNG)})
    monkeypatch.undo()
    assert _files(database) == [] and c("doc_list", {"tx_id": tx}) == []
    assert c("health")["ok"]


def test_failed_delete_keeps_record_and_file(database, monkeypatch):
    c, tx = database.call, database.ids["split"]
    doc = c("doc_add", {"tx_id": tx, "name": "a.png", "data_b64": b64(PNG)})["id"]
    monkeypatch.setattr(database, "_audit_after", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hiba")))
    with pytest.raises(RuntimeError):
        c("doc_delete", {"id": doc})
    monkeypatch.undo()
    assert len(_files(database)) == 1
    assert c("doc_get", {"id": doc})["size"] == len(PNG)          # a rekord és a fájl is megvan, sértetlenül
    c("doc_delete", {"id": doc})
    assert _files(database) == []


def test_stray_files_are_reported_and_cleaned_but_foreign_files_untouched(database):
    c, tx = database.call, database.ids["split"]
    c("doc_add", {"tx_id": tx, "name": "a.png", "data_b64": b64(PNG)})
    stray = os.path.join(database.docs, "0123456789abcdef_999.pdf")
    other = os.path.join(database.docs, "sajat jegyzet.txt")
    for path in (stray, other):
        with open(path, "wb") as handle:
            handle.write(PDF)
    health = c("health")
    assert health["ok"] and health["stray_files"] == 1           # nem adathiba, de jelezzük
    assert c("doc_orphans")["stray"] == 1
    assert c("doc_purge_orphans") == {"deleted": 0, "stray": 1, "name": "0 dokumentum"}
    assert not os.path.exists(stray) and os.path.exists(other)   # csak a saját elnevezésű fájlhoz nyúl
    assert len(c("doc_list", {"tx_id": tx})) == 1 and c("health")["stray_files"] == 0


def test_deep_health_check_finds_same_size_tampering(database):
    c, tx = database.call, database.ids["split"]
    c("doc_add", {"tx_id": tx, "name": "a.png", "data_b64": b64(PNG)})
    path = os.path.join(database.docs, _files(database)[0])
    with open(path, "wb") as handle:
        handle.write(PNG[:-1] + b"\x07")                          # ugyanakkora, más tartalom
    assert c("health")["ok"]
    deep = c("health", {"deep": True})
    assert not deep["ok"] and any("megsérült" in p for p in deep["problems"])


def test_health_flags_inconsistent_foreign_amount(database):
    c = database.call
    assert c("health")["ok"]
    database._conn.execute("UPDATE transactions SET orig_currency='EUR', orig_amount=NULL WHERE id=?", (database.ids["split"],))
    database._conn.commit()
    assert any("eredeti pénznem" in p for p in c("health")["problems"])


# --- árfolyam --------------------------------------------------------------------------------

def test_entries_before_the_first_rate_are_flagged_as_estimated(database):
    c, ids = database.call, database.ids
    rep = c("report", {"group_by": "category", "date_from": "2026-01-01", "date_to": "2027-12-31", "currency": "ALL"})
    assert rep["estimated_rates"] == []                           # a mintában minden devizás tétel előtt van árfolyam
    c("tx_save", {"tx": {"kind": "expense", "date": "2026-03-01", "account_id": ids["eur"], "amount": 10, "partner_name": "Régi", "lines": [{"category_id": ids["fun"], "amount": 10}]}})
    rep = c("report", {"group_by": "category", "date_from": "2026-01-01", "date_to": "2027-12-31", "currency": "ALL"})
    assert rep["estimated_rates"] == [{"currency": "EUR", "count": 1, "first_rate": "2026-10-01"}]
    c("rate_save", {"currency": "EUR", "date": "2026-02-01", "rate": 380})
    rep = c("report", {"group_by": "category", "date_from": "2026-01-01", "date_to": "2027-12-31", "currency": "ALL"})
    assert rep["estimated_rates"] == []
    assert c("report", {"group_by": "category", "date_from": "2026-01-01", "date_to": "2027-12-31"})["estimated_rates"] == []


# --- banki importálás ------------------------------------------------------------------------

def test_bank_undo_keeps_entries_recorded_after_the_import(database):
    c, ids = database.call, database.ids
    data = b64("Dátum;Partner;Összeg;Pénznem\n2027-01-10;Könyvesbolt;-4 990;HUF\n2027-01-11;Piac;-2 350;HUF\n".encode())
    rows = [{"index": r["index"]} for r in c("bank_preview", {"data_b64": data, "account_id": ids["bank"]})["rows"]]
    batch = c("bank_commit", {"data_b64": data, "account_id": ids["bank"], "rows": rows})
    manual = c("tx_save", {"tx": {"kind": "expense", "date": "2027-01-12", "account_id": ids["bank"], "amount": 777, "partner_name": "Kézi", "lines": [{"amount": 777}]}})["id"]
    goal = c("goal_save", {"goal": {"name": "Import után", "target": 1000}})["id"]
    assert c("bank_undo", {"batch_id": batch["batch_id"]})["deleted"] == 2
    assert c("tx_get", {"id": manual})["amount"] == 777           # a visszavonás nem mentésből állít vissza
    assert any(g["id"] == goal for g in c("goal_list"))


# --- szolgáltatás ----------------------------------------------------------------------------

@pytest.mark.parametrize("amount, expected", [("1240,50", 1240.5), ("1 240.5", 1240.5), (1240.5, 1240.5), (0.1 + 0.2, 0.3), ("99", 99.0)])
def test_quick_add_accepts_text_and_number_amounts(database, amount, expected):
    out = database.call("quick_add", {"account": "Készpénz", "amount": amount, "partner": "Pékség"})
    assert database.call("tx_get", {"id": out["id"]})["amount"] == expected


@pytest.mark.parametrize("amount", ["sok", "", "-5", "1e400", None])
def test_quick_add_refuses_bad_amounts(database, amount):
    with pytest.raises(db.ValidationError):
        database.call("quick_add", {"account": "Készpénz", "amount": amount})


# --- régi verziók adatbázisai ----------------------------------------------------------------

EXPECTED = json.load(open(os.path.join(HERE, "fixtures", "old_schemas.json"), encoding="utf-8"))


@pytest.mark.parametrize("version", sorted(EXPECTED, key=int))
def test_database_written_by_an_old_release_upgrades_intact(tmp_path, version):
    """A fájlokat az akkori kiadás valódi kódja írta (0.3.0, 0.5.0, 0.6.0, 0.8.0), kitalált adatokkal."""
    path = str(tmp_path / "hu_penzugyek.db")
    shutil.copy(os.path.join(HERE, "fixtures", f"old_schema_{version}.db"), path)
    database = db.Database(path, "HUF", now=lambda: sample.NOW)
    database.open()
    want = EXPECTED[version]
    assert database.startup_backup["reason"] == "frissites"
    assert {a["name"]: a["balance"] for a in database.call("bootstrap")["accounts"]} == want["balances"]
    assert len(database.call("tx_list", {"limit": 100})) == want["tx"] and len(database.call("schedule_list")) == want["schedules"]
    health = database.call("health", {"deep": True})
    assert health["ok"], health["problems"]
    # a frissített adatbázis használható: rögzítés, majd a frissítés előtti mentés visszaállítása
    bank = next(a["id"] for a in database.call("bootstrap")["accounts"] if a["name"] == "Folyószámla")
    database.call("tx_save", {"tx": {"kind": "expense", "date": "2027-01-15", "account_id": bank, "amount": 1000, "lines": [{"amount": 1000}]}})
    database.call("backup_restore", {"name": database.startup_backup["name"]})
    assert {a["name"]: a["balance"] for a in database.call("bootstrap")["accounts"]} == want["balances"]
    assert database.call("health")["ok"]
    database.close()
