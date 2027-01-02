"""A pénzügyi „ma" a kapott óra szerint értendő, nem a rendszeróra szerint."""

from datetime import date, datetime, timedelta, timezone

from loader import dates, db


def test_clock_uses_given_time():
    clock = dates.fixed_clock(datetime(2027, 1, 1, 0, 30, tzinfo=timezone(timedelta(hours=1))))
    assert clock.today() == date(2027, 1, 1)
    assert clock.hhmm() == "00:30"
    assert clock.stamp() == "2027-01-01T00:30:00"


def test_database_day_follows_home_assistant_timezone(tmp_path):
    # Budapesten már január 1. 00:30 van, miközben UTC szerint még december 31. 23:30.
    budapest = timezone(timedelta(hours=1))
    moment = datetime(2026, 12, 31, 23, 30, tzinfo=timezone.utc).astimezone(budapest)
    database = db.Database(str(tmp_path / "t.db"), "HUF", now=lambda: moment)
    database.open()
    account = database.call("account_save", {"name": "Kassza"})["id"]
    tx = database.call("quick_add", {"account": "Kassza", "amount": 100})
    row = database.call("tx_get", {"id": tx["id"]})
    assert row["date"] == "2027-01-01" and row["time"] == "00:30"
    assert database.call("bootstrap")["summary"]["today"] == "2027-01-01"
    assert database.call("account_history", {"account_id": account})["points"][-1]["date"] == "2027-01-01"
    database.close()


def test_account_history_can_end_in_the_past(tmp_path):
    d = db.Database(str(tmp_path / "h.db"), "HUF", now=lambda: datetime(2027, 1, 15, 9, 0))
    d.open()
    d.call("account_save", {"name": "Bank", "opening_balance": 1000})
    acc = d.call("bootstrap")["accounts"][0]["id"]
    for day, amount in (("2026-11-10", 100), ("2026-12-10", 200), ("2027-01-10", 300)):
        d.call("tx_save", {"tx": {"kind": "expense", "date": day, "account_id": acc, "amount": amount, "lines": [{"amount": amount}]}})
    points = lambda **k: [(p["date"], p["balance"]) for p in d.call("account_history", {"account_id": acc, **k})["points"]]  # noqa: E731
    assert points(date_from="2026-12-01", date_to="2026-12-31") == [("2026-11-30", 900), ("2026-12-10", 700), ("2026-12-31", 700)]
    assert points(date_from="2027-01-01", date_to="2027-01-31")[-1] == ("2027-01-15", 400)     # a jövőbe nem rajzol
    assert points(date_from="2026-12-01")[-1] == ("2027-01-15", 400)
    d.close()
