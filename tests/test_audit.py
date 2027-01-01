"""Változásnapló, törölt bizonylat visszahozása és a kibocsátott események."""

import json
from datetime import timedelta

import pytest

import sample
from loader import db


class Ticker:
    def __init__(self):
        self.moment = sample.NOW

    def __call__(self):
        self.moment += timedelta(seconds=1)
        return self.moment


@pytest.fixture
def database(tmp_path):
    d = db.Database(str(tmp_path / "a.db"), "HUF", now=Ticker())
    d.open()
    d.ids = sample.build(d)
    d.pop_events()
    yield d
    d.close()


def _log(d, **k):
    return d.call("audit_list", {"limit": 500, **k})["items"]


def test_building_the_sample_is_fully_logged(database):
    rows = _log(database)
    labels = {r["label"] for r in rows}
    assert {"Bizonylat rögzítve", "Számla felvéve", "Kategória felvéve", "Költséghely felvéve", "Hely felvéve",
            "Ütemezés felvéve", "Költségkeret felvéve", "Árfolyam felvéve", "Ütemezett tétel megerősítve"} <= labels
    # 30 kézzel rögzített bizonylat + 1, amely ütemezés megerősítéséből született
    assert len([r for r in rows if r["entity"] == "transaction" and r["action"] == "create"]) == 30
    assert len([r for r in rows if r["action"] == "confirm"]) == 1
    assert all(r["at"] and r["summary"] for r in rows if r["entity"] == "transaction")


def test_create_update_delete_restore(database):
    c = database.call
    before = {a["name"]: a["balance"] for a in c("bootstrap")["accounts"]}
    tx = {"kind": "expense", "date": "2027-01-14", "time": "12:00", "account_id": database.ids["cash"], "amount": 2500, "partner_name": "Teszt Bolt",
          "location_id": database.ids["loc"], "note": "próba",
          "lines": [{"category_id": database.ids["food"], "cost_center_id": database.ids["cc_home"], "amount": 2000, "note": "a"}, {"category_id": database.ids["fun"], "amount": 500}]}
    new_id = c("tx_save", {"tx": tx}, "panel")["id"]
    c("tx_save", {"tx": {**tx, "id": new_id, "amount": 3000, "lines": [{"category_id": database.ids["food"], "amount": 3000}]}}, "panel")
    original = c("tx_get", {"id": new_id})
    c("tx_delete", {"id": new_id}, "panel")
    assert {a["name"]: a["balance"] for a in c("bootstrap")["accounts"]} == before

    rows = [r for r in _log(database, entity="transaction") if r["entity_id"] == new_id]
    assert [r["label"] for r in rows] == ["Bizonylat törölve", "Bizonylat módosítva", "Bizonylat rögzítve"]
    assert all(r["source"] == "panel" for r in rows)
    deleted = rows[0]
    assert deleted["can_restore"] and "Teszt Bolt" in deleted["summary"] and "−3 000,00 HUF" in deleted["summary"]
    assert not rows[1]["can_restore"]
    # a módosítás előtti állapot megmarad a naplóban
    raw = database._conn.execute("SELECT old_data, new_data FROM audit_log WHERE id = ?", (rows[1]["id"],)).fetchone()
    assert json.loads(raw["old_data"])["amount"] == 2500 and json.loads(raw["new_data"])["amount"] == 3000

    restored = c("tx_restore", {"audit_id": deleted["id"]}, "panel")["id"]
    back = c("tx_get", {"id": restored})
    for key in ("kind", "date", "time", "status", "account_id", "amount", "partner_name", "location_id", "note"):
        assert back[key] == original[key], key
    assert [(ln["category_id"], ln["amount"]) for ln in back["lines"]] == [(ln["category_id"], ln["amount"]) for ln in original["lines"]]
    with pytest.raises(db.ValidationError):
        c("tx_restore", {"audit_id": deleted["id"]})  # kétszer nem hozható vissza
    with pytest.raises(db.ValidationError):
        c("tx_restore", {"audit_id": rows[2]["id"]})  # nem törlés
    again = [r for r in _log(database) if r["id"] == deleted["id"]][0]
    assert again["restored"] and not again["can_restore"]
    assert _log(database)[0]["label"] == "Törölt bizonylat visszahozva"
    assert database.call("health")["ok"]


