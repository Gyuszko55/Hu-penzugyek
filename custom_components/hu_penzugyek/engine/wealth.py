"""Vagyon: eszközök és kötelezettségek időszakos értékelése, nettó vagyon."""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any

from ..core.exceptions import ValidationError
from .common import _add_months, _from_minor, _opt_int, _parse_date, _sort_key, _to_minor

ASSET_KINDS = ("real_estate", "vehicle", "investment", "valuable", "other")
LIABILITY_KINDS = ("mortgage", "loan", "debt", "other")


class Wealth:
    """Eszközök (ingatlan, jármű, befektetés) és kötelezettségek (hitel, tartozás) értéke.

    Az érték változása nem bevétel és nem kiadás: külön, dátumozott értékelésként rögzül.
    A számlák egyenlege (a hitelkártya tartozása is) már a számlák között szerepel – ide csak az
    kerül, ami nem számla, különben kétszer számolnánk.
    """

    def _wealth_list(self) -> list[dict[str, Any]]:
        out = []
        for item in self._q("SELECT * FROM wealth_items ORDER BY side, name COLLATE NOCASE"):
            values = self._q("SELECT id, date, value FROM wealth_values WHERE item_id=? ORDER BY date DESC, id DESC", (item["id"],))
            latest = values[0] if values else None
            previous = values[1] if len(values) > 1 else None
            out.append(
                {
                    "id": item["id"], "name": item["name"], "side": item["side"], "kind": item["kind"], "currency": item["currency"],
                    "note": item["note"], "archived": bool(item["archived"]),
                    "value": _from_minor(latest["value"]) if latest else None,
                    "value_date": latest["date"] if latest else None,
                    "previous": _from_minor(previous["value"]) if previous else None,
                    "previous_date": previous["date"] if previous else None,
                    "change": _from_minor(latest["value"] - previous["value"]) if previous else None,
                    "history": [{"id": v["id"], "date": v["date"], "value": _from_minor(v["value"])} for v in values[:24]],
                }
            )
        out.sort(key=lambda i: (i["archived"], i["side"], _sort_key(i["name"])))
        return out

    def _wealth_save(self, item: dict[str, Any]) -> dict[str, Any]:
        """Eszköz vagy kötelezettség mentése; ha érték is jön, az új értékelésként rögzül."""
        name = (item.get("name") or "").strip()
        if not name:
            raise ValidationError("A megnevezés kötelező.")
        side = item.get("side")
        if side not in ("asset", "liability"):
            raise ValidationError("Add meg, hogy eszköz vagy kötelezettség.")
        kinds = ASSET_KINDS if side == "asset" else LIABILITY_KINDS
        kind = item.get("kind") or "other"
        if kind not in kinds:
            raise ValidationError("Ismeretlen típus.")
        currency = str(item.get("currency") or self._currency).strip().upper()
        if len(currency) != 3 or not currency.isalpha():
            raise ValidationError("A pénznem hárombetűs kód legyen (pl. EUR).")
        ident = _opt_int(item.get("id"))
        values = (name, side, kind, currency, (item.get("note") or "").strip(), int(bool(item.get("archived"))))
        clash = self._one("SELECT id FROM wealth_items WHERE name = ? COLLATE NOCASE AND id IS NOT ?", (name, ident))
        if clash:
            raise ValidationError("Ilyen néven már van tétel.")
        if ident:
            if not self._one("SELECT 1 FROM wealth_items WHERE id=?", (ident,)):
                raise ValidationError("A tétel nem található.")
            self._conn.execute("UPDATE wealth_items SET name=?, side=?, kind=?, currency=?, note=?, archived=? WHERE id=?", (*values, ident))
        else:
            ident = self._conn.execute("INSERT INTO wealth_items (name, side, kind, currency, note, archived) VALUES (?,?,?,?,?,?)", values).lastrowid
        if item.get("value") not in (None, ""):
            self._wealth_value_save(ident, item.get("value"), item.get("value_date"))
        elif not self._one("SELECT 1 FROM wealth_values WHERE item_id=?", (ident,)):
            raise ValidationError("Add meg a jelenlegi értéket.")
        return {"id": ident}

    def _wealth_value_save(self, item_id: int, value: Any, date: str | None = None) -> dict[str, Any]:
        """Értékelés rögzítése egy napra (ugyanarra a napra újra mentve felülírja)."""
        if not self._one("SELECT 1 FROM wealth_items WHERE id=?", (int(item_id),)):
            raise ValidationError("A tétel nem található.")
        minor = _to_minor(value)
        if minor < 0:
            raise ValidationError("Az érték nem lehet negatív (a tartozást is pozitív számmal add meg).")
        day = _parse_date(date).isoformat() if date else self._today().isoformat()
        self._conn.execute(
            "INSERT INTO wealth_values (item_id, date, value) VALUES (?,?,?)"
            " ON CONFLICT(item_id, date) DO UPDATE SET value = excluded.value",
            (int(item_id), day, minor),
        )
        return {"ok": True, "date": day}

    def _wealth_value_delete(self, id: int) -> dict[str, Any]:
        row = self._one("SELECT item_id FROM wealth_values WHERE id=?", (int(id),))
        if not row:
            raise ValidationError("Az értékelés nem található.")
        if self._one("SELECT COUNT(*) FROM wealth_values WHERE item_id=?", (row["item_id"],))[0] <= 1:
            raise ValidationError("Az utolsó értékelés nem törölhető – töröld inkább magát a tételt.")
        self._conn.execute("DELETE FROM wealth_values WHERE id=?", (int(id),))
        return {"ok": True}

    def _wealth_delete(self, id: int) -> dict[str, Any]:
        self._conn.execute("DELETE FROM wealth_items WHERE id=?", (int(id),))
        return {"ok": True}

    # ----------------------------------------------------------------- nettó vagyon

    def _rate_on(self, currency: str, day: str, cache: dict[str, list[tuple[str, float]]]) -> float | None:
        """1 egység hány fő pénznem az adott napon (az addigi legutóbbi, ennek híján a legkorábbi árfolyam)."""
        if currency == self._currency:
            return 1.0
        if currency not in cache:
            cache[currency] = [(r["date"], r["rate"]) for r in self._q("SELECT date, rate FROM rates WHERE currency=? ORDER BY date", (currency,))]
        rates = cache[currency]
        if not rates:
            return None
        best = rates[0][1]
        for when, rate in rates:
            if when > day:
                break
            best = rate
        return best

    def _net_worth_on(self, day: date, cache: dict[str, list[tuple[str, float]]]) -> dict[str, Any]:
        """Vagyon egy adott nap végén, a fő pénznemben: számlák + eszközök − kötelezettségek."""
        iso = day.isoformat()
        missing: set[str] = set()

        def convert(minor: int, currency: str) -> float:
            rate = self._rate_on(currency, iso, cache)
            if rate is None:
                missing.add(currency)
                return 0.0
            return minor * rate

        accounts = 0.0
        for r in self._q(
            """SELECT a.currency, a.opening_balance
                 + COALESCE((SELECT SUM(CASE t.kind WHEN 'income' THEN t.amount ELSE -t.amount END)
                             FROM transactions t WHERE t.account_id = a.id AND t.date <= :day), 0)
                 + COALESCE((SELECT SUM(COALESCE(t.to_amount, t.amount))
                             FROM transactions t WHERE t.kind = 'transfer' AND t.to_account_id = a.id AND t.date <= :day), 0) AS balance
               FROM accounts a""",
            {"day": iso},
        ):
            accounts += convert(r["balance"], r["currency"])
        sides = {"asset": 0.0, "liability": 0.0}
        for r in self._q(
            """SELECT i.side, i.currency,
                      (SELECT v.value FROM wealth_values v WHERE v.item_id = i.id AND v.date <= :day ORDER BY v.date DESC, v.id DESC LIMIT 1) AS value
               FROM wealth_items i WHERE i.archived = 0""",
            {"day": iso},
        ):
            if r["value"] is not None:
                sides[r["side"]] += convert(r["value"], r["currency"])
        net = accounts + sides["asset"] - sides["liability"]
        return {
            "date": iso,
            "accounts": _from_minor(round(accounts)),
            "assets": _from_minor(round(sides["asset"])),
            "liabilities": _from_minor(round(sides["liability"])),
            "net": _from_minor(round(net)),
            "missing_rates": sorted(missing),
        }

    def _net_worth(self, months: int = 12) -> dict[str, Any]:
        """A mai nettó vagyon és a havi alakulása (minden hónap utolsó napján, az akkori árfolyamon)."""
        months = min(max(int(months), 1), 120)
        today = self._today()
        cache: dict[str, list[tuple[str, float]]] = {}
        now = self._net_worth_on(today, cache)
        history = []
        cursor = _add_months(today.replace(day=1), -(months - 1), 1)
        while cursor <= today:
            last = cursor.replace(day=calendar.monthrange(cursor.year, cursor.month)[1])
            point = self._net_worth_on(min(last, today), cache)
            history.append({k: point[k] for k in ("date", "accounts", "assets", "liabilities", "net")})
            cursor = _add_months(cursor, 1, 1)
        first = history[0]["net"] if history else now["net"]
        return {**now, "currency": self._currency, "months": months, "history": history, "change": round(now["net"] - first, 2)}
