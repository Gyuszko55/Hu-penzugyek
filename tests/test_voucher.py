"""Utalvánnyal részben fizetett vásárlás: egy bizonylat, mögötte összetartozó átvezetés."""

import base64

import pytest

import sample
from loader import db


@pytest.fixture
def box(tmp_path):
    database = db.Database(str(tmp_path / "hu_penzugyek.db"), "HUF", now=lambda: sample.NOW)
    database.open()
    database.ids = sample.build(database)
    database.ids["vou"] = database.call("account_save", {"name": "Utalványok", "type": "other", "opening_balance": 15000})["id"]
    yield database
    database.close()


def _buy(box, **over):
    ids = box.ids
    tx = {"kind": "expense", "date": "2027-01-12", "time": "10:15", "account_id": ids["bank"], "amount": 16500, "partner_name": "Papírbolt",
          "lines": [{"category_id": ids["fun"], "amount": 16500}], "voucher": {"account_id": ids["vou"], "amount": 12000}, **over}
    return box.call("tx_save", {"tx": tx})["id"]


def _bal(box, name):
    return next(a["balance"] for a in box.call("bootstrap")["accounts"] if a["id"] == box.ids[name])


def _moves(box):
    return [t for t in box.call("tx_list", {"limit": 1000}) if t["voucher_for"]]




def test_only_the_difference_leaves_the_account_but_expense_is_full(box):
    bank, fun = _bal(box, "bank"), lambda: box.call(
        "report", {"date_from": "2027-01-12", "date_to": "2027-01-12", "group_by": "category", "kind": "expense", "currency": "HUF"})["total"]
    before = fun()
    tx = box.call("tx_get", {"id": _buy(box)})
    assert _bal(box, "bank") == bank - 4500 and _bal(box, "vou") == 3000
    assert fun() - before == 16500
    assert tx["voucher"]["amount"] == 12000 and tx["voucher"]["account_name"] == "Utalványok"
    move, = _moves(box)
    assert (move["kind"], move["date"], move["time"], move["note"], move["voucher_for"]) == ("transfer", "2027-01-12", "10:15", "Utalvány: Papírbolt", tx["id"])
    assert box.call("health")["ok"]


def test_edit_keeps_the_pair_together(box):
    bank = _bal(box, "bank")
    tx_id = _buy(box)
    first = _moves(box)[0]["id"]
    _buy(box, id=tx_id, date="2027-01-13", account_id=box.ids["cash"], voucher={"account_id": box.ids["vou"], "amount": 5000.5})
    move, = _moves(box)
    assert move["id"] == first and move["date"] == "2027-01-13" and move["to_account_id"] == box.ids["cash"] and move["amount"] == 5000.5
    assert _bal(box, "bank") == bank
    # aki nem ismeri a mezőt (régi hívó), nem törli ki vele az utalványos részt
    old = {"id": tx_id, "kind": "expense", "date": "2027-01-14", "account_id": box.ids["bank"], "amount": 16500}
    box.call("tx_save", {"tx": old})
    assert _moves(box)[0]["date"] == "2027-01-14" and _moves(box)[0]["amount"] == 5000.5
    _buy(box, id=tx_id, voucher=None)
    assert _moves(box) == [] and _bal(box, "vou") == 15000


def test_changing_to_income_drops_the_voucher(box):
    tx_id = _buy(box)
    _buy(box, id=tx_id, kind="income")
    assert _moves(box) == [] and box.call("health")["ok"]


def test_delete_and_restore_together(box):
    bank = _bal(box, "bank")
    tx_id = _buy(box)
    move = _moves(box)[0]
    for method, params in (("tx_delete", {"id": move["id"]}), ("tx_save", {"tx": {**move, "amount": 1}})):
        with pytest.raises(db.ValidationError, match="vásárlás"):
            box.call(method, params)
    box.call("tx_delete", {"id": tx_id})
    assert _moves(box) == [] and _bal(box, "bank") == bank and _bal(box, "vou") == 15000
    log = box.call("audit_list", {"limit": 1})["items"][0]
    assert "ebből utalvánnyal 12 000,00" in log["summary"]
    back = box.call("tx_restore", {"audit_id": log["id"]})["id"]
    assert box.call("tx_get", {"id": back})["voucher"]["amount"] == 12000 and _bal(box, "bank") == bank - 4500


