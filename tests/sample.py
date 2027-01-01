"""Kitalált, de minden fontos esetet lefedő mintaadat a teszteléshez.

Valódi személyes adat nem kerül a tárolóba: ez a készlet kézzel összeállított példákból áll
(több számla és pénznem, megosztott bizonylat, átvezetés, devizás fizetés, hitelkártya,
ütemezések, költségkeretek, árfolyamok).
"""

from __future__ import annotations

from datetime import date, datetime

TODAY = date(2027, 1, 15)
NOW = datetime(2027, 1, 15, 9, 30, 0)


def build(database) -> dict:
    """A mintaadat felvétele a megnyitott adatbázisba; visszaadja a fontosabb azonosítókat."""
    c = database.call
    ids: dict = {}
    acc = lambda **k: c("account_save", k)["id"]  # noqa: E731
    ids["cash"] = acc(name="Készpénz", type="cash", opening_balance=25000)
    ids["bank"] = acc(name="Folyószámla", type="bank", opening_balance=480000.5)
    ids["eur"] = acc(name="Euró számla", type="bank", currency="EUR", opening_balance=575.11)
    ids["card"] = acc(name="Hitelkártya", type="credit", opening_balance=0, credit_limit=300000)
    ids["save"] = acc(name="Megtakarítás", type="savings", opening_balance=1200000)

    cat = lambda name, parent=None: c("master_save", {"table": "categories", "name": name, "parent_id": parent})["id"]  # noqa: E731
    ids["food"] = cat("Élelmiszer")
    ids["bread"] = cat("Pék áru", ids["food"])
    ids["home"] = cat("Lakás")
    ids["util"] = cat("Rezsi", ids["home"])
    ids["power"] = cat("Áram", ids["util"])
    ids["car"] = cat("Jármű")
    ids["fuel"] = cat("Üzemanyag", ids["car"])
    ids["fun"] = cat("Szórakozás")
    ids["pay"] = cat("Fizetés")
    ids["cc_home"] = c("master_save", {"table": "cost_centers", "name": "Közös háztartás"})["id"]
    ids["cc_me"] = c("master_save", {"table": "cost_centers", "name": "Saját"})["id"]
    ids["loc"] = c("master_save", {"table": "locations", "name": "Cegléd"})["id"]
    ids["online"] = c("master_save", {"table": "locations", "name": "Online"})["id"]

    for day, rate in (("2026-10-01", 392.4), ("2026-11-15", 386.25), ("2026-12-20", 362.48)):
        c("rate_save", {"currency": "EUR", "date": day, "rate": rate})

    def tx(**k):
        k.setdefault("lines", [{"category_id": k.pop("cat", None), "cost_center_id": k.pop("cc", None), "amount": k["amount"]}])
        return c("tx_save", {"tx": k})["id"]

    months = ("2026-10", "2026-11", "2026-12", "2027-01")
    for i, m in enumerate(months):
        tx(kind="income", date=f"{m}-05", time="08:00", account_id=ids["bank"], amount=412500 + i * 1000, partner_name="Munkahely", cat=ids["pay"], status="RC")
        tx(kind="expense", date=f"{m}-07", time="17:20", account_id=ids["bank"], amount=18990.5 + i * 311, partner_name="Lidl", location_id=ids["loc"], cat=ids["food"], cc=ids["cc_home"])
        tx(kind="expense", date=f"{m}-09", time="07:05", account_id=ids["cash"], amount=1240 + i * 10, partner_name="Pékség", location_id=ids["loc"], cat=ids["bread"], cc=ids["cc_home"])
        tx(kind="expense", date=f"{m}-12", account_id=ids["bank"], amount=15000 + i * 730.25, partner_name="Áramszolgáltató", cat=ids["power"], cc=ids["cc_home"])
        tx(kind="expense", date=f"{m}-14", time="19:45", account_id=ids["card"], amount=20940 + i * 1500, partner_name="Benzinkút", cat=ids["fuel"], cc=ids["cc_me"])
        tx(kind="transfer", date=f"{m}-06", account_id=ids["bank"], to_account_id=ids["save"], amount=50000, note="havi megtakarítás")
    # megosztott bizonylat: három tételsor, két költséghely
    ids["split"] = tx(
        kind="expense", date="2026-12-20", time="09:41", account_id=ids["bank"], amount=36100.75, partner_name="Hipermarket", location_id=ids["loc"],
        lines=[
            {"category_id": ids["food"], "cost_center_id": ids["cc_home"], "amount": 28160.25},
            {"category_id": ids["bread"], "cost_center_id": ids["cc_home"], "amount": 4500, "note": "kifli; zsemle"},
            {"category_id": ids["fun"], "cost_center_id": ids["cc_me"], "amount": 3440.5},
        ],
    )
    # devizás fizetés: euró számláról forintban
    ids["fx"] = tx(kind="expense", date="2026-12-29", time="17:42", account_id=ids["eur"], amount=31.45, orig_currency="HUF", orig_amount=11400,
                   partner_name="Étterem", location_id=ids["loc"], cat=ids["fun"], cc=ids["cc_home"])
    tx(kind="expense", date="2026-11-18", account_id=ids["eur"], amount=12.99, partner_name="Streaming", location_id=ids["online"], cat=ids["fun"], cc=ids["cc_me"])
    # átvezetés két pénznem között és a hitelkártya feltöltése
    tx(kind="transfer", date="2026-11-20", account_id=ids["bank"], to_account_id=ids["eur"], amount=77250, to_amount=200)
    tx(kind="transfer", date="2026-12-28", account_id=ids["bank"], to_account_id=ids["card"], amount=40000)
    tx(kind="income", date="2027-01-10", account_id=ids["cash"], amount=0.01, partner_name="Kerekítés", cat=ids["pay"])

    sch = lambda **k: c("schedule_save", {"schedule": {"kind": "expense", "interval_n": 1, **k}})["id"]  # noqa: E731
    ids["s_net"] = sch(name="Internet", account_id=ids["bank"], amount=7990, freq="monthly", next_due="2026-12-28", partner_name="Internetszolgáltató",
                       lines=[{"category_id": ids["util"], "cost_center_id": ids["cc_home"], "amount": 7990}])
    ids["s_ins"] = sch(name="Biztosítás", account_id=ids["bank"], amount=48000, freq="yearly", next_due="2027-02-01", partner_name="Biztosító",
                       lines=[{"category_id": ids["home"], "amount": 48000}])
    ids["s_str"] = sch(name="Streaming", account_id=ids["eur"], amount=12.99, freq="monthly", next_due="2027-01-18", partner_name="Streaming",
                       lines=[{"category_id": ids["fun"], "cost_center_id": ids["cc_me"], "amount": 12.99}])
    ids["s_pay"] = c("schedule_save", {"schedule": {"name": "Fizetés", "kind": "income", "account_id": ids["bank"], "amount": 415500, "freq": "monthly", "interval_n": 1,
                                                    "next_due": "2027-02-05", "lines": [{"category_id": ids["pay"], "amount": 415500}]}})["id"]
    c("schedule_confirm", {"id": ids["s_net"], "date": "2026-12-30"})

    c("budget_save", {"budget": {"name": "Élelmezés", "amount": 60000, "category_ids": [ids["food"]]}})
    c("budget_save", {"budget": {"name": "Rezsi", "amount": 30000, "category_ids": [ids["util"]], "cost_center_ids": [ids["cc_home"]]}})
    c("budget_save", {"budget": {"name": "Autó", "amount": 20000, "category_ids": [ids["car"]]}})
    return ids


