"""Tervezés: áthozott keretmaradvány, megtakarítási célok, számlánkénti cash-flow előrejelzés."""

from datetime import datetime

import pytest

import sample
from loader import db


@pytest.fixture
def database(tmp_path):
    d = db.Database(str(tmp_path / "p.db"), "HUF", now=lambda: sample.NOW)  # 2027-01-15
    d.open()
    d.ids = sample.build(d)
    yield d
    d.close()


def _budget(d, name, month=None):
    return next(b for b in d.call("budget_list", {"month": month} if month else {}) if b["name"] == name)


# ------------------------------------------------------------------ áthozott maradvány

def test_budget_without_rollover_is_unchanged(database):
    b = _budget(database, "Élelmezés")
    assert b["rollover"] is False and b["carried"] == 0 and b["available"] == b["amount"] == 60000
    assert b["remaining"] == b["amount"] - b["spent"]


def test_rollover_carries_unspent_and_overspent_months(database):
    c = database.call
    base = _budget(database, "Élelmezés")
    spent = {m: _budget(database, "Élelmezés", m)["spent"] for m in ("2026-10", "2026-11", "2026-12", "2027-01")}
    assert spent["2026-12"] > spent["2026-11"] > 0  # decemberben a megosztott bizonylat is ide esik
    c("budget_save", {"budget": {"id": base["id"], "name": "Élelmezés", "amount": 60000, "category_ids": base["category_ids"],
                                 "rollover": True, "rollover_from": "2026-11"}})
    jan = _budget(database, "Élelmezés")
    expected = round((60000 - spent["2026-11"]) + (60000 - spent["2026-12"]), 2)
    assert jan["rollover"] and jan["rollover_from"] == "2026-11" and jan["carried"] == expected
    assert jan["available"] == round(60000 + expected, 2) and jan["remaining"] == round(jan["available"] - jan["spent"], 2)
    assert jan["amount"] == 60000  # a havi keret maga nem változik
    # a kezdő hónapban még nincs mit áthozni, az azt megelőzőben sem
    assert _budget(database, "Élelmezés", "2026-11")["carried"] == 0
    assert _budget(database, "Élelmezés", "2026-10")["carried"] == 0
    assert _budget(database, "Élelmezés", "2026-12")["carried"] == round(60000 - spent["2026-11"], 2)


def test_rollover_overspend_reduces_next_month_and_sets_status(database):
    c = database.call
    car = _budget(database, "Autó")  # 20 000 Ft keret, havonta ennél több üzemanyag
    c("budget_save", {"budget": {"id": car["id"], "name": "Autó", "amount": 20000, "category_ids": car["category_ids"], "rollover": True, "rollover_from": "2026-12"}})
    jan = _budget(database, "Autó")
    assert jan["carried"] < 0 and jan["available"] < 20000 and jan["status"] == "over"


def test_rollover_start_defaults_to_current_month_and_is_kept(database):
    c = database.call
    b = _budget(database, "Rezsi")
    args = {"id": b["id"], "name": "Rezsi", "amount": 30000, "category_ids": b["category_ids"], "cost_center_ids": b["cost_center_ids"]}
    c("budget_save", {"budget": {**args, "rollover": True}})
    assert _budget(database, "Rezsi")["rollover_from"] == "2027-01" and _budget(database, "Rezsi")["carried"] == 0
    c("budget_save", {"budget": {**args, "rollover": True, "amount": 31000}})
    assert _budget(database, "Rezsi")["rollover_from"] == "2027-01"  # szerkesztéskor nem indul újra
    c("budget_save", {"budget": {**args, "rollover": False}})
    off = _budget(database, "Rezsi")
    assert off["rollover"] is False and off["rollover_from"] == "" and off["carried"] == 0
    with pytest.raises(db.ValidationError):
        c("budget_save", {"budget": {**args, "rollover": True, "rollover_from": "2027-13"}})


