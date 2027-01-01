"""Banki CSV-importálás: formátumfelismerés, előnézet, duplikációszűrés, jóváhagyás, visszavonás."""

import base64
import importlib

import pytest

import sample
from loader import db

bankcsv = importlib.import_module("hp_engine.engine.bankcsv")

REVOLUT = """Type,Product,Started Date,Completed Date,Description,Amount,Fee,Currency,State,Balance
CARD_PAYMENT,Current,2027-01-10 08:12:01,2027-01-11 03:20:44,Lidl Cegled,-8450.00,0.00,HUF,COMPLETED,91550.00
CARD_PAYMENT,Current,2027-01-11 12:40:10,2027-01-12 02:11:09,Benzinkút MOL 1234,-21500.50,0.00,HUF,COMPLETED,70049.50
TOPUP,Current,2027-01-12 09:00:00,2027-01-12 09:00:05,Top-Up by *1234,50000.00,0.00,HUF,COMPLETED,120049.50
CARD_PAYMENT,Current,2027-01-13 19:05:00,2027-01-14 01:00:00,Uj Vendeglo Kft,-6200.00,0.00,HUF,COMPLETED,113849.50
ATM,Current,2027-01-13 20:00:00,2027-01-13 20:00:10,Cash at ATM,-20000.00,-500.00,HUF,COMPLETED,93349.50
CARD_PAYMENT,Current,2027-01-14 10:00:00,,Visszavont Bolt,-990.00,0.00,HUF,REVERTED,93349.50
CARD_PAYMENT,Current,2027-01-14 11:00:00,2027-01-14 11:00:09,Pékség,-1240.00,0.00,HUF,COMPLETED,92109.50
CARD_PAYMENT,Current,2027-01-14 11:05:00,2027-01-14 11:05:09,Pékség,-1240.00,0.00,HUF,COMPLETED,90869.50
"""

HUNGARIAN_BANK = """Számlatörténet;;;;
Számlaszám: 12345678-00000000;;;;
Könyvelés dátuma;Partner neve;Közlemény;Terhelés;Jóváírás;Devizanem
2027.01.05.;Munkahely Zrt.;januári munkabér;;415 500,00;HUF
2027.01.07.;LIDL 0123 CEGLÉD;Vásárlás kártyával;18 990,50;;HUF
2027.01.09.;Áramszolgáltató;számla 2027/01;15 000;;HUF
2027.01.11.;Külföldi Bolt;vásárlás;12,99;;EUR
"""


def b64(text, encoding="utf-8"):
    return base64.b64encode(text.encode(encoding)).decode()


@pytest.fixture
def database(tmp_path):
    d = db.Database(str(tmp_path / "b.db"), "HUF", now=lambda: sample.NOW)
    d.open()
    d.ids = sample.build(d)
    yield d
    d.close()


# ------------------------------------------------------------------ értelmezés

@pytest.mark.parametrize(("text", "minor"), [
    ("-8450.00", -845000), ("1 234,56", 123456), ("1\u00a0234,56 Ft", 123456), ("1,234.56", 123456), ("-1.234,56", -123456),
    ("1.234.567", 123456700), ("1,234", 123400), ("12,5", 1250), ("1234", 123400), ("(120)", -12000), ("−500", -50000),
    ("500-", -50000), ("+42", 4200), ("HUF 3 000", 300000), ("0", 0), ("", None), ("abc", None), ("1,2,3", None),
])
def test_parse_amount(text, minor):
    assert bankcsv.parse_amount(text) == minor


@pytest.mark.parametrize(("text", "expected"), [
    ("2027-01-11 03:20:44", ("2027-01-11", "03:20")), ("2027.01.05.", ("2027-01-05", "")), ("2027. 01. 05.", ("2027-01-05", "")),
    ("05/01/2027", ("2027-01-05", "")), ("5.1.2027 14:05", ("2027-01-05", "14:05")), ("31-12-2026", ("2026-12-31", "")),
    ("2027-02-30", None), ("nincs", None), ("", None),
])
def test_parse_date(text, expected):
    assert bankcsv.parse_date(text) == expected


def test_month_first_is_detected_from_the_file():
    rows = bankcsv.read_rows([["01/25/2027", "-10"], ["02/03/2027", "-20"]], {"date": 0, "amount": 1})
    assert [r["date"] for r in rows] == ["2027-01-25", "2027-02-03"]
    rows = bankcsv.read_rows([["25/01/2027", "-10"], ["03/02/2027", "-20"]], {"date": 0, "amount": 1})
    assert [r["date"] for r in rows] == ["2027-01-25", "2027-02-03"]


