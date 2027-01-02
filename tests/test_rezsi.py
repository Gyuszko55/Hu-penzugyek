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


# ---------------------------------------------------------------- kétirányú kapcsolat


def paid(number, amount, day, **extra):
    return {**bill(number, "kifizetve", amount, "2027-01-18", day), **extra}


def coming(ident, amount, due="2027-01-20", name="", basis="atalany"):
    return {"id": ident, "name": name, "amount": amount, "due": due, "basis": basis}


def water(*bills, expected=()):
    return account("v", "Víz", "viz", provider="Vízmű", bills=bills, expected=expected)


def book(database, key, amount, day, mark=True, link="h1:v"):
    tx = database.call("tx_save", {"tx": {"kind": "expense", "date": day, "account_id": database.bank, "amount": amount, "partner_name": "Vízmű",
                                          "lines": [{"amount": amount, "category_id": database.cats["Rezsi"]}]}})["id"]
    database.call("ext_book", {"key": key, "tx_id": tx, "link_key": link, "mark": mark})
    return tx


def pending(database):
    return [(p["number"], p["day"], p["expected"]) for p in database.call("ext_pending")]


def send(database):
    for p in database.call("ext_pending"):
        database.call("ext_sent", {"key": p["key"], "day": p["day"]})


def set_date(database, tx, day):
    database.call("tx_save", {"tx": {**database.call("tx_get", {"id": tx}), "date": day}})


def test_booking_date_change_and_delete_are_sent_once(base):
    sync(base, water(bill("A", "nyitott", 8000, "2027-01-18")))
    tx = book(base, "h1:v:A", 8000, "2027-01-15")
    assert pending(base) == [("A", "2027-01-15", False)]
    sync(base, water(bill("A", "nyitott", 8000, "2027-01-18")))
    assert pending(base) == [("A", "2027-01-15", False)]                       # el nem küldött: megmarad
    send(base)
    sync(base, water(paid("A", 8000, "2027-01-15")))
    assert pending(base) == [] and base.call("ext_items")["items"] == []
    set_date(base, tx, "2027-01-14")
    assert pending(base) == [("A", "2027-01-14", False)]
    sync(base, water(paid("A", 8000, "2027-01-15")))                           # a még el nem küldött javítást nem írja felül
    assert base.call("tx_get", {"id": tx})["date"] == "2027-01-14"
    send(base)
    base.call("tx_delete", {"id": tx})
    assert pending(base) == [("A", None, False)]
    send(base)
    assert pending(base) == []
    # beszedésnél ott kifizetett marad: nem készül el újra magától
    sync(base, water(paid("A", 8000, "2027-01-15")))
    assert len(base.call("tx_list")) == 0 and [i["state"] for i in base.call("ext_items")["items"]] == ["paid"]


def test_unmarked_booking_is_not_sent(base):
    sync(base, water(bill("A", "nyitott", 8000, "2027-01-18")))
    tx = book(base, "h1:v:A", 8000, "2027-01-15", mark=False)
    sync(base, water(bill("A", "nyitott", 8000, "2027-01-18")))
    assert pending(base) == [] and base.call("ext_items")["notices"] == []
    base.call("tx_delete", {"id": tx})
    assert pending(base) == []


def test_date_and_withdrawal_from_the_other_side(base):
    sync(base, water(bill("A", "nyitott", 8000, "2027-01-18")))
    tx = book(base, "h1:v:A", 8000, "2027-01-15")
    send(base)
    sync(base, water(paid("A", 8000, "2027-01-13")))
    assert base.call("tx_get", {"id": tx})["date"] == "2027-01-13" and pending(base) == []
    assert base.call("audit_list")["items"][0]["source"] == "Rezsikövető"
    assert [k for k, _ in base.pop_events()][-1] == "transaction_updated"
    # visszavonás: a bizonylat megmarad, a döntés a felhasználóé
    sync(base, water(bill("A", "nyitott", 8000, "2027-01-18")))
    [notice] = base.call("ext_items")["notices"]
    assert (notice["kind"], notice["tx_id"]) == ("withdrawn", tx) and pending(base) == []
    base.call("ext_keep", {"key": notice["key"]})
    assert pending(base) == [("A", "2027-01-13", False)] and base.call("ext_items")["notices"] == []
    send(base)
    sync(base, water(paid("A", 8000, "2027-01-13")))
    sync(base, water(bill("A", "nyitott", 8000, "2027-01-18")))
    base.call("tx_delete", {"id": tx})
    sync(base, water(bill("A", "nyitott", 8000, "2027-01-18")))
    assert pending(base) == [] and [i["state"] for i in base.call("ext_items")["items"]] == ["open"]