@pytest.mark.parametrize("amount,acc,text", [(16500.01, "vou", "nem lehet több"), (-1, "vou", "negatív"), (100, "bank", "azonos"), (100, "eur", "pénznem")])
def test_refused_vouchers_save_nothing(box, amount, acc, text):
    count = len(box.call("tx_list", {"limit": 1000}))
    with pytest.raises(db.ValidationError, match=text):
        _buy(box, voucher={"amount": amount, "account_id": box.ids.get(acc)})
    assert len(box.call("tx_list", {"limit": 1000})) == count


def test_bank_statement_matches_the_difference(box):
    tx_id = _buy(box)
    text = "Dátum;Partner;Összeg\n2027-01-12;Papírbolt;-4500\n2027-01-12;Más;-16500\n2027-01-12;Jóváírás;12000\n"
    rows = box.call("bank_preview", {"data_b64": base64.b64encode(text.encode()).decode(), "account_id": box.ids["bank"]})["rows"]
    assert [r["similar_id"] for r in rows] == [tx_id, None, None]


def test_journal_still_balances(box):
    _buy(box)
    rep = box.call("print_journal", {"date_from": "2027-01-01", "date_to": "2027-01-31"})
    assert rep["debit"] == rep["credit"] > 0


def test_bottle_refund_needs_no_account(box):
    ids, bank = box.ids, _bal(box, "bank")
    box.call("tx_save", {"tx": {"kind": "income", "date": "2026-11-08", "account_id": ids["cash"], "amount": 700, "partner_name": "Repont",
                                "lines": [{"category_id": ids["home"], "amount": 700}]}})
    tx_id = _buy(box, amount=9990, lines=[{"category_id": ids["food"], "amount": 9990}], voucher={"account_id": None, "amount": 1200})
    move, = _moves(box)
    assert _bal(box, "bank") == bank - 8790 and _bal(box, "vou") == 15000
    assert (move["kind"], move["partner_name"], move["lines"][0]["category_id"], move["note"]) == ("income", "Repont", ids["home"], "Utalvány: Papírbolt")
    assert box.call("tx_get", {"id": tx_id})["voucher"] == {"id": move["id"], "account_id": None, "account_name": None, "amount": 1200}
    assert box.call("health")["ok"]
    # a banki kivonaton csak a különbözet szerepel
    text = "Dátum;Partner;Összeg\n2027-01-12;Papírbolt;-8790\n2027-01-12;Jóváírás;1200\n"
    rows = box.call("bank_preview", {"data_b64": base64.b64encode(text.encode()).decode(), "account_id": ids["bank"]})["rows"]
    assert [r["similar_id"] for r in rows] == [tx_id, None]
    # számlára váltva átvezetés lesz belőle, vissza pedig bevétel
    _buy(box, id=tx_id, voucher={"account_id": ids["vou"], "amount": 1200})
    assert _moves(box)[0]["kind"] == "transfer" and _moves(box)[0]["lines"] == [] and box.call("health")["ok"]
    _buy(box, id=tx_id, voucher={"amount": 1200})
    assert _moves(box)[0]["kind"] == "income" and box.call("health")["ok"]
    box.call("tx_delete", {"id": tx_id})
    assert _bal(box, "bank") == bank
    back = box.call("tx_restore", {"audit_id": box.call("audit_list", {"limit": 1})["items"][0]["id"]})["id"]
    assert box.call("tx_get", {"id": back})["voucher"]["account_id"] is None and len(_moves(box)) == 1


def test_first_refund_without_history(box):
    _buy(box, voucher={"amount": 1200})
    move, = _moves(box)
    assert move["partner_name"] is None and move["lines"][0]["category_id"] is None and box.call("health")["ok"]
