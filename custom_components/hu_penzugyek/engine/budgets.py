"""Költségkeretek."""

from __future__ import annotations

import calendar
import json
from typing import Any

from ..core.exceptions import ValidationError
from .common import (
    _CONVERT,
    _REPORT_FROM,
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
        tételek + az eseti (nem ütemezésből származó) költés napi üteme a hátralévő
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
            cc_where = f" AND l.cost_center_id IN ({','.join('?' * len(cc_ids))})" if cc_ids else ""
            spent = adhoc = 0
            if covered:
                marks = ",".join("?" * len(covered))
                for r in self._q(
                    f"SELECT t.schedule_id IS NOT NULL AS scheduled, SUM({_CONVERT}) AS total"
                    f" {_REPORT_FROM} WHERE t.kind = 'expense' AND t.date >= ? AND t.date <= ?"
                    f" AND l.category_id IN ({marks}){cc_where} GROUP BY scheduled",
                    [self._currency, first.isoformat(), last.isoformat(), *covered, *cc_ids],
                ):
                    total = round(r["total"] or 0)
                    spent += total
                    if not r["scheduled"]:
                        adhoc += total
            planned = round(
                sum(
                    amt
                    for cat, cc, amt in planned_lines
                    if cat in covered and (not cc_ids or cc in cc_ids)
                )
            )
            pace = round(adhoc / elapsed * (days - elapsed)) if is_current and elapsed else 0
            projected = spent + planned + max(pace, 0)
            limit = bud["amount"]
            status = "over" if spent > limit else "warn" if projected > limit else "ok"
            out.append(
                {
                    "id": bud["id"],
                    "name": bud["name"],
                    "amount": _from_minor(limit),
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
        if bid:
            self._conn.execute(
                "UPDATE budgets SET name=?, amount=?, archived=? WHERE id=?",
                (name, amount, archived, bid),
            )
            self._conn.execute("DELETE FROM budget_categories WHERE budget_id=?", (bid,))
            self._conn.execute("DELETE FROM budget_cost_centers WHERE budget_id=?", (bid,))
        else:
            bid = self._conn.execute(
                "INSERT INTO budgets (name, amount, archived) VALUES (?,?,?)",
                (name, amount, archived),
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
