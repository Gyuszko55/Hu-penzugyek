"""Vagyon: eszközök, kötelezettségek, értékelések és a nettó vagyon alakulása."""

import pytest

import sample
from loader import db


@pytest.fixture
def database(tmp_path):
    d = db.Database(str(tmp_path / "w.db"), "HUF", now=lambda: sample.NOW)  # 2027-01-15
    d.open()
    d.ids = sample.build(d)
    yield d
    d.close()


def _accounts_total(d):
    boot = d.call("bootstrap")
    return boot["summary"]["total_all"]


def test_without_items_net_worth_equals_account_total(database):
    net = database.call("net_worth", {"months": 3})
    assert net["assets"] == 0 and net["liabilities"] == 0
    assert net["net"] == net["accounts"] == pytest.approx(_accounts_total(database), abs=0.01)
    assert net["missing_rates"] == [] and net["currency"] == "HUF"
    assert [p["date"] for p in net["history"]] == ["2026-11-30", "2026-12-31", "2027-01-15"]
    assert net["history"][-1]["net"] == net["net"]
    assert database.call("bootstrap")["summary"]["net_worth"] == net["net"]


def test_assets_and_liabilities(database):
    c = database.call
    base = c("net_worth")["net"]
    house = c("wealth_save", {"item": {"name": "Lakás", "side": "asset", "kind": "real_estate", "value": 45000000, "value_date": "2026-06-01"}})["id"]
    car = c("wealth_save", {"item": {"name": "Autó", "side": "asset", "kind": "vehicle", "value": "4 000 000", "value_date": "2026-06-01"}})["id"]
    loan = c("wealth_save", {"item": {"name": "Lakáshitel", "side": "liability", "kind": "mortgage", "value": 12500000.5, "value_date": "2026-06-01"}})["id"]
    net = c("net_worth")
    assert net["assets"] == 49000000 and net["liabilities"] == 12500000.5
    assert net["net"] == pytest.approx(base + 49000000 - 12500000.5, abs=0.01)
    assert c("bootstrap")["summary"]["net_worth"] == net["net"]

    # az érték változása nem bevétel és nem kiadás: a számlák és a havi összesítők nem mozdulnak
    before = c("bootstrap")["summary"]
    c("wealth_value_save", {"item_id": car, "value": 3600000, "date": "2026-12-31"})
    c("wealth_value_save", {"item_id": loan, "value": 11900000, "date": "2026-12-31"})
    after = c("bootstrap")["summary"]
    assert {k: after[k] for k in ("totals", "month_income", "month_expense", "total_all")} == {k: before[k] for k in ("totals", "month_income", "month_expense", "total_all")}
    net2 = c("net_worth")
    assert net2["assets"] == 48600000 and net2["liabilities"] == 11900000
    items = {i["name"]: i for i in c("wealth_list")}
    assert items["Autó"]["value"] == 3600000 and items["Autó"]["previous"] == 4000000 and items["Autó"]["change"] == -400000 and items["Autó"]["value_date"] == "2026-12-31"
    assert items["Lakás"]["change"] is None and len(items["Lakás"]["history"]) == 1 and items["Lakáshitel"]["side"] == "liability"
    assert house and [i["name"] for i in c("wealth_list")] == ["Autó", "Lakás", "Lakáshitel"]


def test_history_uses_the_valuation_known_at_each_month_end(database):
    c = database.call
    car = c("wealth_save", {"item": {"name": "Autó", "side": "asset", "kind": "vehicle", "value": 4000000, "value_date": "2026-11-10"}})["id"]
    c("wealth_value_save", {"item_id": car, "value": 3600000, "date": "2026-12-31"})
    h = {p["date"]: p for p in c("net_worth", {"months": 4})["history"]}
    assert list(h) == ["2026-10-31", "2026-11-30", "2026-12-31", "2027-01-15"]
    assert h["2026-10-31"]["assets"] == 0          # ekkor még nem volt értékelve
    assert h["2026-11-30"]["assets"] == 4000000
    assert h["2026-12-31"]["assets"] == 3600000 and h["2027-01-15"]["assets"] == 3600000
    # a számlák múltbeli értéke az akkori egyenleg: az októberi kisebb a mainál (azóta több fizetés érkezett)
    assert h["2026-10-31"]["accounts"] != h["2027-01-15"]["accounts"]
    assert c("net_worth", {"months": 4})["change"] == round(h["2027-01-15"]["net"] - h["2026-10-31"]["net"], 2)