# ------------------------------------------------------------------ megtakarítási célok

def test_goal_linked_to_account(database):
    c = database.call
    gid = c("goal_save", {"goal": {"name": "Nyaralás", "target": 2000000, "account_id": database.ids["save"], "target_date": "2027-07-31"}})["id"]
    g = next(x for x in c("goal_list") if x["id"] == gid)
    assert g["current"] == 1400000 and g["account_name"] == "Megtakarítás" and g["currency"] == "HUF"
    assert g["remaining"] == 600000 and g["percent"] == 70 and not g["done"] and not g["overdue"]
    assert g["months_left"] == 6 and g["monthly_needed"] == pytest.approx(600000 / 7, abs=0.01)  # januártól júliusig 7 hónap
    # a számla egyenlegének változása a célt is mozgatja
    c("tx_save", {"tx": {"kind": "transfer", "date": "2027-01-15", "account_id": database.ids["bank"], "to_account_id": database.ids["save"], "amount": 600000}})
    g = next(x for x in c("goal_list") if x["id"] == gid)
    assert g["done"] and g["percent"] == 100 and g["remaining"] == 0 and g["monthly_needed"] == 0


def test_goal_manual_and_validation(database):
    c = database.call
    gid = c("goal_save", {"goal": {"name": "Új tető", "target": "1 500 000", "saved": 250000.5}})["id"]
    g = next(x for x in c("goal_list") if x["id"] == gid)
    assert g["current"] == 250000.5 and g["account_id"] is None and g["monthly_needed"] is None and g["months_left"] is None and g["percent"] == 17
    c("goal_save", {"goal": {"id": gid, "name": "Új tető", "target": 1500000, "saved": 300000, "target_date": "2026-12-31"}})
    g = next(x for x in c("goal_list") if x["id"] == gid)
    assert g["overdue"] and g["months_left"] == 0 and g["monthly_needed"] == 0
    for bad in ({"name": "", "target": 1}, {"name": "X", "target": 0}, {"name": "X", "target": 10, "account_id": 9999}, {"name": "X", "target": 10, "saved": -1},
                {"name": "X", "target": 10, "target_date": "holnap"}, {"name": "Új tető", "target": 5}, {"id": 9999, "name": "Y", "target": 5}):
        with pytest.raises(db.ValidationError):
            c("goal_save", {"goal": bad})
    c("goal_delete", {"id": gid})
    assert all(x["id"] != gid for x in c("goal_list"))
    labels = [r["label"] for r in c("audit_list", {"limit": 10})["items"]]
    assert "Megtakarítási cél törölve" in labels and "Megtakarítási cél módosítva" in labels and "Megtakarítási cél felvéve" in labels


def test_goal_survives_account_delete(database):
    c = database.call
    acc = c("account_save", {"name": "Persely", "type": "savings", "opening_balance": 5000})["id"]
    gid = c("goal_save", {"goal": {"name": "Bicikli", "target": 100000, "account_id": acc}})["id"]
    c("account_delete", {"id": acc})
    g = next(x for x in c("goal_list") if x["id"] == gid)
    assert g["account_id"] is None and g["current"] == 0


# ------------------------------------------------------------------ cash-flow