@pytest.mark.parametrize("delimiter", [";", ",", "\t", "|"])
def test_delimiter_detection(delimiter):
    text = delimiter.join(["Dátum", "Megnevezés", "Összeg"]) + "\n" + delimiter.join(["2027-01-05", "Bolt", "-1200"]) + "\n" + delimiter.join(["2027-01-06", "Másik", "-300"])
    found, rows = bankcsv.split_rows(text)
    assert found == delimiter and len(rows) == 3 and rows[1] == ["2027-01-05", "Bolt", "-1200"]


def test_encodings():
    assert "Pékség" in bankcsv.decode("Dátum;Pékség".encode("utf-8-sig"))
    assert "Pékség" in bankcsv.decode("Dátum;Pékség".encode("cp1250"))
    assert "Pékség" in bankcsv.decode("Dátum;Pékség".encode("utf-16"))


def test_headerless_file_is_understood():
    columns, data, mapping = bankcsv.detect([["2027-01-05", "Pékség Cegléd", "-1 240,00"], ["2027-01-06", "Munkahely", "415 500,00"]])
    assert columns == ["1. oszlop", "2. oszlop", "3. oszlop"] and len(data) == 2
    assert (mapping["date"], mapping["partner"], mapping["amount"]) == (0, 1, 2)


# ------------------------------------------------------------------ előnézet

def test_revolut_preview(database):
    p = database.call("bank_preview", {"data_b64": b64(REVOLUT), "account_id": database.ids["bank"]})
    assert p["delimiter"] == "," and p["columns"][2] == "Started Date"
    m = p["mapping"]
    # a vásárlás napját (Started Date) használja, nem a banki könyvelését
    assert (m["date"], m["partner"], m["amount"], m["fee"], m["currency"], m["state"]) == (2, 4, 5, 6, 7, 8)
    rows = p["rows"]
    assert len(rows) == 8 and p["counts"] == {"all": 8, "new": 7, "duplicate": 0, "error": 1}
    assert (rows[0]["date"], rows[0]["time"], rows[0]["kind"], rows[0]["amount"]) == ("2027-01-10", "08:12", "expense", 8450.0)
    # ismert partner felismerése a megnevezésből, a legutóbbi kategóriájával együtt
    assert rows[0]["partner"] == "Lidl" and rows[0]["known_partner"] and rows[0]["category_id"] == database.ids["food"] and rows[0]["cost_center_id"] == database.ids["cc_home"]
    assert rows[1]["partner"] == "Benzinkút" and rows[1]["category_id"] == database.ids["fuel"]
    assert rows[2]["kind"] == "income" and rows[2]["amount"] == 50000 and not rows[2]["known_partner"]
    assert rows[3]["partner"] == "Uj Vendeglo Kft" and rows[3]["category_id"] is None
    assert rows[4]["amount"] == 20500.0  # a díj hozzáadódik a kiadáshoz
    assert rows[5]["error"] and "REVERTED" in rows[5]["error"] and not rows[5]["selected"]
    assert rows[6]["selected"] and rows[7]["selected"]  # két egyforma sor: mindkettő külön tétel
    assert p["date_from"] == "2027-01-10" and p["date_to"] == "2027-01-14"


def test_hungarian_bank_preview_with_intro_lines_and_debit_credit(database):
    for encoding in ("utf-8", "cp1250"):
        p = database.call("bank_preview", {"data_b64": b64(HUNGARIAN_BANK, encoding), "account_id": database.ids["bank"]})
        m = p["mapping"]
        assert p["delimiter"] == ";" and (m["date"], m["partner"], m["note"], m["debit"], m["credit"], m["currency"], m["amount"]) == (0, 1, 2, 3, 4, 5, None)
        rows = p["rows"]
        assert len(rows) == 4
        # a januári fizetés és a Lidl-vásárlás már szerepel a könyvelésben: hasonlóként jelöli, nem veszi fel újra
        assert rows[0]["kind"] == "income" and rows[0]["amount"] == 415500 and rows[0]["duplicate"] == "hasonló bizonylat már van" and not rows[0]["selected"]
        assert rows[0]["similar_id"] and rows[0]["partner"] == "Munkahely"
        assert rows[1]["kind"] == "expense" and rows[1]["amount"] == 18990.5 and rows[1]["partner"] == "Lidl"
        assert rows[2]["amount"] == 15000 and rows[2]["partner"] == "Áramszolgáltató" and rows[2]["category_id"] == database.ids["power"]
        assert rows[3]["error"] == "más pénznem (EUR)"


