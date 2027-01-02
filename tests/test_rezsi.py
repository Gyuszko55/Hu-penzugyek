"""Együttműködés a Rezsikövetővel: párosítás, kifizetett, de le nem könyvelt számlák, keretek. Kitalált adatokkal."""

from datetime import datetime

import pytest

from loader import db

NOW = datetime(2027, 1, 15, 9, 30)


@pytest.fixture
def base(tmp_path):
    database = db.Database(str(tmp_path / "p.db"), "HUF", now=lambda: NOW)
    database.open()
    c = database.call
    c("account_save", {"name": "Bank", "opening_balance": 500000})
    database.bank = c("bootstrap")["accounts"][0]["id"]
    for name in ("Rezsi", "Szórakozás"):
        c("master_save", {"table": "categories", "name": name})
    database.cats = {x["name"]: x["id"] for x in c("bootstrap")["categories"]}
    yield database
    database.close()


def bill(number, state, amount, due, paid_on=None):
    return {"number": number, "state": state, "amount": amount, "due": due, "paid_on": paid_on or due}


def account(sid, name, utility="", provider="", bills=(), expected=(), items=(), category="rezsi"):
    return {"sid": sid, "name": name, "utility": utility, "category": category, "provider": provider, "itemized": bool(items),
            "items": list(items), "bills": list(bills), "expected": list(expected)}


def snapshot(*accounts, entry="h1", missing=()):
    return {"status": "ok", "missing": list(missing), "homes": [{"entry_id": entry, "name": "Ház", "accounts": list(accounts)}]}


def sub(key, name, provider="", amount=1000):
    return {"key": key, "name": name, "provider": provider, "amount": amount}


def schedule(database, name, amount, category=None, partner=None, due="2027-01-20"):
    return database.call("schedule_save", {"schedule": {"kind": "expense", "name": name, "account_id": database.bank, "amount": amount, "freq": "monthly", "next_due": due,
                                                        "partner_name": partner or name, "lines": [{"amount": amount, "category_id": category}]}})["id"]


def sync(database, *accounts, **kwargs):
    return database.call("ext_sync", {"snapshot": snapshot(*accounts, **kwargs)})


def covered(database):
    return {s["name"]: s["ext_name"] for s in database.call("schedule_list") if s["ext_covered"]}


def test_provider_name_matches_and_unrelated_schedule_stays(base):
    schedule(base, "Kékvíz", 16000)
    schedule(base, "Biztosítás", 5000)
    sync(base, account("v", "Víz", "viz", provider="KÉKVÍZ"), account("e", "Előfizetések, biztosítás", "elofizetes", items=[sub("a", "Zene")]))
    # a szolgáltató neve is azonosít; az előfizetéses fiók gyűjtőneve viszont nem jelent egyezést
    assert covered(base) == {"Kékvíz": "Víz"}


def test_two_products_of_one_provider_pair_by_amount(base):
    a, b = schedule(base, "Kamion biztosító – teljes körű", 30000, partner="Kamion biztosító"), schedule(base, "Kamion biztosító – alap", 43000, partner="Kamion biztosító")
    sync(base, account("e", "Díjak", "elofizetes", items=[sub("1", "Casco", "Kamion biztosító", 31000), sub("2", "KGFB", "Kamion biztosító", 43000)]))
    names = {s["id"]: s["ext_name"] for s in base.call("schedule_list")}
    assert names[a] == "Casco" and names[b] == "KGFB"


def test_automatically_paid_bill_waits_for_booking(base):
    sid = schedule(base, "Zene", 2000, base.cats["Szórakozás"])
    items = [sub("z", "Zene", "Zene Kft.", 2000)]
    sync(base, account("e", "Díjak", "elofizetes", items=items, bills=[bill("T-z-2027-01", "nyitott", 2000, "2027-01-16")]))
    assert base.call("summary")["due_count"] == 0                            # holnap esedékes
    sync(base, account("e", "Díjak", "elofizetes", items=items, bills=[bill("T-z-2026-12", "kifizetve", 2000, "2026-12-16"), bill("T-z-2027-01", "kifizetve", 2000, "2027-01-15")]))
    rows = base.call("ext_items")["items"]
    assert [(r["number"], r["state"], r["account_id"], r["category_id"]) for r in rows] == [("T-z-2027-01", "paid", base.bank, base.cats["Szórakozás"])]   # a múlt havi nem
    assert base.call("summary")["due_count"] == 1 and sid
    tx = base.call("tx_save", {"tx": {"kind": "expense", "date": "2027-01-15", "account_id": base.bank, "amount": 2000, "lines": [{"amount": 2000}]}})["id"]
    base.call("ext_book", {"key": rows[0]["key"], "tx_id": tx, "link_key": rows[0]["link_key"]})
    assert base.call("ext_items")["items"] == [] and base.call("summary")["due_count"] == 0
    base.call("tx_delete", {"id": tx})
    assert len(base.call("ext_items")["items"]) == 1                          # a törölt bizonylat számlája újra megjelenik