def test_restore_of_split_fx_and_transfer(database):
    c = database.call
    for tx_id in (database.ids["split"], database.ids["fx"]):
        original = c("tx_get", {"id": tx_id})
        c("tx_delete", {"id": tx_id})
        row = _log(database)[0]
        back = c("tx_get", {"id": c("tx_restore", {"audit_id": row["id"]})["id"]})
        for key in ("amount", "orig_currency", "orig_amount", "partner_name", "date", "time"):
            assert back[key] == original[key], key
        assert len(back["lines"]) == len(original["lines"])
    transfer = next(t for t in c("tx_list", {"limit": 1000}) if t["kind"] == "transfer" and t["to_amount"])
    balances = {a["name"]: a["balance"] for a in c("bootstrap")["accounts"]}
    c("tx_delete", {"id": transfer["id"]})
    c("tx_restore", {"audit_id": _log(database)[0]["id"]})
    assert {a["name"]: a["balance"] for a in c("bootstrap")["accounts"]} == balances


def test_failed_write_leaves_no_log_row(database):
    count = len(_log(database))
    with pytest.raises(db.ValidationError):
        database.call("tx_save", {"tx": {"kind": "expense", "date": "2027-01-14", "account_id": 99999, "amount": 10, "lines": [{"amount": 10}]}})
    with pytest.raises(db.ValidationError):
        database.call("tx_save", {"tx": {"kind": "expense", "date": "rossz", "account_id": database.ids["cash"], "amount": 10}})
    assert len(_log(database)) == count and database.pop_events() == []


def test_read_methods_are_not_logged(database):
    count = len(_log(database))
    for method, params in (("bootstrap", {}), ("tx_list", {}), ("summary", {}), ("health", {}), ("backup_list", {})):
        database.call(method, params)
    assert len(_log(database)) == count


def test_events(database):
    c = database.call
    new_id = c("tx_save", {"tx": {"kind": "expense", "date": "2027-01-14", "account_id": database.ids["cash"], "amount": 990, "partner_name": "Pékség",
                                   "lines": [{"category_id": database.ids["bread"], "amount": 990}]}})["id"]
    events = database.pop_events()
    assert events[0] == ("transaction_created", {"transaction_id": new_id, "kind": "expense", "amount": 990.0, "currency": "HUF", "date": "2027-01-14",
                                                  "account": "Készpénz", "partner": "Pékség", "category": events[0][1]["category"]})
    assert "Pék áru" in events[0][1]["category"]
    assert database.pop_events() == []  # kiolvasás után ürül
    c("tx_save", {"tx": {"id": new_id, "kind": "expense", "date": "2027-01-14", "account_id": database.ids["cash"], "amount": 1000, "lines": [{"amount": 1000}]}})
    c("tx_delete", {"id": new_id})
    assert [e[0] for e in database.pop_events() if e[0].startswith("transaction")] == ["transaction_updated", "transaction_deleted"]
    c("schedule_confirm", {"id": database.ids["s_str"]})
    kinds = database.pop_events()
    created = [e for e in kinds if e[0] == "transaction_created"]
    assert len(created) == 1 and created[0][1]["schedule_id"] == database.ids["s_str"] and created[0][1]["currency"] == "EUR"


def test_budget_event_when_limit_is_crossed(database):
    c = database.call
    state = {b["name"]: b for b in c("budget_list", {})}
    car = state["Autó"]
    assert car["status"] in ("ok", "warn", "over")
    database.pop_events()
    c("tx_save", {"tx": {"kind": "expense", "date": "2027-01-15", "account_id": database.ids["card"], "amount": 500000, "lines": [{"category_id": database.ids["fuel"], "amount": 500000}]}})
    events = database.pop_events()
    crossed = [e for e in events if e[0] == "budget_exceeded"]
    if car["status"] == "over":
        assert crossed == []  # már túl volt lépve: nincs újabb esemény
    else:
        assert len(crossed) == 1 and crossed[0][1]["name"] == "Autó" and crossed[0][1]["spent"] > crossed[0][1]["amount"]
    c("tx_save", {"tx": {"kind": "expense", "date": "2027-01-15", "account_id": database.ids["card"], "amount": 10, "lines": [{"category_id": database.ids["fuel"], "amount": 10}]}})
    assert [e for e in database.pop_events() if e[0].startswith("budget")] == []


def test_log_is_trimmed(database, monkeypatch):
    import importlib

    audit = importlib.import_module("hp_engine.engine.audit")
    monkeypatch.setattr(audit, "KEEP_ROWS", 20)
    for i in range(30):
        database.call("rate_save", {"currency": "USD", "date": f"2026-11-{i + 1:02d}", "rate": 350 + i})
    assert database._conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == 20


def test_import_and_restore_are_logged(database):
    item = database.call("backup_create")
    database.call("backup_restore", {"name": item["name"]}, "panel")
    top = _log(database)[0]
    assert top["label"] == "Visszaállítás mentésből" and item["name"] in top["summary"] and top["source"] == "panel"
