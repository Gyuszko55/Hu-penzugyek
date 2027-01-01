"""Teljes körút a mintaadaton: minden terület használata után az adatok épek, és a mentésből
pontosan ugyanaz az állapot áll vissza."""

import base64
import json
from datetime import timedelta

import pytest

import sample
from loader import db

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
CSV = "Dátum;Partner;Összeg;Pénznem\n2027-01-10;Könyvesbolt;-4 990;HUF\n2027-01-11;Piac;-2 350;HUF\n".encode()


class Ticker:
    def __init__(self):
        self.moment = sample.NOW

    def __call__(self):
        self.moment += timedelta(seconds=1)
        return self.moment


@pytest.fixture
def database(tmp_path):
    d = db.Database(str(tmp_path / "hu_penzugyek.db"), "HUF", now=Ticker())
    d.open()
    d.ids = sample.build(d)
    yield d
    d.close()


def _state(d):
    """Az adatbázis teljes, a felület által látható állapota."""
    c = d.call
    out = {name: c(name, {}) for name in ("bootstrap", "summary", "budget_list", "goal_list", "rate_list", "schedule_list", "wealth_list",
                                            "net_worth", "cashflow", "ext_state", "bank_batches", "doc_orphans")}
    out["tx"] = c("tx_list", {"limit": 5000})
    out["forecast"] = c("forecast", {"until": "2027-12-31"})
    out["report"] = c("report", {"group_by": "category", "date_from": "2026-01-01", "date_to": "2027-12-31"})
    return json.loads(json.dumps(out, sort_keys=True, default=str))


def test_full_journey_keeps_data_consistent_and_restorable(database):
    c, ids = database.call, database.ids
    assert c("health")["ok"]
    start = _state(database)
    saved = c("backup_create")["name"]

    # minden terület használata
    goal = c("goal_save", {"goal": {"name": "Nyaralás", "target": 400000, "account_id": ids["save"]}})["id"]
    item = c("wealth_save", {"item": {"name": "Autó", "side": "asset", "value": 3200000, "date": "2027-01-01"}})["id"]
    c("wealth_value_save", {"item_id": item, "date": "2027-01-15", "value": 3150000})
    tx = c("tx_save", {"tx": {"kind": "expense", "date": "2027-01-15", "account_id": ids["bank"], "amount": 12345.67, "partner_name": "Barkácsbolt",
                              "lines": [{"category_id": ids["home"], "amount": 10000}, {"category_id": ids["fun"], "amount": 2345.67}]}})["id"]
    doc = c("doc_add", {"tx_id": tx, "name": "blokk.png", "data_b64": base64.b64encode(PNG).decode()})["id"]
    preview = c("bank_preview", {"data_b64": base64.b64encode(CSV).decode(), "account_id": ids["bank"]})
    rows = [{"index": r["index"]} for r in preview["rows"]]
    batch = c("bank_commit", {"data_b64": base64.b64encode(CSV).decode(), "account_id": ids["bank"], "rows": rows})
    assert batch["created"] == 2
    c("tx_delete", {"id": tx})
    assert c("doc_orphans")["items"][0]["id"] == doc
    entry = next(e for e in c("audit_list", {"limit": 20})["items"] if e["action"] == "delete" and e["entity"] == "transaction")
    restored = c("tx_restore", {"audit_id": entry["id"]})["id"]
    assert c("doc_list", {"tx_id": restored})[0]["id"] == doc
    c("bank_undo", {"batch_id": batch["batch_id"]})
    c("goal_delete", {"id": goal})

    health = c("health")
    assert health["ok"], health
    changed = _state(database)
    assert changed != start

    # visszaállítás: pontosan a mentéskori állapot, és előtte biztonsági mentés készült
    c("backup_restore", {"name": saved})
    # a később csatolt dokumentum fájlja bejegyzés nélkül maradt: ezt jelezzük, és egy lépésben eltakarítható
    assert c("doc_orphans")["stray"] == 1 and c("health")["stray_files"] == 1
    assert c("doc_purge_orphans")["stray"] == 1
    assert _state(database) == start
    assert c("health")["ok"]
    assert "visszaallitas" in {b["reason"] for b in c("backup_list")["items"]}