def test_paid_bill_is_booked_automatically_once_the_account_is_known(base):
    sync(base, water(paid("A", 8000, "2027-01-10")))
    base._conn.execute("UPDATE settings SET value='2027-01-10' WHERE key='rezsi_link'")
    assert len(base.call("tx_list")) == 0                                  # bevezetéskor már várt: kézzel
    book(base, "h1:v:A", 8000, "2027-01-10")
    sync(base, water(paid("A", 8000, "2027-01-10"), paid("B", 9000, "2027-01-14")))
    sync(base, water(paid("A", 8000, "2027-01-10"), paid("B", 9000, "2027-01-14")))
    rows = base.call("tx_list")
    assert sorted((t["date"], t["amount"], t["partner_name"]) for t in rows) == [("2027-01-10", 8000, "Vízmű"), ("2027-01-14", 9000, "Vízmű")]
    assert pending(base) == [] and base.call("ext_items")["items"] == []
    # kikapcsolva, ismeretlen fióknál, vagy ha már van hasonló bizonylat: vár a felhasználóra
    base.call("setting_save", {"key": "rezsi_auto", "value": "0"})
    sync(base, water(paid("C", 7000, "2027-01-15")))
    assert len(base.call("tx_list")) == 2
    base.call("setting_save", {"key": "rezsi_auto", "value": ""})
    base.call("tx_save", {"tx": {"kind": "expense", "date": "2027-01-15", "account_id": base.bank, "amount": 7000, "partner_name": "Vízmű", "lines": [{"amount": 7000}]}})
    sync(base, water(paid("C", 7000, "2027-01-15")), account("g", "Gáz", "gaz", bills=[paid("G", 5000, "2027-01-15")]))
    assert len(base.call("tx_list")) == 3
    assert {i["number"]: bool(i["maybe"]) for i in base.call("ext_items")["items"]} == {"C": True, "G": False}


def test_expected_bill_paid_in_advance_then_arrives(base):
    sync(base, water(expected=[coming("V-2027-01", 8000)]))
    [item] = base.call("ext_items")["items"]
    assert (item["state"], item["basis"], item["key"], item["maybe"]) == ("expected", "atalany", "h1:v:V-2027-01", None)
    tx = book(base, item["key"], 8000, "2027-01-12")
    assert pending(base) == [("V-2027-01", "2027-01-12", True)] and base.call("ext_items")["items"] == []
    send(base)
    sync(base, water(paid("V-2027-01", 8000, "2027-01-12", expected=True)))
    assert pending(base) == [] and base.call("ext_items")["items"] == []
    # megjön a számla más összeggel: a könyvelés hozzá kerül, és a program szól
    sync(base, water(paid("SZ-1", 8200, "2027-01-12", was="V-2027-01")))
    info = base.call("ext_items")
    assert info["items"] == [] and base.call("ext_state")["booked"] == {"h1:v:SZ-1": tx} and pending(base) == []
    [notice] = info["notices"]
    assert (notice["kind"], notice["amount"], notice["bill_amount"], notice["number"]) == ("amount", 8000, 8200, "SZ-1")
    base.call("ext_keep", {"key": notice["key"]})
    assert base.call("ext_items")["notices"] == []