def test_start_day_setting_and_skip(base):
    acc = account("g", "Gáz", "gaz", bills=[bill("G1", "kifizetve", 9000, "2026-12-20"), bill("G2", "kifizetve", 9500, "2027-01-10")])
    sync(base, acc)
    key = base.call("ext_items")["items"][0]["key"]
    assert key.endswith("G2") and base.call("ext_items")["since"] == "2027-01-01"
    base.call("setting_save", {"key": "rezsi_from", "value": "2026-12-15"})
    assert len(base.call("ext_items")["items"]) == 2
    sync(base, acc)
    assert base.call("ext_items")["since"] == "2026-12-15"                    # a beállítást a frissítés nem írja felül
    base.call("ext_skip", {"key": key})
    assert base.call("ext_items")["skipped"] == 1 and len(base.call("ext_items")["items"]) == 1
    base.call("ext_skip_clear")
    assert len(base.call("ext_items")["items"]) == 2
    with pytest.raises(db.ValidationError):
        base.call("setting_save", {"key": "rezsi_from", "value": "nem nap"})


def test_existing_transaction_is_offered_not_linked(base):
    def tx(partner, amount, day):
        return base.call("tx_save", {"tx": {"kind": "expense", "date": day, "account_id": base.bank, "amount": amount, "partner_name": partner, "lines": [{"amount": amount}]}})["id"]

    tx("Bolt", 9500, "2027-01-10")
    tx("Gázmű", 9500, "2026-12-01")
    good = tx("Gázmű", 9510, "2027-01-11")
    sync(base, account("g", "Gáz", "gaz", provider="Gázmű", bills=[bill("G2", "kifizetve", 9500, "2027-01-10")]))
    item = base.call("ext_items")["items"][0]
    assert item["maybe"] == {"tx_id": good, "date": "2027-01-11", "amount": 9510.0} and base.call("ext_state")["booked"] == {}


def test_budget_counts_unbooked_bills_once_and_without_daily_pace(base):
    cat = base.cats["Rezsi"]
    schedule(base, "Áram", 15000, cat)
    base.call("budget_save", {"budget": {"name": "Rezsi", "amount": 60000, "category_ids": [cat]}})
    planned = lambda: base.call("budget_list")[0]  # noqa: E731
    assert planned()["planned"] == 15000
    acc = account("a", "Villany", "villany", bills=[bill("A1", "nyitott", 14000, "2027-01-20")], expected=[{"name": "", "due": "2027-02-20", "amount": 14000}])
    sync(base, acc)
    assert planned()["planned"] == 14000 and planned()["projected"] == 14000   # a számla az ütemezés helyett, a februári nem
    tx = base.call("tx_save", {"tx": {"kind": "expense", "date": "2027-01-15", "account_id": base.bank, "amount": 14000, "partner_name": "Más", "lines": [{"amount": 14000, "category_id": cat}]}})["id"]
    base.call("ext_book", {"key": "h1:a:A1", "tx_id": tx})
    # lekönyvelve: egyszeri számla, nem szorozzuk fel a hónap hátralévő napjaira
    assert (planned()["spent"], planned()["planned"], planned()["projected"]) == (14000, 0, 14000)


def test_forced_schedule_is_not_counted_twice(base):
    sid = schedule(base, "Áram", 15000, base.cats["Rezsi"], due="2027-01-10")
    sync(base, account("a", "Villany", "villany", bills=[bill("A1", "nyitott", 14000, "2027-01-10")]))
    assert base.call("summary")["due_count"] == 1
    base.call("schedule_ext_force", {"id": sid, "force": True})
    data = base.call("summary")
    assert len(data["due"]) == 1 and data["ext_due"] == [] and base.call("ext_items")["items"][0]["forced"]