def snapshot(database, ids: dict) -> dict:
    """Mindaz, aminek verziók között változatlannak kell maradnia (időbélyegek nélkül)."""
    c = database.call
    boot = c("bootstrap")
    rep = lambda **k: c("report", {"date_from": "2026-10-01", "date_to": "2027-01-31", **k})  # noqa: E731
    tx_rows = [
        {k: t[k] for k in ("date", "time", "kind", "status", "account_id", "to_account_id", "amount", "to_amount", "orig_currency", "orig_amount",
                            "partner_name", "location_id", "note", "balance", "to_balance")}
        | {"lines": [{k: ln[k] for k in ("category_id", "cost_center_id", "amount", "note")} for ln in t["lines"]]}
        for t in c("tx_list", {"limit": 1000})
    ]
    sched = [
        {k: s[k] for k in ("name", "kind", "amount", "currency", "freq", "next_due", "due", "overdue", "active")} | {"pending": s["pending"][:4]}
        for s in c("schedule_list")
    ]
    return {
        "accounts": [{k: a[k] for k in ("name", "type", "currency", "opening_balance", "balance", "credit_limit")} for a in boot["accounts"]],
        "categories": [{k: x[k] for k in ("name", "label", "depth")} for x in boot["categories"]],
        "rates": boot["rates"],
        "summary": {k: boot["summary"][k] for k in ("totals", "total_all", "missing_rates", "due_count")},
        "summary_due": [{k: d[k] for k in ("name", "amount", "next_due")} for d in boot["summary"]["due"]],
        "budgets": [{k: b[k] for k in ("name", "amount", "spent", "projected", "status")} for b in boot["summary"]["budgets"]],
        "budgets_december": [{k: b[k] for k in ("name", "amount", "spent")} for b in c("budget_list", {"month": "2026-12"})],
        "tx": tx_rows,
        "schedules": sched,
        "forecast": c("forecast", {"until": "2027-03-31"}),
        "report_category": rep(group_by="category", kind="expense", currency="ALL"),
        "report_category_top": rep(group_by="category_top", kind="expense", currency="ALL"),
        "report_partner": rep(group_by="partner", kind="expense", currency="HUF"),
        "report_cost_center": rep(group_by="cost_center", kind="expense", currency="ALL"),
        "report_income": rep(group_by="category", kind="income", currency="ALL"),
        "report_monthly": c("report_monthly", {"group_by": "category_top", "date_from": "2026-10-01", "date_to": "2027-01-31", "currency": "ALL"}),
        "statement": c("statement", {"date_from": "2026-12-01", "date_to": "2026-12-31", "currency": "ALL"}),
        "history_bank": c("account_history", {"account_id": ids["bank"], "date_from": "2026-12-01"})["points"],
        "history_eur": c("account_history", {"account_id": ids["eur"]})["points"],
        "partner_defaults": c("partner_defaults", {"name": "Lidl"}),
        "export_lines": c("tx_export", {})["csv"].count("\r\n"),
    }