def test_advance_payment_marked_there_is_booked_and_withdrawal_asks(base):
    sync(base, water())
    base._conn.execute("UPDATE settings SET value='2027-01-10' WHERE key='rezsi_link'")
    base.call("ext_sync", {"snapshot": snapshot(water(bill("A", "nyitott", 1000, "2027-01-18")))})
    book(base, "h1:v:A", 1000, "2027-01-10")                                   # a fiók besorolása ismert lesz
    send(base)
    sync(base, water(paid("A", 1000, "2027-01-10"), paid("V-2027-01", 8000, "2027-01-12", expected=True)))
    assert len(base.call("tx_list")) == 2 and pending(base) == []
    sync(base, water(paid("A", 1000, "2027-01-10"), expected=[coming("V-2027-01", 8100)]))
    assert [n["kind"] for n in base.call("ext_items")["notices"]] == ["withdrawn"]
    sync(base, water(paid("A", 1000, "2027-01-10"), expected=[coming("V-2027-02", 8100)]))   # a becslés azonosítója is más lett
    assert [n["kind"] for n in base.call("ext_items")["notices"]] == ["withdrawn"]


def test_rejected_advance_payment_frees_the_transaction(base):
    sync(base, water(expected=[coming("V-2027-01", 8000)]))
    book(base, "h1:v:V-2027-01", 8000, "2027-01-15")
    sync(base, water(bill("SZ-1", "nyitott", 8000, "2027-01-18")))             # közben megjött, a jelölés már nem ért oda
    [p] = base.call("ext_pending")
    base.call("ext_sent", {"key": p["key"], "day": p["day"], "ok": False})
    sync(base, water(bill("SZ-1", "nyitott", 8000, "2027-01-18")))
    [item] = base.call("ext_items")["items"]
    assert item["number"] == "SZ-1" and item["maybe"]


def test_bills_paid_before_the_introduction_stay_manual(base):
    """Induláskor hiányos a Rezsikövető listája: a később előkerülő régi számla sem könyvelődik magától."""
    sync(base, water())
    base._conn.execute("UPDATE settings SET value='2027-01-10' WHERE key='rezsi_link'")
    sync(base, water(paid("A", 1000, "2027-01-12")))
    book(base, "h1:v:A", 1000, "2027-01-12")
    sync(base, water(paid("A", 1000, "2027-01-12"), paid("R", 5000, "2027-01-09"), paid("U", 6000, "2027-01-10")))
    assert [i["number"] for i in base.call("ext_items")["items"]] == ["R"] and len(base.call("tx_list")) == 2


def test_old_bookings_are_left_alone(base):
    """A kapcsolat bevezetése előtti könyvelés eltérő dátumát egyik oldal sem írja át."""
    tx = base.call("tx_save", {"tx": {"kind": "expense", "date": "2027-01-12", "account_id": base.bank, "amount": 8000, "lines": [{"amount": 8000}]}})["id"]
    base._conn.execute("INSERT INTO ext_booked (key, tx_id) VALUES ('h1:v:A', ?)", (tx,))
    for _ in range(2):
        sync(base, water(paid("A", 8000, "2027-01-10")))
    assert pending(base) == [] and base.call("tx_get", {"id": tx})["date"] == "2027-01-12"
    sync(base, water(paid("A", 8000, "2027-01-11")))                           # ami ezután változik, az már átjön
    assert base.call("tx_get", {"id": tx})["date"] == "2027-01-11"


def test_partial_data_at_startup_is_not_a_withdrawal(base):
    sync(base, water(expected=[coming("V-2027-01", 8000)]))
    book(base, "h1:v:V-2027-01", 8000, "2027-01-12")
    send(base)
    for accounts in ([water()], [], [account("g", "Gáz", "gaz", expected=[coming("V-2027-01", 100)])]):
        sync(base, *accounts)
        assert base.call("ext_items")["notices"] == [] and pending(base) == []
    sync(base, water(paid("V-2027-01", 8000, "2027-01-12", expected=True)))
    assert base.call("ext_items")["notices"] == [] and len(base.call("tx_list")) == 1