def test_mapping_can_be_overridden(database):
    p = database.call("bank_preview", {"data_b64": b64(REVOLUT), "account_id": database.ids["bank"], "mapping": {"date": 3, "fee": None}})
    assert p["rows"][0]["date"] == "2027-01-11" and p["rows"][0]["time"] == "03:20" and p["rows"][4]["amount"] == 20000.0
    assert p["rows"][5]["date"] is None and "REVERTED" in p["rows"][5]["error"]  # nincs könyvelési napja, és nem is teljesült


def test_preview_errors(database):
    c = database.call
    for bad, msg in ((b64(""), "üres"), (b64("csak szöveg\nsemmi más"), "dátumot"), ("%%%", "nem olvasható")):
        with pytest.raises(db.ValidationError, match=msg):
            c("bank_preview", {"data_b64": bad, "account_id": database.ids["bank"]})
    with pytest.raises(db.ValidationError, match="számlára"):
        c("bank_preview", {"data_b64": b64(REVOLUT), "account_id": None})
    with pytest.raises(db.ValidationError, match="összeg"):
        c("bank_preview", {"data_b64": b64(REVOLUT), "account_id": database.ids["bank"], "mapping": {"amount": None}})
    # az előnézet semmit nem ír
    assert c("bank_batches") == [] and c("backup_list")["items"] == []


# ------------------------------------------------------------------ jóváhagyás, ismétlés, visszavonás

def _selected(preview):
    return [{"index": r["index"]} for r in preview["rows"] if r["selected"]]


def test_commit_creates_entries_once(database):
    c = database.call
    args = {"data_b64": b64(REVOLUT), "account_id": database.ids["bank"]}
    before = next(a["balance"] for a in c("bootstrap")["accounts"] if a["name"] == "Folyószámla")
    count = len(c("tx_list", {"limit": 1000}))
    preview = c("bank_preview", args)
    picks = _selected(preview)
    picks[3]["category_id"] = database.ids["fun"]   # az új étteremhez kézzel adunk kategóriát
    picks[3]["partner"] = "Új Vendéglő"
    result = c("bank_commit", {**args, "rows": picks, "filename": "revolut.csv"}, "panel")
    assert result["created"] == 7 and result["backup"].endswith("_import.db")
    assert len(c("tx_list", {"limit": 1000})) == count + 7
    after = next(a["balance"] for a in c("bootstrap")["accounts"] if a["name"] == "Folyószámla")
    assert after == round(before - 8450 - 21500.5 + 50000 - 6200 - 20500 - 1240 - 1240, 2)
    new = [t for t in c("tx_list", {"limit": 1000, "account_id": database.ids["bank"], "date_from": "2027-01-10"}) if t["status"] == "CL"]
    assert len(new) == 7
    lidl = next(t for t in new if t["partner_name"] == "Lidl")
    assert lidl["date"] == "2027-01-10" and lidl["time"] == "08:12" and lidl["lines"][0]["category_id"] == database.ids["food"] and "Lidl Cegled" in lidl["note"]
    etterem = next(t for t in new if t["partner_name"] == "Új Vendéglő")
    assert etterem["lines"][0]["category_id"] == database.ids["fun"] and "Uj Vendeglo Kft" in etterem["note"]
    assert len([t for t in new if t["partner_name"] == "Pékség"]) == 2
    assert c("health")["ok"]

    # ugyanaz a fájl újra: minden sor „már importálva", semmi nem jelölődik ki, és erőltetni sem lehet
    again = c("bank_preview", args)
    assert again["counts"] == {"all": 8, "new": 0, "duplicate": 7, "error": 1}
    assert all(r["duplicate"] == "már importálva" for r in again["rows"] if not r["error"]) and _selected(again) == []
    with pytest.raises(db.ValidationError, match="már be van importálva"):
        c("bank_commit", {**args, "rows": [{"index": 0}]})
    with pytest.raises(db.ValidationError, match="Nincs kijelölt"):
        c("bank_commit", {**args, "rows": []})
    assert len(c("tx_list", {"limit": 1000})) == count + 7

    batches = c("bank_batches")
    assert len(batches) == 1 and batches[0]["row_count"] == 7 and batches[0]["remaining"] == 7 and batches[0]["filename"] == "revolut.csv" and not batches[0]["undone"]
    top = c("audit_list", {"limit": 1})["items"][0]
    assert top["label"] == "Banki importálás" and "7 bizonylat" in top["summary"] and top["source"] == "panel"


def test_overlapping_statement_adds_only_new_rows(database):
    c = database.call
    args = {"account_id": database.ids["bank"]}
    first = "\n".join(REVOLUT.splitlines()[:4]) + "\n"          # fejléc + 3 sor
    c("bank_commit", {**args, "data_b64": b64(first), "rows": _selected(c("bank_preview", {**args, "data_b64": b64(first)}))})
    preview = c("bank_preview", {**args, "data_b64": b64(REVOLUT)})  # a teljes kivonat átfedi az előzőt
    assert preview["counts"] == {"all": 8, "new": 4, "duplicate": 3, "error": 1}
    assert [r["index"] for r in preview["rows"] if r["selected"]] == [3, 4, 6, 7]


