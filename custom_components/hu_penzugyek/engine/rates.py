"""Árfolyamok."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from ..core import money
from ..core.exceptions import ValidationError
from .common import _parse_date


class Rates:
    """Árfolyamok."""

    # ------------------------------------------------------------- árfolyamok

    def _rate_list(self) -> list[dict[str, Any]]:
        return [
            {"id": r["id"], "currency": r["currency"], "date": r["date"], "rate": r["rate"]}
            for r in self._q("SELECT * FROM rates ORDER BY date DESC, currency")
        ]

    def _latest_rates(self) -> dict[str, float]:
        """Pénznemenként a legfrissebb árfolyam (1 egység hány fő pénznem)."""
        out: dict[str, float] = {}
        for r in self._q("SELECT currency, rate FROM rates ORDER BY date"):
            out[r["currency"]] = r["rate"]
        return out

    def _missing_rates(self) -> list[str]:
        rows = self._q(
            "SELECT DISTINCT currency FROM accounts WHERE currency != ?"
            " AND currency NOT IN (SELECT currency FROM rates) ORDER BY currency",
            (self._currency,),
        )
        return [r["currency"] for r in rows]

    def _rate_save(self, currency: str, date: str, rate: Any, id: int | None = None) -> dict[str, Any]:
        currency = (currency or "").strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValidationError("A pénznem hárombetűs kód legyen (pl. EUR).")
        if currency == self._currency:
            raise ValidationError("A fő pénznemhez nem kell árfolyam.")
        try:
            value = float(money.to_decimal(rate))
        except (TypeError, ValueError) as err:
            raise ValidationError("Érvénytelen árfolyam.") from err
        if value <= 0:
            raise ValidationError("Az árfolyamnak nullánál nagyobbnak kell lennie.")
        day = _parse_date(date).isoformat()
        if id:
            self._conn.execute("DELETE FROM rates WHERE id=?", (int(id),))
        self._conn.execute(
            "INSERT OR REPLACE INTO rates (currency, date, rate) VALUES (?,?,?)",
            (currency, day, value),
        )
        return {"ok": True}

    def _rate_delete(self, id: int) -> dict[str, Any]:
        self._conn.execute("DELETE FROM rates WHERE id=?", (int(id),))
        return {"ok": True}
