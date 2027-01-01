"""Cash-flow előrejelzés: számlánként a várható egyenleg az ütemezett tételek alapján."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from .common import _from_minor, _opt_int, _parse_date, _to_minor


class Cashflow:
    """A mai egyenlegből kiindulva napról napra hozzáadja a még ki nem fizetett ütemezett tételeket."""

    def _cashflow(self, days: int = 90, extra: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Várható egyenleg számlánként a következő `days` napra.

        `extra`: máshonnan ismert fizetendők (pl. a Rezsikövető számlái) – dátum, összeg, számla.
        A lejárt, még ki nem fizetett tételek a mai napra esnek.
        """
        days = min(max(int(days), 1), 730)
        today = self._today()
        end = today + timedelta(days=days)
        accounts = {a["id"]: a for a in self._accounts() if not a["archived"]}
        moves: dict[int, list[tuple[str, int, str]]] = {acc: [] for acc in accounts}

        def add(account_id: int | None, day: str, minor: int, name: str) -> None:
            if account_id in moves:
                moves[account_id].append((max(day, today.isoformat()), minor, name))

        exceptions = self._occ_exceptions()
        for sch in self._schedule_list(active_only=True, counted_only=True):
            minor = _to_minor(sch["amount"])
            for occ in self._pending(sch, end, exceptions.get(sch["id"], {})):
                add(sch["account_id"], occ["due"], minor if sch["kind"] == "income" else -minor, sch["name"])
                if sch["kind"] == "transfer":
                    add(sch["to_account_id"], occ["due"], minor, sch["name"])
        unassigned = 0
        for item in extra or []:
            minor = _to_minor(item.get("amount") or 0)
            day = _parse_date(item.get("date")).isoformat()
            if day > end.isoformat() or minor <= 0:
                continue
            account_id = _opt_int(item.get("account_id"))
            if account_id in moves:
                add(account_id, day, -minor, str(item.get("name") or ""))
            else:
                unassigned += minor  # nincs számlához kötve: nem tudjuk, melyik egyenleget csökkenti

        out = []
        for acc_id, acc in accounts.items():
            balance = round(acc["balance"] * 100)
            floor = -round((acc.get("credit_limit") or 0) * 100)
            points = [{"date": today.isoformat(), "balance": _from_minor(balance)}]
            lowest, lowest_day, lowest_name = balance, today.isoformat(), ""
            by_day: dict[str, list[tuple[int, str]]] = {}
            for day, minor, name in moves[acc_id]:
                by_day.setdefault(day, []).append((minor, name))
            for day in sorted(by_day):
                balance += sum(m for m, _ in by_day[day])
                if points[-1]["date"] == day:
                    points[-1]["balance"] = _from_minor(balance)
                else:
                    points.append({"date": day, "balance": _from_minor(balance)})
                if balance < lowest:
                    lowest, lowest_day = balance, day
                    lowest_name = min(by_day[day], key=lambda x: x[0])[1]
            if points[-1]["date"] != end.isoformat():
                points.append({"date": end.isoformat(), "balance": _from_minor(balance)})
            out.append(
                {
                    "id": acc_id,
                    "name": acc["name"],
                    "type": acc["type"],
                    "currency": acc["currency"],
                    "balance": acc["balance"],
                    "end": _from_minor(balance),
                    "change": _from_minor(balance - round(acc["balance"] * 100)),
                    "lowest": _from_minor(lowest),
                    "lowest_date": lowest_day,
                    "lowest_cause": lowest_name,
                    # Hiány: az egyenleg a hitelkeret alá (keret nélkül nulla alá) megy, pedig ma még nincs ott.
                    "shortfall": lowest < floor and round(acc["balance"] * 100) >= floor,
                    "moves": len(moves[acc_id]),
                    "points": points,
                }
            )
        return {
            "from": today.isoformat(),
            "until": end.isoformat(),
            "days": days,
            "accounts": out,
            "shortfalls": [a["name"] for a in out if a["shortfall"]],
            "unassigned": _from_minor(unassigned),
        }
