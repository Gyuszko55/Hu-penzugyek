"""Mentés és visszaállítás: az adatok semmilyen műveletnél nem veszhetnek el nyomtalanul."""

import base64
import os
import sqlite3
from datetime import datetime, timedelta

import pytest

import sample
from loader import backup, db


class Ticker:
    """Minden híváskor egy másodperccel későbbi időt ad – így a mentések neve különböző."""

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


def _balances(d):
    return {a["name"]: a["balance"] for a in d.call("bootstrap")["accounts"]}


def test_manual_backup_and_restore(database):
    before = _balances(database)
    count = len(database.call("tx_list", {"limit": 1000}))
    item = database.call("backup_create")
    assert item["reason"] == "kezi" and item["size"] > 0 and item["name"].endswith("_kezi.db")
    assert [b["name"] for b in database.call("backup_list")["items"]] == [item["name"]]

    # rontsunk: bizonylat törlése, új bizonylat, számla átnevezése
    victim = database.call("tx_list", {"limit": 1})[0]["id"]
    database.call("tx_delete", {"id": victim})
    database.call("tx_save", {"tx": {"kind": "expense", "date": "2027-01-14", "account_id": database.ids["cash"], "amount": 9999, "lines": [{"amount": 9999}]}})
    assert _balances(database) != before

    result = database.call("backup_restore", {"name": item["name"]})
    assert result["ok"] and result["health"]["ok"]
    assert _balances(database) == before
    assert len(database.call("tx_list", {"limit": 1000})) == count
    # a visszaállítás előtti állapot is megvan, tehát a visszaállítás visszacsinálható
    names = [b["name"] for b in database.call("backup_list")["items"]]
    assert result["safety"] in names and result["safety"].endswith("_visszaallitas.db")
    database.call("backup_restore", {"name": result["safety"]})
    assert _balances(database) != before
    # a kapcsolat használható marad: írás a visszaállítás után
    database.call("tx_save", {"tx": {"kind": "income", "date": "2027-01-14", "account_id": database.ids["cash"], "amount": 1, "lines": [{"amount": 1}]}})


def test_daily_backup_once_per_day(database):
    first = database.call("backup_create", {"reason": "napi"})
    again = database.call("backup_create", {"reason": "napi"})
    assert first["name"] == again["name"]
    assert len(database.call("backup_list")["items"]) == 1


def test_retention_keeps_newest(database):
    keep = backup.REASONS["napi"][1]
    start = datetime(2026, 1, 1, 8, 0, 0)
    for day in range(keep + 5):
        backup.create_backup(database._conn, database._path, "napi", start + timedelta(days=day))
    items = [b for b in database.call("backup_list")["items"] if b["reason"] == "napi"]
    assert len(items) == keep
    assert items[0]["created"].startswith((start + timedelta(days=keep + 4)).date().isoformat())
    # más okú mentést a takarítás nem érint
    manual = database.call("backup_create")
    for day in range(3):
        backup.create_backup(database._conn, database._path, "napi", start + timedelta(days=100 + day))
    assert manual["name"] in [b["name"] for b in database.call("backup_list")["items"]]


def test_download_and_delete(database):
    item = database.call("backup_create")
    data = base64.b64decode(database.call("backup_download", {"name": item["name"]})["data_b64"])
    assert data[:15] == b"SQLite format 3" and len(data) == item["size"]
    database.call("backup_delete", {"name": item["name"]})
    assert database.call("backup_list")["items"] == []


@pytest.mark.parametrize("name", ["../hu_penzugyek.db", "/etc/passwd", "hu_penzugyek_20270101_000000_kezi.db", "x.db", "", None, "hu_penzugyek_20270101_000000_kezi.db/../../x"])
def test_bad_names_rejected(database, name):
    for method in ("backup_restore", "backup_delete", "backup_download"):
        with pytest.raises(db.ValidationError):
            database.call(method, {"name": name})
    assert database.call("health")["ok"]


def test_corrupt_or_foreign_backup_is_refused(database):
    before = _balances(database)
    folder = backup.backup_dir(database._path)
    os.makedirs(folder, exist_ok=True)
    junk = os.path.join(folder, "hu_penzugyek_20270101_010101_kezi.db")
    open(junk, "wb").write(b"ez nem adatbazis" * 100)
    other = os.path.join(folder, "hu_penzugyek_20270101_020202_kezi.db")
    conn = sqlite3.connect(other)
    conn.execute("CREATE TABLE valami (x)")
    conn.commit()
    conn.close()
    for name in (os.path.basename(junk), os.path.basename(other)):
        with pytest.raises(db.ValidationError):
            database.call("backup_restore", {"name": name})
    assert _balances(database) == before and database.call("health")["ok"]


FINANCISTO = """PACKAGE:ru.orangesoftware.financisto
VERSION_CODE:100
#START
$ENTITY:currency
_id:1
name:HUF
title:Forint
is_default:1
$$
$ENTITY:account
_id:1
title:Minta kassza
type:CASH
currency_id:1
total_amount:-50000
is_active:1
$$
$ENTITY:transactions
_id:1
from_account_id:1
from_amount:-50000
datetime:1798538520000
$$
#END
"""


def test_import_replace_makes_backup_first(database):
    """Financisto-importálás lecseréléssel: előtte mentés készül, amiből a korábbi állapot visszaállítható."""
    import gzip

    blob = base64.b64encode(gzip.compress(FINANCISTO.encode())).decode()
    before = _balances(database)
    with pytest.raises(db.ValidationError):
        database.call("import_financisto", {"data_b64": blob})  # megerősítés nélkül nem cserél
    assert database.call("backup_list")["items"] == []
    result = database.call("import_financisto", {"data_b64": blob, "replace": True})
    assert _balances(database) == {"Minta kassza": -500.0}
    name = result["backup"]
    assert name and name.endswith("_import.db")
    database.call("backup_restore", {"name": name})
    assert _balances(database) == before


def test_first_import_into_empty_database_needs_no_backup(tmp_path):
    import gzip

    d = db.Database(str(tmp_path / "ures.db"), "HUF", now=Ticker())
    d.open()
    result = d.call("import_financisto", {"data_b64": base64.b64encode(gzip.compress(FINANCISTO.encode())).decode()})
    assert result["backup"] is None and d.call("backup_list")["items"] == []
    d.close()


def test_health_reports_inconsistency(database):
    assert database.call("health")["ok"]
    database._conn.execute("UPDATE lines SET amount = amount + 1 WHERE id = (SELECT MIN(id) FROM lines)")
    database._conn.commit()
    health = database.call("health")
    assert not health["ok"] and any("tételsorainak összege" in p for p in health["problems"])


def test_reimport_keeps_account_id(tmp_path):
    """Az azonos nevű számla újraimportálás után is ugyanaz a számla – a Home Assistant szenzora nem duplázódik."""
    import gzip

    def load(text):
        d.call("import_financisto", {"data_b64": base64.b64encode(gzip.compress(text.encode())).decode(), "replace": True})
        return {a["name"]: a["id"] for a in d.call("bootstrap")["accounts"]}

    d = db.Database(str(tmp_path / "p.db"), "HUF", now=Ticker())
    d.open()
    d.call("account_save", {"name": "Más"})
    first = load(FINANCISTO)["Minta kassza"]
    assert load(FINANCISTO)["Minta kassza"] == first
    renamed = load(FINANCISTO.replace("Minta kassza", "Új kassza"))["Új kassza"]
    assert renamed > first and d.call("summary")["account_ids"] == [renamed]
    d.close()