def test_unavailable_keeps_state_absent_clears(base):
    schedule(base, "Áram", 15000)
    acc = account("a", "Villany", "villany")
    sync(base, acc)
    assert sync(base, acc) == {"changed": 0}
    base.call("ext_sync", {"snapshot": {"status": "unavailable", "error": "indul"}})
    sync(base, entry="h2", missing=["h1"])                                       # „Mind”, de az egyik háztartás még nem töltődött be
    assert covered(base) == {"Áram": "Villany"}
    base.call("setting_save", {"key": "rezsi_home", "value": "h1"})
    sync(base, entry="h2", missing=["h1"])
    assert covered(base) == {"Áram": "Villany"}
    base.call("ext_sync", {"snapshot": {"status": "absent"}})
    assert covered(base) == {} and not base.call("ext_items")["present"]


def test_foreign_currency_schedule_account_is_not_suggested(base):
    base.call("account_save", {"name": "Euró", "currency": "EUR"})
    eur = next(a["id"] for a in base.call("bootstrap")["accounts"] if a["name"] == "Euró")
    base.call("schedule_save", {"schedule": {"kind": "expense", "name": "Felhő", "account_id": eur, "amount": 75, "freq": "yearly", "next_due": "2027-01-06",
                                             "lines": [{"amount": 75, "category_id": base.cats["Rezsi"]}]}})
    sync(base, account("e", "Díjak", "elofizetes", items=[sub("f", "Felhő", amount=27000)], bills=[bill("T-f-2027-01", "nyitott", 27000, "2027-01-20")]))
    row = base.call("ext_items")["items"][0]
    assert row["account_id"] is None and row["category_id"] == base.cats["Rezsi"]


def test_own_name_beats_provider_and_force_hits_only_its_item(base):
    sid = schedule(base, "Bizt – CASCO", 30000, partner="Bizt", due="2027-01-10")
    schedule(base, "Bizt – alap", 43000, partner="Bizt", due="2027-06-10")
    items = [sub("1", "Casco", "Bizt Zrt. ügynök", 34000), sub("2", "KGFB", "Bizt", 30000)]
    sync(base, account("e", "Díjak", "elofizetes", items=items, bills=[bill("T-1-2027-01", "nyitott", 34000, "2027-01-10"), bill("T-2-2027-01", "nyitott", 43000, "2027-01-10")]))
    assert covered(base)["Bizt – CASCO"] == "Casco"
    base.call("schedule_ext_force", {"id": sid, "force": True})
    assert {i["name"]: i["forced"] for i in base.call("ext_items")["items"]} == {"Casco": True, "KGFB": False}


def test_later_bills_are_listed_and_reach_the_cashflow(base):
    """Ma 2027-01-15: a 30 napon túl fizetendő, előre kiszámolt számla is megjelenik, külön jelölve."""
    schedule(base, "Áram", 15000, base.cats["Rezsi"])
    sync(base, account("a", "Villany", "villany", bills=[bill("A1", "nyitott", 14000, "2027-01-20"), bill("A0", "kifizetve", 13000, "2027-01-04")],
                       expected=[{"name": "", "due": "2027-02-14", "amount": 9000}, {"name": "", "due": "2027-02-15", "amount": 8000},
                                 {"name": "", "due": "2027-03-10", "amount": 0}]))
    items = base.call("ext_items")["items"]
    assert [(i["due"], i["state"], i["later"]) for i in items] == [
        ("2027-01-04", "paid", False), ("2027-01-20", "open", False), ("2027-02-14", "expected", False), ("2027-02-15", "expected", True)]
    extra = [{"date": i["due"], "amount": i["amount"], "name": i["name"], "account_id": i["account_id"]} for i in items if i["later"]]
    before, after = (next(a for a in base.call("cashflow", {"days": 90, "extra": e})["accounts"] if a["id"] == base.bank)["end"] for e in ([], extra))
    assert before - after == 8000
    assert base.call("summary")["ext_due"] and all(i["state"] != "expected" for i in base.call("summary")["ext_due"])
