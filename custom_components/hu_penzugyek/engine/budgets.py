"""Költségkeretek."""

from __future__ import annotations

import calendar
import json
from datetime import date
from typing import Any

from ..core.exceptions import ValidationError
from .common import (
    _CONVERT,
    _REPORT_FROM,
    _add_months,
    _from_minor,
    _opt_int,
    _parse_date,
    _sort_key,
    _to_minor,
)


class Budgets:
    """Költségkeretek."""

    # ---------------------------------------------------------- költségvetés

    def _budget_list(self, month: str | None = None) -> list[dict[str, Any]]:
        """Havi keretek az adott hónap költésével és a várható hó végi összeggel.

        A várható összeg: az eddigi költés + a hónapban még esedékes ütemezett
        tételek és Rezsikövető-számlák + az eseti (nem ezekből származó) költés napi üteme a hátralévő
        napokra. Így a havonta egyszer fizetett rezsi nem torzítja az előrejelzést.
        """
        today = self._today()
        first = _parse_date(f"{month}-01", "hónap") if month else today.replace(day=1)
        days = calendar.monthrange(first.year, first.month)[1]
        last = first.replace(day=days)
        is_current = first <= today <= last
        elapsed = today.day if is_current else days
        info = self._cat_info()
        latest = self._latest_rates()

        cc_names = {r["id"]: r["name"] for r in self._q("SELECT id, name FROM cost_centers")}
        planned_lines: list[tuple[int | None, int | None, float]] = []
        if is_current:
            for sch in self._q(
                "SELECT s.*, a.currency AS currency FROM schedules s"
                " JOIN accounts a ON a.id = s.account_id WHERE s.active = 1 AND s.kind = 'expense'"
                " AND NOT (s.ext_covered = 1 AND s.ext_force = 0)"
            ):
                rate = 1.0 if sch["currency"] == self._currency else latest.get(sch["currency"])
                if rate is None:
                    continue
                for _occ in self._pending(sch, last):
                    for ln in json.loads(sch["lines"]):
                        planned_lines.append(
                            (ln.get("category_id"), ln.get("cost_center_id"), ln["amount"] * rate)
                        )
            # A Rezsikövető még le nem könyvelt számlái (a párosított ütemezések helyett).
            planned_lines += self._ext_planned(first, last)

        out = []
        for bud in self._q("SELECT * FROM budgets ORDER BY archived, name COLLATE NOCASE"):
            cat_ids = [
                r["category_id"]
                for r in self._q(
                    "SELECT category_id FROM budget_categories WHERE budget_id = ?", (bud["id"],)
                )
            ]
            covered = set(self._cat_descendants(cat_ids))
            # Költséghely-szűrő: üres lista = minden költséghely (a megadatlan is).
            cc_ids = [
                r["cost_center_id"]
                for r in self._q(
                    "SELECT cost_center_id FROM budget_cost_centers WHERE budget_id = ?",
                    (bud["id"],),
                )
            ]
            spent, adhoc = self._budget_spent(covered, cc_ids, first, last)
            # Áthozott maradvány: a kezdő hónaptól az előző hónapig a keret és a költés különbsége
            # (túlköltés esetén negatív, tehát a következő hónap keretét csökkenti).
            carried = 0
            start = bud["rollover_from"] if bud["rollover"] else ""
            if start and start < first.strftime("%Y-%m"):
                cursor = _parse_date(f"{start}-01", "hónap")
                for _ in range(120):
                    if cursor >= first:
                        break
                    month_last = cursor.replace(day=calendar.monthrange(cursor.year, cursor.month)[1])
                    carried += bud["amount"] - self._budget_spent(covered, cc_ids, cursor, month_last)[0]
                    cursor = _add_months(cursor, 1, 1)
            planned = round(
                sum(
                    amt
                    for cat, cc, amt in planned_lines
                    if cat in covered and (not cc_ids or cc in cc_ids)
                )
            )
            pace = round(adhoc / elapsed * (days - elapsed)) if is_current and elapsed else 0
            projected = spent + planned + max(pace, 0)
            limit = bud["amount"] + carried
            status = "over" if spent > limit else "warn" if projected > limit else "ok"
            out.append(
                {
                    "id": bud["id"],
                    "name": bud["name"],
                    "amount": _from_minor(bud["amount"]),
                    "rollover": bool(bud["rollover"]),
                    "rollover_from": bud["rollover_from"],
                    "carried": _from_minor(carried),
                    "available": _from_minor(limit),
                    "archived": bool(bud["archived"]),
                    "category_ids": cat_ids,
                    "categories": [info[c]["path"] for c in cat_ids if c in info],
                    "cost_center_ids": cc_ids,
                    "cost_centers": [cc_names[c] for c in cc_ids if c in cc_names],
                    "month": first.strftime("%Y-%m"),
                    "spent": _from_minor(spent),
                    "planned": _from_minor(planned),
                    "projected": _from_minor(projected),
                    "remaining": _from_minor(limit - spent),
                    "status": status,
                }
            )
        out.sort(key=lambda b: (b["archived"], _sort_key(b["name"])))
        return out

    def _budget_spent(self, covered: set[int], cc_ids: list[int], first: date, last: date) -> tuple[int, int]:
        """A keret kategóriáira (és költséghelyeire) eső költés egy időszakban: (összes, ebből eseti)."""
        spent = adhoc = 0
        if covered:
            marks = ",".join("?" * len(covered))
            cc_where = f" AND l.cost_center_id IN ({','.join('?' * len(cc_ids))})" if cc_ids else ""
            for r in self._q(
                f"SELECT (t.schedule_id IS NOT NULL OR t.id IN (SELECT tx_id FROM ext_booked)) AS scheduled, SUM({_CONVERT}) AS total"
                f" {_REPORT_FROM} WHERE t.kind = 'expense' AND t.date >= ? AND t.date <= ?"
                f" AND l.category_id IN ({marks}){cc_where} GROUP BY scheduled",
                [self._currency, first.isoformat(), last.isoformat(), *covered, *cc_ids],
            ):
                total = round(r["total"] or 0)
                spent += total
                if not r["scheduled"]:
                    adhoc += total
        return spent, adhoc

    def _budget_save(self, budget: dict[str, Any]) -> dict[str, Any]:
        name = (budget.get("name") or "").strip()
        if not name:
            raise ValidationError("A keret neve kötelező.")
        amount = _to_minor(budget.get("amount"))
        if amount <= 0:
            raise ValidationError("A keret összegének nullánál nagyobbnak kell lennie.")
        cat_ids = sorted({int(c) for c in (budget.get("category_ids") or []) if _opt_int(c)})
        if not cat_ids:
            raise ValidationError("Legalább egy kategóriát válassz a kerethez.")
        cc_ids = sorted({int(c) for c in (budget.get("cost_center_ids") or []) if _opt_int(c)})
        archived = int(bool(budget.get("archived")))
        bid = _opt_int(budget.get("id"))
        rollover = int(bool(budget.get("rollover")))
        # Az átvitel attól a hónaptól számít, amikor bekapcsolták (vagy a megadott hónaptól).
        start = str(budget.get("rollover_from") or "").strip()
        if rollover:
            if start:
                _parse_date(f"{start}-01", "hónap")
            else:
                old = self._one("SELECT rollover, rollover_from FROM budgets WHERE id=?", (bid,)) if bid else None
                start = old["rollover_from"] if old and old["rollover"] and old["rollover_from"] else self._today().strftime("%Y-%m")
        else:
            start = ""
        if bid:
            self._conn.execute(
                "UPDATE budgets SET name=?, amount=?, archived=?, rollover=?, rollover_from=? WHERE id=?",
                (name, amount, archived, rollover, start, bid),
            )
            self._conn.execute("DELETE FROM budget_categories WHERE budget_id=?", (bid,))
            self._conn.execute("DELETE FROM budget_cost_centers WHERE budget_id=?", (bid,))
        else:
            bid = self._conn.execute(
                "INSERT INTO budgets (name, amount, archived, rollover, rollover_from) VALUES (?,?,?,?,?)",
                (name, amount, archived, rollover, start),
            ).lastrowid
        self._conn.executemany(
            "INSERT INTO budget_categories (budget_id, category_id) VALUES (?,?)",
            [(bid, c) for c in cat_ids],
        )
        self._conn.executemany(
            "INSERT INTO budget_cost_centers (budget_id, cost_center_id) VALUES (?,?)",
            [(bid, c) for c in cc_ids],
        )
        return {"id": bid}

    def _budget_delete(self, id: int) -> dict[str, Any]:
        self._conn.execute("DELETE FROM budget_categories WHERE budget_id=?", (int(id),))
        self._conn.execute("DELETE FROM budget_cost_centers WHERE budget_id=?", (int(id),))
        self._conn.execute("DELETE FROM budgets WHERE id=?", (int(id),))
        return {"ok": True}
