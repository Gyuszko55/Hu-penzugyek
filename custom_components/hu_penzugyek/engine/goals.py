"""Megtakarítási célok."""

from __future__ import annotations

from typing import Any

from ..core.exceptions import ValidationError
from .common import _from_minor, _opt_int, _parse_date, _sort_key, _to_minor


class Goals:
    """Megtakarítási célok: célösszeg, határidő, és hogy hol tart.

    A cél köthető egy számlához (ekkor a számla egyenlege a megtakarított összeg), vagy kézzel
    vezethető, mennyi gyűlt össze.
    """

    def _goal_list(self) -> list[dict[str, Any]]:
        today = self._today()
        accounts = {a["id"]: a for a in self._accounts()}
        out = []
        for g in self._q("SELECT * FROM goals ORDER BY archived, name COLLATE NOCASE"):
            account = accounts.get(g["account_id"])
            current = round(account["balance"] * 100) if account else g["saved"]
            remaining = max(g["target"] - current, 0)
            months_left = monthly = None
            if g["target_date"]:
                due = _parse_date(g["target_date"], "határidő")
                months_left = max((due.year - today.year) * 12 + due.month - today.month, 0)
                # A hátralévő hónapokba az aktuális is beleszámít, ha a határidő még nem múlt el.
                periods = months_left + (1 if due >= today else 0)
                monthly = -(-remaining // periods) if periods and remaining else 0
            out.append(
                {
                    "id": g["id"],
                    "name": g["name"],
                    "target": _from_minor(g["target"]),
                    "currency": account["currency"] if account else self._currency,
                    "account_id": g["account_id"],
                    "account_name": account["name"] if account else None,
                    "saved": _from_minor(g["saved"]),
                    "current": _from_minor(current),
                    "remaining": _from_minor(remaining),
                    "percent": min(round(current / g["target"] * 100), 100) if current > 0 else 0,
                    "done": current >= g["target"],
                    "target_date": g["target_date"],
                    "months_left": months_left,
                    "overdue": bool(g["target_date"]) and g["target_date"] < today.isoformat() and current < g["target"],
                    "monthly_needed": _from_minor(monthly) if monthly is not None else None,
                    "note": g["note"],
                    "archived": bool(g["archived"]),
                }
            )
        out.sort(key=lambda g: (g["archived"], _sort_key(g["name"])))
        return out

    def _goal_save(self, goal: dict[str, Any]) -> dict[str, Any]:
        name = (goal.get("name") or "").strip()
        if not name:
            raise ValidationError("A cél neve kötelező.")
        target = _to_minor(goal.get("target"))
        if target <= 0:
            raise ValidationError("A célösszegnek nullánál nagyobbnak kell lennie.")
        account_id = _opt_int(goal.get("account_id"))
        if account_id and not self._one("SELECT 1 FROM accounts WHERE id=?", (account_id,)):
            raise ValidationError("A megadott számla nem létezik.")
        saved = 0 if account_id else _to_minor(goal.get("saved") or 0)
        if saved < 0:
            raise ValidationError("A megtakarított összeg nem lehet negatív.")
        target_date = str(goal.get("target_date") or "").strip()
        if target_date:
            _parse_date(target_date, "határidő")
        values = (name, target, account_id, saved, target_date, (goal.get("note") or "").strip(), int(bool(goal.get("archived"))))
        gid = _opt_int(goal.get("id"))
        if gid:
            if not self._one("SELECT 1 FROM goals WHERE id=?", (gid,)):
                raise ValidationError("A cél nem található.")
            self._conn.execute(
                "UPDATE goals SET name=?, target=?, account_id=?, saved=?, target_date=?, note=?, archived=? WHERE id=?",
                (*values, gid),
            )
        else:
            gid = self._conn.execute(
                "INSERT INTO goals (name, target, account_id, saved, target_date, note, archived) VALUES (?,?,?,?,?,?,?)",
                values,
            ).lastrowid
        return {"id": gid}

    def _goal_delete(self, id: int) -> dict[str, Any]:
        self._conn.execute("DELETE FROM goals WHERE id=?", (int(id),))
        return {"ok": True}