def test_cashflow_follows_schedules(database):
    c = database.call
    flow = c("cashflow", {"days": 60})
    assert flow["from"] == "2027-01-15" and flow["until"] == "2027-03-16"
    by = {a["name"]: a for a in flow["accounts"]}
    bank = by["Folyószámla"]
    start = next(a["balance"] for a in c("bootstrap")["accounts"] if a["name"] == "Folyószámla")
    # Internet: jan. 28., febr. 28.; Biztosítás: febr. 1.; Fizetés: febr. 5., márc. 5.
    assert bank["balance"] == start and bank["moves"] == 5
    assert bank["end"] == round(start - 2 * 7990 - 48000 + 2 * 415500, 2) and bank["change"] == round(bank["end"] - start, 2)
    assert bank["lowest"] == round(start - 7990 - 48000, 2) and bank["lowest_date"] == "2027-02-01" and bank["lowest_cause"] == "Biztosítás"
    assert [p["date"] for p in bank["points"]] == ["2027-01-15", "2027-01-28", "2027-02-01", "2027-02-05", "2027-02-28", "2027-03-05", "2027-03-16"]
    assert not bank["shortfall"] and flow["shortfalls"] == []
    eur = by["Euró számla"]
    assert eur["currency"] == "EUR" and eur["moves"] == 2 and eur["end"] == round(eur["balance"] - 2 * 12.99, 2)
    cash = by["Készpénz"]
    assert cash["moves"] == 0 and cash["end"] == cash["balance"] and len(cash["points"]) == 2
    # a hitelkártya ma is mínuszban van, de a keretén belül: ez nem hiány
    assert by["Hitelkártya"]["balance"] < 0 and not by["Hitelkártya"]["shortfall"]


def test_cashflow_overdue_counts_today_and_shortfall_is_flagged(database):
    c = database.call
    c("schedule_save", {"schedule": {"name": "Nagy kiadás", "kind": "expense", "account_id": database.ids["cash"], "amount": 50000, "freq": "monthly", "interval_n": 1,
                                     "next_due": "2026-12-20", "lines": [{"amount": 50000}]}})
    flow = c("cashflow", {"days": 10})
    cash = next(a for a in flow["accounts"] if a["name"] == "Készpénz")
    # a dec. 20-i lejárt és a jan. 20-i alkalom: az első a mai napra esik
    assert cash["points"][0] == {"date": "2027-01-15", "balance": round(cash["balance"] - 50000, 2)}
    assert cash["moves"] == 2 and cash["end"] == round(cash["balance"] - 100000, 2)
    assert cash["shortfall"] and flow["shortfalls"] == ["Készpénz"] and cash["lowest_cause"] == "Nagy kiadás"


def test_cashflow_extra_items_and_ignored_schedules(database):
    c = database.call
    base = next(a for a in c("cashflow", {"days": 30})["accounts"] if a["name"] == "Folyószámla")
    extra = [
        {"date": "2027-01-25", "amount": 13000, "account_id": database.ids["bank"], "name": "Villany"},
        {"date": "2027-01-10", "amount": 12000, "account_id": database.ids["bank"], "name": "Lejárt gáz"},  # lejárt → ma
        {"date": "2027-01-20", "amount": 4490, "name": "Nincs számlához kötve"},
        {"date": "2027-06-01", "amount": 99999, "account_id": database.ids["bank"], "name": "Időszakon túl"},
    ]
    flow = c("cashflow", {"days": 30, "extra": extra})
    bank = next(a for a in flow["accounts"] if a["name"] == "Folyószámla")
    assert bank["end"] == round(base["end"] - 25000, 2) and flow["unassigned"] == 4490
    assert bank["points"][0]["balance"] == round(bank["balance"] - 12000, 2)
    # amit a Rezsikövető kezel, az nem számít kétszer
    c("ext_sync", {"snapshot": {"status": "ok", "missing": [], "homes": [{"entry_id": "h", "name": "Ház", "accounts": [
        {"sid": "n", "name": "Internet", "utility": "tavkozles", "category": "rezsi", "provider": "", "itemized": False, "items": [], "bills": [], "expected": []}]}]}})
    covered = next(a for a in c("cashflow", {"days": 30})["accounts"] if a["name"] == "Folyószámla")
    assert covered["end"] == round(base["end"] + 7990, 2)
    with pytest.raises(db.ValidationError):
        c("cashflow", {"extra": [{"date": "nem dátum", "amount": 5}]})


def test_cashflow_day_limits(database):
    assert database.call("cashflow", {"days": 0})["days"] == 1
    assert database.call("cashflow", {"days": 100000})["days"] == 730
