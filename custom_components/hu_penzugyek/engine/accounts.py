"""Számlák és egyenlegük."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from ..core.exceptions import ValidationError
from .common import ACCOUNT_TYPES, _from_minor, _opt_int, _parse_date, _sort_key, _to_minor


class Accounts:
    """Számlák és egyenlegük."""

    # ---------------------------------------------------------------- számlák

    def _accounts(self) -> list[dict[str, Any]]:
        rows = self._q(
            """
            SELECT a.id, a.name, a.type, a.archived, a.opening_balance, a.currency,
                a.credit_limit, a.info, a.position,
                (SELECT MAX(date) FROM transactions
                 WHERE account_id = a.id OR to_account_id = a.id) AS last_date,
                a.opening_balance
                + COALESCE((SELECT SUM(CASE kind WHEN 'income' THEN amount ELSE -amount END)
                            FROM transactions WHERE account_id = a.id), 0)
                + COALESCE((SELECT SUM(COALESCE(to_amount, amount)) FROM transactions
                            WHERE kind = 'transfer' AND to_account_id = a.id), 0) AS balance
            FROM accounts a ORDER BY a.archived, a.position, a.name COLLATE NOCASE
            """
        )
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "type": r["type"],
                "currency": r["currency"],
                "archived": bool(r["archived"]),
                "opening_balance": _from_minor(r["opening_balance"]),
                "balance": _from_minor(r["balance"]),
                "credit_limit": _from_minor(r["credit_limit"]),
                "info": r["info"],
                "last_date": r["last_date"],
            }
            for r in sorted(rows, key=lambda r: (r["archived"], r["position"], _sort_key(r["name"])))
        ]

    def _account_currency(self, account_id: int) -> str:
        row = self._one("SELECT currency FROM accounts WHERE id=?", (account_id,))
        if not row:
            raise ValidationError("A megadott számla nem létezik.")
        return row["currency"]

    def _account_save(
        self,
        name: str,
        id: int | None = None,
        type: str = "bank",
        opening_balance: Any = 0,
        archived: bool = False,
        currency: str | None = None,
        credit_limit: Any = 0,
        info: str | None = None,
    ) -> dict[str, Any]:
        name = (name or "").strip()
        if not name:
            raise ValidationError("A számla neve kötelező.")
        limit = abs(_to_minor(credit_limit or 0))
        info = (info or "").strip()
        if type not in ACCOUNT_TYPES:
            raise ValidationError("Érvénytelen számlatípus.")
        currency = (currency or self._currency).strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValidationError("A pénznem hárombetűs kód legyen (pl. HUF, EUR).")
        args = (name, type, _to_minor(opening_balance), int(bool(archived)), currency, limit, info)
        if id:
            old = self._one("SELECT currency FROM accounts WHERE id=?", (int(id),))
            if old and old["currency"] != currency:
                used = self._one(
                    "SELECT COUNT(*) AS n FROM transactions WHERE account_id=:i OR to_account_id=:i",
                    {"i": int(id)},
                )["n"]
                if used:
                    raise ValidationError(
                        "A pénznem nem módosítható, mert a számlán már van könyvelt tétel."
                    )
            self._conn.execute(
                "UPDATE accounts SET name=?, type=?, opening_balance=?, archived=?, currency=?,"
                " credit_limit=?, info=? WHERE id=?",
                (*args, int(id)),
            )
            return {"id": int(id)}
        cur = self._conn.execute(
            "INSERT INTO accounts (name, type, opening_balance, archived, currency,"
            " credit_limit, info) VALUES (?,?,?,?,?,?,?)",
            args,
        )
        # Ha már van saját sorrend, az új számla a végére kerül (különben névsor szerint áll be).
        self._conn.execute(
            "UPDATE accounts SET position = (SELECT CASE WHEN MAX(position) > 0 THEN MAX(position) + 1 ELSE 0 END FROM accounts)"
            " WHERE id = ?",
            (cur.lastrowid,),
        )
        return {"id": cur.lastrowid}

    def _account_order(self, ids: list[Any] | None = None) -> dict[str, Any]:
        """A számlák saját sorrendje. Üres listával visszaáll a névsor."""
        ids = [int(i) for i in (ids or [])]
        if not ids:
            self._conn.execute("UPDATE accounts SET position = 0")
            return {"ok": True, "custom": False}
        known = [a["id"] for a in self._accounts()]
        if len(set(ids)) != len(ids) or not set(ids) <= set(known):
            raise ValidationError("A sorrendben ismeretlen vagy ismétlődő számla szerepel.")
        rest = [i for i in known if i not in set(ids)]  # a listából kimaradtak a végére, az eddigi sorrendjükben
        for position, account_id in enumerate(ids + rest, start=1):
            self._conn.execute("UPDATE accounts SET position = ? WHERE id = ?", (position, account_id))
        return {"ok": True, "custom": True}

    def _account_delete(self, id: int) -> dict[str, Any]:
        used = self._one(
            """SELECT (SELECT COUNT(*) FROM transactions WHERE account_id=:i OR to_account_id=:i)
                    + (SELECT COUNT(*) FROM schedules WHERE account_id=:i OR to_account_id=:i) AS n""",
            {"i": int(id)},
        )["n"]
        if used:
            self._conn.execute("UPDATE accounts SET archived=1 WHERE id=?", (int(id),))
            return {"archived": True}
        self._conn.execute("DELETE FROM accounts WHERE id=?", (int(id),))
        return {"archived": False}

    def _account_history(self, account_id: Any, date_from: str | None = None, date_to: str | None = None) -> dict[str, Any]:
        """Egy számla napi záróegyenlegei a megadott naptól a záró napig, ennek híján máig (grafikonhoz).

        Az első pont az időszak előtti nap záróegyenlege; utána csak a mozgásos napok szerepelnek.
        """
        acc = _opt_int(account_id)
        row = self._one("SELECT name, currency, opening_balance FROM accounts WHERE id=?", (acc,))
        if not row:
            raise ValidationError("A megadott számla nem létezik.")
        today = self._today()
        moves = """
            SELECT date, CASE kind WHEN 'income' THEN amount ELSE -amount END AS delta
            FROM transactions WHERE account_id = :acc
            UNION ALL
            SELECT date, COALESCE(to_amount, amount) FROM transactions
            WHERE kind = 'transfer' AND to_account_id = :acc
        """
        first = self._one(f"SELECT MIN(date) AS d FROM ({moves})", {"acc": acc})["d"]
        if date_from:
            start = _parse_date(date_from)
        else:
            start = date.fromisoformat(first) if first else today
        end = _parse_date(date_to) if date_to else None
        start = min(start, today, end or today)
        upto = end.isoformat() if end else "9999-12-31"
        before = self._one(
            f"SELECT COALESCE(SUM(delta), 0) AS v FROM ({moves}) WHERE date < :start",
            {"acc": acc, "start": start.isoformat()},
        )["v"]
        balance = row["opening_balance"] + before
        points = [{"date": (start - timedelta(days=1)).isoformat(), "balance": _from_minor(balance)}]
        for r in self._q(
            f"SELECT date, SUM(delta) AS v FROM ({moves}) WHERE date >= :start AND date <= :upto GROUP BY date ORDER BY date",
            {"acc": acc, "start": start.isoformat(), "upto": upto},
        ):
            balance += r["v"]
            points.append({"date": r["date"], "balance": _from_minor(balance)})
        final = min(end or today, today).isoformat()
        if points[-1]["date"] < final:
            points.append({"date": final, "balance": points[-1]["balance"]})
        return {"account_id": acc, "name": row["name"], "currency": row["currency"],
                "first_date": first, "points": points}
