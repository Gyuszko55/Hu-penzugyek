"""Havi körkép: a hónap mérlege, a szokásostól való eltérés, színek. Kitalált adatokkal."""

from datetime import datetime

import pytest

from loader import db


@pytest.fixture
def base(tmp_path):
    clock = {"now": datetime(2027, 1, 15, 9, 0)}
    d = db.Database(str(tmp_path / "p.db"), "HUF", now=lambda: clock["now"])
    d.open()
    c = d.call
    d.clock = clock
    for name, cur in (("Bank", "HUF"), ("Euró", "EUR")):
        c("account_save", {"name": name, "currency": cur, "opening_balance": 0})
    d.acc = {a["name"]: a["id"] for a in c("bootstrap")["accounts"]}
    for name in ("Élelmiszer", "Saját kategória", "Fizetés"):
        c("master_save", {"table": "categories", "name": name})
    d.cat = {x["name"]: x["id"] for x in c("bootstrap")["categories"]}
    c("master_save", {"table": "categories", "name": "Pékáru", "parent_id": d.cat["Élelmiszer"]})
    d.cat["Pékáru"] = next(x["id"] for x in c("bootstrap")["categories"] if x["name"].endswith("Pékáru"))

    def tx(day, amount, cat, kind="expense", account="Bank"):
        c("tx_save", {"tx": {"kind": kind, "date": day, "account_id": d.acc[account], "amount": amount,
                             "lines": [{"amount": amount, "category_id": d.cat[cat]}]}})

    d.tx = tx
    yield d
    d.close()


def fill(base):
    for month, food in (("09", 10000), ("10", 30000), ("11", 20000), ("12", 50000)):
        base.tx(f"2026-{month}-05", food, "Pékáru")
        base.tx(f"2026-{month}-01", 40000, "Fizetés", "income")
    base.tx("2026-11-09", 7000, "Saját kategória")


def test_balance_and_difference_from_usual(base):
    fill(base)
    r = base.call("month_review", {"month": "2026-12"})
    assert (r["income"], r["expense"], r["balance"], r["partial"]) == (40000, 50000, -10000, False)
    assert [m["month"] for m in r["months"]] == ["2026-09", "2026-10", "2026-11", "2026-12", "2027-01"]
    food = r["changes"][0]
    assert (food["name"], food["total"], food["usual"], food["diff"]) == ("Élelmiszer", 50000, 20000, 30000)
    assert len(r["changes"]) == 1                                    # a saját kategória szokásosan 0, most is 0
    assert r["rows"][0]["children"] == [{"id": base.cat["Pékáru"], "name": "Pékáru", "total": 50000}]
    assert r["sources"][0]["name"] == "Fizetés" and r["usual_months"] == 3


def test_needs_two_earlier_months(base):
    fill(base)
    assert base.call("month_review", {"month": "2026-10"})["changes"] == []
    assert base.call("month_review", {"month": "2026-11"})["changes"]


def test_default_month_and_limits(base):
    assert base.call("month_review")["month"] == "2027-01" and base.call("month_review")["rows"] == []
    fill(base)
    assert base.call("month_review")["month"] == "2027-01" and base.call("month_review")["partial"]
    base.clock["now"] = datetime(2027, 1, 3, 9, 0)
    assert base.call("month_review")["month"] == "2026-12"           # a hónap elején még az előző
    assert base.call("month_review", {"month": "2020-01"})["month"] == "2026-09"
    assert base.call("month_review", {"month": "2030-01"})["month"] == "2027-01"
    with pytest.raises(db.ValidationError):
        base.call("month_review", {"month": "nem hónap"})


def test_colors_do_not_change_between_months(base):
    fill(base)
    nov, dec = ({x["name"]: x["color"] for x in base.call("month_review", {"month": m})["rows"]} for m in ("2026-11", "2026-12"))
    assert nov == {"Élelmiszer": 1, "Saját kategória": 2} and dec == {"Élelmiszer": 1}


def test_foreign_currency_is_converted_like_in_the_other_reports(base):
    fill(base)
    base.call("rate_save", {"currency": "EUR", "date": "2026-01-01", "rate": 400})
    base.tx("2026-12-10", 10, "Pékáru", account="Euró")
    r = base.call("month_review", {"month": "2026-12", "currency": "ALL"})
    other = base.call("report", {"group_by": "category_top", "date_from": "2026-12-01", "date_to": "2026-12-31", "currency": "ALL"})
    assert r["expense"] == other["total"] == 54000 and r["converted"]
    assert sum(x["total"] for x in r["rows"]) == r["expense"]
    assert base.call("month_review", {"month": "2026-12"})["expense"] == 50000


def test_old_month_moves_the_chart_window(base):
    fill(base)
    base.tx("2025-03-05", 100, "Pékáru")
    r = base.call("month_review", {"month": "2025-10"})
    assert [r["months"][0]["month"], r["months"][-1]["month"]] == ["2025-05", "2025-10"]
    r = base.call("month_review", {"month": "2025-03"})
    assert [r["months"][0]["month"], r["months"][-1]["month"]] == ["2025-03", "2025-08"]
