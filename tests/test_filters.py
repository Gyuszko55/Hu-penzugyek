"""A bizonylatlista szűrői. Kitalált adatokkal."""

import pytest

from loader import db


@pytest.fixture
def base(tmp_path):
    d = db.Database(str(tmp_path / "p.db"), "HUF")
    d.open()
    c = d.call
    for name, cur in (("Bank", "HUF"), ("Kassza", "HUF"), ("Euró", "EUR")):
        c("account_save", {"name": name, "currency": cur, "opening_balance": 1000})
    food = c("master_save", {"table": "categories", "name": "Étel"})["id"]
    c("master_save", {"table": "categories", "name": "Pékáru", "parent_id": food})
    c("master_save", {"table": "categories", "name": "Ruha"})
    c("master_save", {"table": "cost_centers", "name": "Kert"})
    c("master_save", {"table": "locations", "name": "Piac"})
    b = c("bootstrap")
    d.ids = {x["name"]: x["id"] for t in ("accounts", "categories", "cost_centers", "locations") for x in b[t]}

    def tx(note, day, kind, account, lines, **extra):
        c("tx_save", {"tx": {"kind": kind, "date": day, "account_id": d.ids[account], "note": note, "amount": sum(x[0] for x in lines),
                             "lines": [{"amount": a, "category_id": d.ids.get(k), "cost_center_id": d.ids.get(z)} for a, k, z in lines], **extra}})

    tx("zsemle", "2026-12-01", "expense", "Bank", [(10, "Pékáru", None)], partner_name="Minta Pék", location_id=d.ids["Piac"])
    tx("vegyes", "2026-12-02", "expense", "Bank", [(20, "Étel", "Kert"), (30, "Ruha", None)], partner_name="Minta Bolt", status="RC")
    tx("üres", "2026-12-03", "expense", "Kassza", [(5, None, None)])
    tx("bér", "2026-12-04", "income", "Bank", [(500, "Ruha", None)], partner_name="Minta Kft.")
    tx("kávé", "2026-12-05", "expense", "Euró", [(3, "Étel", None)])
    c("tx_save", {"tx": {"kind": "transfer", "date": "2026-12-06", "account_id": d.ids["Bank"], "to_account_id": d.ids["Kassza"], "amount": 100, "note": "át"}})
    d.ids |= {p["name"]: p["id"] for p in c("bootstrap")["partners"]}
    yield d
    d.close()


def notes(base, **filters):
    found = [t["note"] for t in base.call("tx_list", filters)][::-1]
    assert base.call("tx_export", filters)["count"] == len(found)
    return found


def test_each_filter(base):
    i = base.ids
    assert notes(base) == ["zsemle", "vegyes", "üres", "bér", "kávé", "át"]
    assert notes(base, category_id=str(i["Étel"])) == ["zsemle", "vegyes", "kávé"]      # az alkategóriával együtt
    assert notes(base, category_id=i["Pékáru"]) == ["zsemle"]
    assert notes(base, category_id="none") == ["üres"]                                  # az átvezetésnek nincs kategóriája
    assert notes(base, partner_id=i["Minta Bolt"]) == ["vegyes"]
    assert notes(base, partner_id="none") == ["üres", "kávé"]
    assert notes(base, cost_center_id=i["Kert"]) == ["vegyes"]
    assert notes(base, cost_center_id="none") == ["zsemle", "vegyes", "üres", "bér", "kávé"]
    assert notes(base, location_id=i["Piac"]) == ["zsemle"]
    assert notes(base, kind="transfer") == ["át"] and notes(base, kind="income") == ["bér"]
    assert notes(base, kind="no_transfer") == ["zsemle", "vegyes", "üres", "bér", "kávé"]
    assert notes(base, status="RC") == ["vegyes"] and notes(base, currency="EUR") == ["kávé"]
    assert notes(base, split="yes") == ["vegyes"] and "vegyes" not in notes(base, split="no")
    assert notes(base, account_id=i["Kassza"]) == ["üres", "át"]


def test_filters_work_together(base):
    i = base.ids
    assert notes(base, category_id=i["Étel"], currency="HUF", kind="expense", date_from="2026-12-02") == ["vegyes"]
    assert notes(base, category_id=i["Ruha"], kind="expense", search="Bolt") == ["vegyes"]
    assert notes(base, category_id=i["Étel"], kind="income") == []
    with pytest.raises(db.ValidationError):
        base.call("tx_list", {"category_id": "x"})