def test_foreign_currency_item_and_missing_rate(database):
    c = database.call
    c("wealth_save", {"item": {"name": "Euró befektetés", "side": "asset", "kind": "investment", "currency": "eur", "value": 1000, "value_date": "2026-10-15"}})
    h = {p["date"]: p for p in c("net_worth", {"months": 4})["history"]}
    assert h["2026-10-31"]["assets"] == 392400.0     # okt. 1-jei árfolyam: 392,40
    assert h["2026-11-30"]["assets"] == 386250.0     # nov. 15-i: 386,25
    assert h["2027-01-15"]["assets"] == 362480.13    # a dec. 29-i devizás fizetésből keletkezett árfolyam: 362,48013
    c("wealth_save", {"item": {"name": "Dollár", "side": "asset", "kind": "investment", "currency": "USD", "value": 500}})
    net = c("net_worth")
    assert net["missing_rates"] == ["USD"] and net["assets"] == 362480.13  # az árfolyam nélküli tétel nem számít bele
    assert c("bootstrap")["summary"]["net_worth"] is None                  # a szenzor ilyenkor nem mutat félrevezető számot


def test_same_day_valuation_overwrites_and_last_one_stays(database):
    c = database.call
    item = c("wealth_save", {"item": {"name": "Festmény", "side": "asset", "kind": "valuable", "value": 100000}})["id"]
    c("wealth_value_save", {"item_id": item, "value": 120000})
    row = next(i for i in c("wealth_list") if i["id"] == item)
    assert row["value"] == 120000 and len(row["history"]) == 1 and row["value_date"] == "2027-01-15"
    with pytest.raises(db.ValidationError, match="utolsó értékelés"):
        c("wealth_value_delete", {"id": row["history"][0]["id"]})
    c("wealth_value_save", {"item_id": item, "value": 90000, "date": "2026-01-01"})
    row = next(i for i in c("wealth_list") if i["id"] == item)
    c("wealth_value_delete", {"id": row["history"][1]["id"]})
    assert next(i for i in c("wealth_list") if i["id"] == item)["previous"] is None


def test_edit_archive_delete_and_validation(database):
    c = database.call
    item = c("wealth_save", {"item": {"name": "Telek", "side": "asset", "kind": "real_estate", "value": 8000000}})["id"]
    c("wealth_save", {"item": {"id": item, "name": "Telek (Hernád)", "side": "asset", "kind": "real_estate", "note": "zártkert"}})  # érték nélkül: csak átnevezés
    row = next(i for i in c("wealth_list") if i["id"] == item)
    assert row["name"] == "Telek (Hernád)" and row["value"] == 8000000 and row["note"] == "zártkert"
    base = c("net_worth")["assets"]
    c("wealth_save", {"item": {"id": item, "name": "Telek (Hernád)", "side": "asset", "kind": "real_estate", "archived": True}})
    assert c("net_worth")["assets"] == base - 8000000   # az archivált tétel nem számít
    for bad, msg in (({"name": "", "side": "asset", "value": 1}, "megnevezés"), ({"name": "X", "side": "egyéb", "value": 1}, "eszköz vagy"),
                     ({"name": "X", "side": "asset", "kind": "mortgage", "value": 1}, "típus"), ({"name": "X", "side": "asset"}, "jelenlegi értéket"),
                     ({"name": "X", "side": "asset", "value": -5}, "negatív"), ({"name": "X", "side": "asset", "value": 5, "currency": "FORINT"}, "hárombetűs"),
                     ({"name": "telek (hernád)", "side": "asset", "value": 5}, "már van"), ({"id": 9999, "name": "Y", "side": "asset", "value": 5}, "nem található")):
        with pytest.raises(db.ValidationError, match=msg):
            c("wealth_save", {"item": bad})
    assert all(i["name"] != "X" for i in c("wealth_list"))   # a hibás mentés után nem maradt félkész tétel
    c("wealth_delete", {"id": item})
    assert all(i["id"] != item for i in c("wealth_list"))
    assert database._conn.execute("SELECT COUNT(*) FROM wealth_values WHERE item_id=?", (item,)).fetchone()[0] == 0
    labels = [r["label"] for r in c("audit_list", {"limit": 10})["items"]]
    assert "Vagyontétel törölve" in labels and "Vagyontétel módosítva" in labels and "Vagyontétel felvéve" in labels
    assert c("health")["ok"]
