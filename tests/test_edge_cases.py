"""Éles esetek, ahol egy hiba észrevétlen elcsúszást okozna: hónapvégi ismétlődés, devizás megosztás."""

from datetime import date

import pytest

import sample
from loader import db, money


@pytest.fixture
def database(tmp_path):
    d = db.Database(str(tmp_path / "hu_penzugyek.db"), "HUF", now=lambda: sample.NOW)
    d.open()
    d.ids = sample.build(d)
    yield d
    d.close()


def _schedule(database, start, freq="monthly"):
    sid = database.call("schedule_save", {"schedule": {"name": f"Teszt {start}", "kind": "expense", "account_id": database.ids["bank"], "amount": 1000,
                                                       "freq": freq, "next_due": start, "lines": [{"amount": 1000}]}})["id"]
    return sid


def _due(database, sid):
    return next(s for s in database.call("schedule_list") if s["id"] == sid)["next_due"]


def test_monthly_on_the_31st_uses_month_end_and_returns_to_the_31st(database):
    sid = _schedule(database, "2027-01-31")
    seen = []
    for _ in range(5):
        database.call("schedule_confirm", {"id": sid, "date": _due(database, sid)})
        seen.append(_due(database, sid))
    # február 28., utána nem ragad a 28-án: március 31., április 30. …
    assert seen == ["2027-02-28", "2027-03-31", "2027-04-30", "2027-05-31", "2027-06-30"]


def test_leap_year_february_and_yearly_on_feb_29(database):
    monthly = _schedule(database, "2028-01-30")
    database.call("schedule_confirm", {"id": monthly, "date": "2028-01-30"})
    assert _due(database, monthly) == "2028-02-29"                # szökőév
    database.call("schedule_confirm", {"id": monthly, "date": "2028-02-29"})
    assert _due(database, monthly) == "2028-03-30"
    yearly = _schedule(database, "2028-02-29", freq="yearly")
    database.call("schedule_confirm", {"id": yearly, "date": "2028-02-29"})
    assert _due(database, yearly) == "2029-02-28"


def test_confirming_counts_once_and_only_when_confirmed(database):
    c, bank = database.call, database.ids["bank"]
    balance = lambda: next(a["balance"] for a in c("bootstrap")["accounts"] if a["id"] == bank)  # noqa: E731
    before = balance()
    sid = _schedule(database, "2027-01-31")
    assert balance() == before                                     # az ütemezés önmagában nem számít
    c("schedule_confirm", {"id": sid, "date": "2027-01-31"})
    assert balance() == round(before - 1000, 2)


def test_split_foreign_entry_loses_nothing_to_rounding(database):
    """Háromfelé osztott eurós bizonylat: a sorok összege pontos, és átváltva sem tűnik el forint."""
    c, ids = database.call, database.ids
    parts = [m / 100 for m in money.split_evenly(10000, 3)]        # 33,34 + 33,33 + 33,33 = 100,00 €
    assert parts == [33.34, 33.33, 33.33]
    tx = c("tx_save", {"tx": {"kind": "expense", "date": "2027-01-10", "account_id": ids["eur"], "amount": 100, "partner_name": "Háromfelé",
                              "lines": [{"category_id": cat, "amount": part} for cat, part in zip((ids["food"], ids["fuel"], ids["fun"]), parts)]}})["id"]
    assert sum(money.to_minor(line["amount"]) for line in c("tx_get", {"id": tx})["lines"]) == 10000
    with pytest.raises(db.ValidationError):                        # 1 centtel eltérő felosztás nem menthető
        c("tx_save", {"tx": {"kind": "expense", "date": "2027-01-10", "account_id": ids["eur"], "amount": 100,
                             "lines": [{"category_id": ids["food"], "amount": 33.33}, {"category_id": ids["fuel"], "amount": 33.33}, {"category_id": ids["fun"], "amount": 33.33}]}})
    day = {"date_from": "2027-01-10", "date_to": "2027-01-10", "currency": "ALL"}
    by_partner = next(r["total"] for r in c("report", {"group_by": "partner", **day})["rows"] if r["name"] == "Háromfelé")
    rate = next(r["rate"] for r in c("rate_list") if r["currency"] == "EUR" and r["date"] <= "2027-01-10")   # a legutóbbi korábbi
    assert by_partner == round(100 * rate, 2)
    by_category = c("report", {"group_by": "category_top", **day})["rows"]
    assert len(by_category) == 3
    # a kategóriánkénti részek összege legfeljebb soronként fél fillérrel térhet el az egésztől
    assert abs(round(sum(r["total"] for r in by_category), 2) - by_partner) <= 0.02
    assert c("report", {"group_by": "account", **day})["total"] == by_partner


def test_foreign_payment_three_way_amounts_are_consistent(database):
    """Forintszámláról euróban fizetve: az eredeti összeg és a terhelés megmarad, az árfolyam a kettőből jön."""
    c, ids = database.call, database.ids
    tx = c("tx_save", {"tx": {"kind": "expense", "date": "2027-01-12", "account_id": ids["bank"], "amount": 11400, "orig_currency": "EUR", "orig_amount": 31.45,
                              "partner_name": "Külföldi bolt", "lines": [{"category_id": ids["fun"], "amount": 11400}]}})["id"]
    got = c("tx_get", {"id": tx})
    assert (got["amount"], got["orig_currency"], got["orig_amount"]) == (11400.0, "EUR", 31.45)
    rate = next(r["rate"] for r in c("rate_list") if r["currency"] == "EUR" and r["date"] == "2027-01-12")
    assert abs(rate * 31.45 - 11400) < 0.5                         # a rögzített napi árfolyam visszaadja a terhelést
    assert c("health")["ok"]
