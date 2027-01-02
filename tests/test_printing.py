"""Pénztárkönyv és naplófőkönyv: egyenlegek, Tartozik = Követel, oszlopok. Kitalált adatokkal."""

import pytest

from loader import db

DEC = {"date_from": "2026-12-01", "date_to": "2026-12-31"}


@pytest.fixture
def base(tmp_path):
    d = db.Database(str(tmp_path / "p.db"), "HUF")
    d.open()
    c = d.call
    for name, cur, start in (("Bank", "HUF", 1000), ("Kassza", "HUF", 0), ("Euró", "EUR", 10)):
        c("account_save", {"name": name, "currency": cur, "opening_balance": start})
    d.acc = {a["name"]: a["id"] for a in c("bootstrap")["accounts"]}
    d.cat = {}

    def cat(name):
        if name and name not in d.cat:
            c("master_save", {"table": "categories", "name": name})
            d.cat.update({x["name"]: x["id"] for x in c("bootstrap")["categories"]})
        return d.cat.get(name)

    def tx(day, kind, account, *lines, **extra):
        c("tx_save", {"tx": {"kind": kind, "date": day, "account_id": d.acc[account], "amount": sum(a for a, _ in lines),
                             "lines": [{"amount": a, "category_id": cat(n)} for a, n in lines], **extra}})

    d.tx = tx
    yield d
    d.close()


def move(base, day, source, target, amount, got=None):
    base.call("tx_save", {"tx": {"kind": "transfer", "date": day, "account_id": base.acc[source],
                                 "to_account_id": base.acc[target], "amount": amount, "to_amount": got}})


def fill(base):
    base.call("rate_save", {"currency": "EUR", "date": "2026-11-01", "rate": 400})
    base.call("rate_save", {"currency": "EUR", "date": "2026-12-20", "rate": 410})
    base.tx("2026-11-20", "expense", "Bank", (100, "Étel"))
    base.tx("2026-12-01", "income", "Bank", (5000, "Fizetés"))
    base.tx("2026-12-05", "expense", "Bank", (300, "Étel"), (200, "Ruha"), note="akció")
    move(base, "2026-12-06", "Bank", "Kassza", 1500)
    base.tx("2026-12-10", "expense", "Euró", (2.5, "Étel"))
    base.tx("2026-12-31", "expense", "Kassza", (50, None))
    base.tx("2027-01-01", "expense", "Bank", (999, "Étel"))


def test_cashbook_running_balance(base):
    fill(base)
    r = base.call("print_cashbook", {"account_id": base.acc["Bank"], **DEC})
    assert (r["opening"], r["income"], r["expense"], r["closing"]) == (900, 5000, 2000, 3900)
    assert [(x["delta"], x["balance"]) for x in r["rows"]] == [(5000, 5900), (-500, 5400), (-1500, 3900)]
    assert r["rows"][1]["text"] == "Étel, Ruha – akció" and r["rows"][2]["text"] == "Átvezetés: Bank → Kassza"
    other = base.call("print_cashbook", {"account_id": base.acc["Kassza"], **DEC})
    assert [x["delta"] for x in other["rows"]] == [1500, -50] and other["closing"] == 1450
    with pytest.raises(db.ValidationError):
        base.call("print_cashbook", {"account_id": 999, **DEC})


def test_journal_balances_and_matches_report(base):
    fill(base)
    r = base.call("print_journal", DEC)
    assert sorted(r["accounts"]) == ["Bank", "Euró", "Kassza"] and r["foreign"] and not r["missing_rates"]
    for row in r["rows"]:
        debit = sum(v for k, v in row["cells"].items() if k[-1] == "T" or k[0] == "c")
        assert debit == sum(v for k, v in row["cells"].items() if k[-1] == "K" or k == "i")
    assert r["debit"] == r["credit"]
    assert r["totals"]["i"] == 5000
    spent = sum(v for k, v in r["totals"].items() if k[0] == "c")
    assert spent == 1550 == sum(x["total"] for x in base.call("report", {"group_by": "category_top", "currency": "ALL", **DEC})["rows"])
    eur = r["accounts"].index("Euró")
    assert (r["opening"][eur], r["closing"][eur], r["diff"][eur]) == (4000, 3075, 75)     # 10 × 400, 7,5 × 410
    assert r["rows"][-1]["other"] == ["kategória nélkül"] and r["categories"][-1] == "Egyéb"


def test_journal_groups_the_smaller_ones(base):
    fill(base)
    for n in range(4):
        base.call("account_save", {"name": f"Kis {n}", "currency": "HUF", "opening_balance": 10})
    for n in range(8):
        base.tx("2026-12-11", "expense", "Bank", (1000 + n, f"Kategória {n}"))
    r = base.call("print_journal", DEC)
    assert len(r["accounts"]) == 5 and r["accounts"][0] == "Bank" and r["accounts"][-1] == "Egyéb számlák"
    assert len(r["categories"]) == 7 and r["categories"][-1] == "Egyéb" and r["debit"] == r["credit"]
    assert r["rows"][-2]["other"] == [] and any(x["other"] == ["Ruha"] for x in r["rows"])


def test_journal_currency_transfer_and_missing_rate(base):
    move(base, "2026-12-03", "Bank", "Euró", 800, 2)
    base.tx("2026-12-04", "expense", "Euró", (1, "Étel"))
    r = base.call("print_journal", DEC)
    assert len(r["rows"]) == 1 and r["missing_rates"] == ["EUR"]     # az átvezetés forint oldala ismert, a kiadásé nem
    assert r["debit"] == r["credit"] == 800
    base.call("rate_save", {"currency": "EUR", "date": "2026-12-01", "rate": 400})
    assert len(base.call("print_journal", DEC)["rows"]) == 2
