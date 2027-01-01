"""A Rezsikövetőből átvett számlák könyvelési állapota."""

from __future__ import annotations

from typing import Any

from ..core.exceptions import ValidationError


class Rezsi:
    """A Rezsikövetőből átvett számlák könyvelési állapota."""

    # ------------------------------------------- külső fizetendők (Rezsikövető)

    def _ext_state(self) -> dict[str, Any]:
        """Mely külső (Rezsikövető-) számlák vannak már lekönyvelve, és fiókonként a megjegyzett besorolás."""
        return {
            "booked": {r["key"]: r["tx_id"] for r in self._q("SELECT key, tx_id FROM ext_booked")},
            "links": {
                r["key"]: {
                    "account_id": r["account_id"],
                    "category_id": r["category_id"],
                    "cost_center_id": r["cost_center_id"],
                }
                for r in self._q("SELECT * FROM ext_links")
            },
        }

    def _ext_book(self, key: str, tx_id: int, link_key: str | None = None) -> dict[str, Any]:
        """Egy külső számla összekötése a belőle készült bizonylattal.

        A fiókhoz (link_key) megjegyezzük a bizonylat számláját, kategóriáját és költséghelyét,
        hogy a következő alkalommal már előre ki legyen töltve.
        """
        key = (key or "").strip()
        if not key:
            raise ValidationError("Hiányzik a külső számla azonosítója.")
        row = self._one("SELECT account_id FROM transactions WHERE id=?", (int(tx_id),))
        if not row:
            raise ValidationError("A bizonylat nem található.")
        self._conn.execute(
            "INSERT OR REPLACE INTO ext_booked (key, tx_id) VALUES (?,?)", (key, int(tx_id))
        )
        if link_key:
            line = self._one(
                "SELECT category_id, cost_center_id FROM lines WHERE transaction_id=? ORDER BY id LIMIT 1",
                (int(tx_id),),
            )
            self._conn.execute(
                "INSERT OR REPLACE INTO ext_links (key, account_id, category_id, cost_center_id)"
                " VALUES (?,?,?,?)",
                (
                    link_key,
                    row["account_id"],
                    line["category_id"] if line else None,
                    line["cost_center_id"] if line else None,
                ),
            )
        return {"ok": True}
