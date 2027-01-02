"""Kétirányú kapcsolat a Rezsikövetővel: a fizetés ténye és napja mindkét helyen ugyanaz legyen.

Lekönyvelt számlánként (`ext_agreed`) megjegyezzük a két oldal legutóbb egyeztetett napját: a bizonylatét (`tx_on`) és a
Rezsikövetőben álló fizetését (`ext_on`). Ami ehhez képest változott, azt visszük át a másik oldalra; ha mindkettő, a
bizonylat az erősebb. Így nincs körbeküldés, és ami most nem küldhető el, az a következő egyeztetéskor megy.
"""

from __future__ import annotations

import re
from typing import Any

from ..core.exceptions import ValidationError
from .common import _from_minor
from .rezsi import CURRENCY

EXPECTED = re.compile(r"VE?-\d{4}-\d{2}(-\d{2})?(-\d+)?")  # a még meg nem érkezett számla azonosítója
SOURCE = "Rezsikövető"


class RezsiLink:
    """Mit kell a Rezsikövetőnek elküldeni, mit kell onnan átvezetni, és mi vár a felhasználó döntésére."""

    def _ext_bills(self) -> dict[str, dict[str, Any]]:
        """Minden ismert és várható számla a kulcsa szerint; `day`: a fizetés napja, None: kifizetetlen; `known`: biztos-e az állapota."""
        out = {}
        homes = (self._ext or {}).get("homes") or []
        for home in homes:
            for acc in home["accounts"]:
                prefix = f"{home['entry_id']}:{acc['sid']}:"
                for v in acc["expected"]:
                    if v.get("id"):
                        out[prefix + v["id"]] = {"number": v["id"], "amount": v["amount"], "name": v["name"] or acc["name"], "expected": True,
                                                 "known": True, "day": None, "prefix": prefix}
                for b in acc["bills"]:
                    out[prefix + b["number"]] = {**b, "name": b.get("name") or acc["name"], "known": b["state"] != "nincs_fizetendo",
                                                 "day": b["paid_on"] if b["state"] == "kifizetve" else None, "prefix": prefix}
        return out

    def _ext_booked_rows(self) -> dict[str, Any]:
        return {r["key"]: r for r in self._q(
            "SELECT b.key, b.tx_id, t.date, t.amount FROM ext_booked b JOIN transactions t ON t.id = b.tx_id")}

    def _ext_agreed(self) -> dict[str, Any]:
        return {r["key"]: r for r in self._q("SELECT * FROM ext_agreed")}

    def _ext_agree(self, key: str, **values: Any) -> None:
        self._conn.execute("INSERT OR IGNORE INTO ext_agreed (key) VALUES (?)", (key,))
        self._conn.execute(f"UPDATE ext_agreed SET {', '.join(f'{k}=?' for k in values)} WHERE key=?", (*values.values(), key))

    # ------------------------------------------------------ friss állapot átvezetése

    def _ext_reconcile(self) -> int:
        """Friss pillanatkép után: a Rezsikövetőben történt változások átvezetése. Vissza: hány dolog változott."""
        bills = self._ext_bills()
        changed = self._ext_arrived(bills)
        booked, agreed = self._ext_booked_rows(), self._ext_agreed()
        # Induláskor a Rezsikövető néhány másodpercig hiányos: csak annál a fióknál következtetünk, amelyik már becsül.
        loaded = {f"{h['entry_id']}:{a['sid']}" for h in self._ext["homes"] for a in h["accounts"] if a["expected"]}
        for key, tx in booked.items():
            bill, row = bills.get(key), agreed.get(key)
            account, _, number = key.rpartition(":")
            if not bill and account in loaded and EXPECTED.fullmatch(number):
                # Az előre kifizetett tétel jelölése megszűnt, és a becslése is más lett.
                bill = {"known": True, "day": None, "expected": True, "amount": _from_minor(tx["amount"])}
            if not bill or not bill["known"]:
                continue
            day = bill["day"]
            if row is None:  # a kapcsolat bevezetése előtti könyvelés: a mostani állapot a kiindulás
                self._ext_agree(key, tx_on=tx["date"], ext_on=day)
            elif day == tx["date"]:
                if (row["tx_on"], row["ext_on"], row["withdrawn"]) != (day, day, 0):
                    self._ext_agree(key, tx_on=day, ext_on=day, withdrawn=0)
                    changed += 1
            elif day == row["ext_on"] or tx["date"] != row["tx_on"]:
                continue  # ott nem változott, vagy itt (is) változott: azt küldjük
            elif day is None:
                self._ext_agree(key, ext_on=None, withdrawn=1)
                changed += 1
            else:
                before = self._tx_get(tx["tx_id"])
                self._conn.execute("UPDATE transactions SET date=? WHERE id=? OR voucher_for=?", (day, tx["tx_id"], tx["tx_id"]))
                self._ext_events += self._audit_after("tx_save", {"tx": {"id": tx["tx_id"]}}, {"id": tx["tx_id"]}, before, SOURCE)
                self._ext_agree(key, tx_on=day, ext_on=day, withdrawn=0)
                changed += 1
            if row is not None and row["prepaid"] and not bill.get("expected") and tx["amount"] == round(bill["amount"] * 100):
                self._ext_agree(key, prepaid=0)
        for key, row in agreed.items():
            bill = bills.get(key)
            # Törölt bizonylat, amelyet a Rezsikövető sem tud kifizetettnek: nincs mit egyeztetni.
            if key not in booked and (row["ext_on"] is None or (bill and bill["known"] and bill["day"] is None)):
                self._conn.execute("DELETE FROM ext_agreed WHERE key=?", (key,))
        return changed + self._ext_auto()

    def _ext_arrived(self, bills: dict[str, dict[str, Any]]) -> int:
        """Az előre kifizetett tétel számlája megérkezett: a könyvelése a számlához kerül."""
        moved = 0
        for key, bill in bills.items():
            old = bill["prefix"] + bill["was"] if bill.get("was") else key
            if old == key:
                continue
            for table in ("ext_booked", "ext_skipped", "ext_manual", "ext_agreed"):
                if not self._one(f"SELECT 1 FROM {table} WHERE key=?", (old,)):
                    continue
                if self._one(f"SELECT 1 FROM {table} WHERE key=?", (key,)):
                    self._conn.execute(f"DELETE FROM {table} WHERE key=?", (old,))
                else:
                    self._conn.execute(f"UPDATE {table} SET key=? WHERE key=?", (key, old))
                    moved += table == "ext_booked"
        return moved

    def _ext_auto(self) -> int:
        """A Rezsikövetőben frissen kifizetett számla bizonylata magától elkészül, ha a fiók besorolása már ismert."""
        setting = {r["key"]: r["value"] for r in self._q("SELECT key, value FROM settings WHERE key IN ('rezsi_auto', 'rezsi_link')")}
        waiting = [r for r in self._ext_rows(self._today()) if r["state"] == "paid"]
        if "rezsi_link" not in setting:
            # Bevezetéskor: ami már könyvelésre várt, azt nem könyveljük le a felhasználó tudta nélkül.
            self._conn.executemany("INSERT OR IGNORE INTO ext_manual (key) VALUES (?)", [(r["key"],) for r in waiting])
            self._conn.execute("INSERT INTO settings (key, value) VALUES ('rezsi_link', ?)", (self._today().isoformat(),))
            return 0
        if setting.get("rezsi_auto") == "0":
            return 0
        manual = {r["key"] for r in self._q("SELECT key FROM ext_manual")}
        links = {r["key"]: r for r in self._q(
            "SELECT l.* FROM ext_links l JOIN accounts a ON a.id = l.account_id JOIN categories c ON c.id = l.category_id"
            " WHERE a.archived = 0 AND a.currency = ? AND c.archived = 0", (CURRENCY,))}
        made = 0
        for r in waiting:
            link = links.get(r["link_key"])
            # A bevezetés előtt fizetett számla kézi marad: induláskor vagy másik háztartásra váltva később is előkerülhet.
            if not link or r["key"] in manual or r["forced"] or r["maybe"] or r["due"] < setting["rezsi_link"]:
                continue
            tx = {
                "kind": "expense", "date": r["due"], "account_id": link["account_id"], "partner_name": r["partner"], "amount": r["amount"],
                "note": r["name"] if r["name"] != r["partner"] else "",
                "lines": [{"category_id": link["category_id"], "cost_center_id": link["cost_center_id"], "amount": r["amount"]}],
            }
            result = self._tx_save(tx)
            self._conn.execute("INSERT OR REPLACE INTO ext_booked (key, tx_id) VALUES (?,?)", (r["key"], result["id"]))
            self._ext_agree(r["key"], tx_on=r["due"], ext_on=r["due"], withdrawn=0, prepaid=int(r["unbilled"]))
            self._ext_events += self._audit_after("tx_save", {"tx": tx}, result, None, SOURCE)
            made += 1
        return made

    # ------------------------------------------------------ küldés a Rezsikövetőnek

    def _ext_pending(self) -> list[dict[str, Any]]:
        """Amit a Rezsikövetőnek el kell küldeni: a fizetés napja, törölt bizonylatnál None."""
        if self._ext is None:
            return []
        bills, booked, agreed = self._ext_bills(), self._ext_booked_rows(), self._ext_agreed()
        days = {k: booked[k]["date"] for k, r in agreed.items() if k in booked and booked[k]["date"] != r["tx_on"]}
        days |= {k: None for k, r in agreed.items() if k not in booked and r["ext_on"]}
        out = []
        for key, day in days.items():
            if key.count(":") < 2:
                continue
            entry_id, sid, number = key.split(":", 2)
            bill = bills.get(key)
            out.append({
                "key": key, "entry_id": entry_id, "sid": sid, "number": number, "day": day,
                "expected": bool(bill.get("expected")) if bill else bool(EXPECTED.fullmatch(number)),
                "amount": _from_minor(booked[key]["amount"]) if key in booked else None,
            })
        return out

    def _ext_sent(self, key: str, day: str | None, ok: bool = True) -> dict[str, Any]:
        """Az elküldés eredménye. ok=False: a Rezsikövető végleg elutasította (pl. ott már nincs ilyen számla)."""
        if day is None:
            self._conn.execute("DELETE FROM ext_agreed WHERE key=?", (key,))
            # Ha a számla ott továbbra is kifizetett (pl. beszedés), a törölt bizonylatot nem készítjük el újra magunktól.
            self._conn.execute("INSERT OR IGNORE INTO ext_manual (key) VALUES (?)", (key,))
        elif ok:
            self._ext_agree(key, tx_on=day, ext_on=day, withdrawn=0)
        elif EXPECTED.fullmatch(key.split(":", 2)[-1]):
            # Közben megjött a számla, vagy eltűnt a becslés: a bizonylat újra szabad, a számlánál felajánljuk.
            self._conn.execute("DELETE FROM ext_agreed WHERE key=?", (key,))
            self._conn.execute("DELETE FROM ext_booked WHERE key=?", (key,))
        else:
            self._ext_agree(key, tx_on=day)
        return {"ok": True}

    # ------------------------------------------------------ a felhasználó döntései

    def _ext_notices(self) -> list[dict[str, Any]]:
        """withdrawn: a fizetést ott visszavonták, a bizonylat még megvan; amount: a számla más összegű, mint az előre fizetett."""
        bills, booked, out = self._ext_bills(), self._ext_booked_rows(), []
        for key, row in self._ext_agreed().items():
            bill, tx = bills.get(key), booked.get(key)
            if not tx or not (bill or row["withdrawn"]):
                continue
            bill = bill or {"name": "Előre kifizetett számla", "expected": True, "amount": _from_minor(tx["amount"])}
            info = {"key": key, "name": bill["name"], "number": "" if bill.get("expected") else bill["number"], "tx_id": tx["tx_id"],
                    "date": tx["date"], "amount": _from_minor(tx["amount"]), "bill_amount": bill["amount"]}
            if row["withdrawn"]:
                out.append({"kind": "withdrawn", **info})
            elif row["prepaid"] and not bill.get("expected") and tx["amount"] != round(bill["amount"] * 100):
                out.append({"kind": "amount", **info})
        return out

    def _ext_keep(self, key: str) -> dict[str, Any]:
        """A bizonylat marad: visszavont fizetésnél a Rezsikövető újra megkapja a napját, eltérő összegnél a kérdés lezárul."""
        row = self._one("SELECT withdrawn FROM ext_agreed WHERE key=?", (key,))
        if not row:
            raise ValidationError("Ez a tétel már rendeződött.")
        if row["withdrawn"]:
            self._ext_agree(key, tx_on=None, withdrawn=0)
        else:
            self._ext_agree(key, prepaid=0)
        return {"ok": True}