def test_error_and_foreign_rows_cannot_be_forced(database):
    c = database.call
    args = {"data_b64": b64(REVOLUT), "account_id": database.ids["bank"]}
    count = len(c("tx_list", {"limit": 1000}))
    with pytest.raises(db.ValidationError, match="nem importálható"):
        c("bank_commit", {**args, "rows": [{"index": 0}, {"index": 5}]})
    with pytest.raises(db.ValidationError, match="nincs a fájlban"):
        c("bank_commit", {**args, "rows": [{"index": 99}]})
    with pytest.raises(db.ValidationError, match="kétszer"):
        c("bank_commit", {**args, "rows": [{"index": 0}, {"index": 0}]})
    # hibás kérés után semmi nem maradt félbe
    assert len(c("tx_list", {"limit": 1000})) == count and c("bank_batches") == []


def test_similar_existing_entry_can_be_imported_on_purpose(database):
    c = database.call
    args = {"data_b64": b64(HUNGARIAN_BANK), "account_id": database.ids["bank"]}
    preview = c("bank_preview", args)
    assert preview["rows"][0]["duplicate"] == "hasonló bizonylat már van"
    c("bank_commit", {**args, "rows": [{"index": 0}]})  # a felhasználó mégis kéri
    assert c("bank_preview", args)["rows"][0]["duplicate"] == "már importálva"


def test_undo_removes_the_batch_and_allows_reimport(database):
    c = database.call
    args = {"data_b64": b64(REVOLUT), "account_id": database.ids["bank"]}
    balances = {a["name"]: a["balance"] for a in c("bootstrap")["accounts"]}
    count = len(c("tx_list", {"limit": 1000}))
    batch = c("bank_commit", {**args, "rows": _selected(c("bank_preview", args))})["batch_id"]
    # egy importált bizonylatot közben kézzel törölnek: a visszavonás ettől még működik
    victim = next(t for t in c("tx_list", {"limit": 1000}) if t["status"] == "CL")["id"]
    c("tx_delete", {"id": victim})
    assert c("bank_batches")[0]["remaining"] == 6
    assert c("bank_undo", {"batch_id": batch})["deleted"] == 6
    assert {a["name"]: a["balance"] for a in c("bootstrap")["accounts"]} == balances and len(c("tx_list", {"limit": 1000})) == count
    assert c("bank_batches")[0]["undone"]
    with pytest.raises(db.ValidationError, match="már visszavontad"):
        c("bank_undo", {"batch_id": batch})
    with pytest.raises(db.ValidationError):
        c("bank_undo", {"batch_id": 999})
    assert c("bank_preview", args)["counts"]["new"] == 7  # újra importálható
    assert c("health")["ok"]


def test_booking_date_a_few_days_later_is_still_recognised(database):
    """A kézzel rögzített vásárlás (jan. 7.) a banknál csak jan. 9-én könyvelődik: ne kerüljön be kétszer."""
    text = "Könyvelés dátuma;Partner;Összeg\n2027.01.09.;LIDL 0123;-19 923,50\n2027.01.20.;LIDL 0123;-19 923,50\n"
    rows = database.call("bank_preview", {"data_b64": b64(text), "account_id": database.ids["bank"]})["rows"]
    assert rows[0]["duplicate"] == "hasonló bizonylat már van (2 nap eltéréssel)" and not rows[0]["selected"] and rows[0]["similar_id"]
    assert rows[1]["duplicate"] is None and rows[1]["selected"]  # két hét múlva ugyanannyi: az új tétel


def test_partner_matches_whole_words_only(database):
    text = "Dátum;Megnevezés;Összeg\n2027-01-12;LIDLIKE WEBSHOP;-100\n2027-01-12;Vásárlás LIDL-ben;-200\n"
    rows = database.call("bank_preview", {"data_b64": b64(text), "account_id": database.ids["bank"]})["rows"]
    assert rows[0]["partner"] == "LIDLIKE WEBSHOP" and not rows[0]["known_partner"]
    assert rows[1]["partner"] == "Lidl" and rows[1]["known_partner"]


def test_import_on_another_account_is_independent(database):
    c = database.call
    c("bank_commit", {"data_b64": b64(REVOLUT), "account_id": database.ids["bank"], "rows": [{"index": 0}]})
    other = c("bank_preview", {"data_b64": b64(REVOLUT), "account_id": database.ids["cash"]})
    assert other["rows"][0]["duplicate"] is None and other["rows"][0]["selected"]
