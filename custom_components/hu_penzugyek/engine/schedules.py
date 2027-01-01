"""Ütemezett tételek, alkalmaik és az előrejelzés."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta
from typing import Any

from ..core.exceptions import ValidationError
from .common import FREQS, _from_minor, _next_date, _opt_int, _parse_date, _sort_key, _to_minor


class Schedules:
    """Ütemezett tételek, alkalmaik és az előrejelzés."""

    # ------------------------------------------------------------- ütemezés

    def _schedule_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "kind": row["kind"],
            "account_id": row["account_id"],
            "account_name": row["account_name"],
            "currency": row["currency"],
            "to_account_id": row["to_account_id"],
            "to_account_name": row["to_account_name"],
            "partner_id": row["partner_id"],
            "partner_name": row["partner_name"],
            "amount": _from_minor(row["amount"]),
            "lines": self._lines_out(json.loads(row["lines"])),
            "freq": row["freq"],
            "interval_n": row["interval_n"],
            "anchor_day": row["anchor_day"],
            "next_due": row["next_due"],
            "end_date": row["end_date"],
            "active": bool(row["active"]),
            "note": row["note"],
            "ext_covered": bool(row["ext_covered"]),
            "ext_force": bool(row["ext_force"]),
            "ext_name": row["ext_name"],
            # Nem számít, ha a Rezsikövető kezeli, és a felhasználó nem kérte mégis ide.
            "ignored": bool(row["ext_covered"]) and not bool(row["ext_force"]),
        }

    def _schedule_list(self, active_only: bool = False, counted_only: bool = False) -> list[dict[str, Any]]:
        rows = self._q(
            f"""
            SELECT s.*, a.name AS account_name, a.currency AS currency,
                   ta.name AS to_account_name, p.name AS partner_name
            FROM schedules s
            JOIN accounts a ON a.id = s.account_id
            LEFT JOIN accounts ta ON ta.id = s.to_account_id
            LEFT JOIN partners p ON p.id = s.partner_id
            {"WHERE s.active = 1" if active_only else ""}
            """
        )
        today = self._today()
        horizon = today + timedelta(days=3660)
        exceptions = self._occ_exceptions()
        out = []
        for r in rows:
            item = self._schedule_row(r)
            pending: list[dict[str, Any]] = []
            if item["active"]:
                every = self._pending(r, horizon, exceptions.get(r["id"], {}))
                pending = [o for o in every if o["due"] <= today.isoformat()]
                future = [o for o in every if o["due"] > today.isoformat()]
                # A jövőből a következő alkalom és minden elhalasztott látszik.
                pending += [o for i, o in enumerate(future) if i == 0 or o["moved"]]
            # Függő alkalmak: minden lejárt (még meg nem erősített) és a következő esedékes.
            item["pending"] = pending
            item["due"] = pending[0]["due"] if pending else None
            item["overdue"] = sum(1 for o in pending if o["due"] < today.isoformat())
            out.append(item)
        if counted_only:
            out = [s for s in out if not s["ignored"]]
        out.sort(key=lambda s: (not s["active"], s["due"] or "9999", _sort_key(s["name"])))
        return out

    def _ext_cover(self, items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Mely saját ütemezéseket kezeli a Rezsikövető (a panel állapítja meg név és partner alapján).

        A Rezsikövető adatainak van elsőbbsége: az így megjelölt ütemezés nem számít az esedékes
        tételek, az előrejelzés, a költségkeretek és az értesítés közé, amíg a jelölés él.
        """
        want = {int(i["id"]): str(i.get("name") or "")[:120] for i in (items or [])}
        changed = 0
        for r in self._q("SELECT id, ext_covered, ext_name FROM schedules"):
            covered = 1 if r["id"] in want else 0
            name = want.get(r["id"], "")
            if covered != r["ext_covered"] or name != r["ext_name"]:
                self._conn.execute(
                    "UPDATE schedules SET ext_covered=?, ext_name=? WHERE id=?", (covered, name, r["id"])
                )
                changed += 1
        return {"changed": changed}

    def _schedule_ext_force(self, id: int, force: bool = True) -> dict[str, Any]:
        """Rezsikövető által kezelt ütemezés: mégis itt számítson (vagy újra a Rezsikövető kezelje)."""
        if not self._one("SELECT 1 FROM schedules WHERE id=?", (int(id),)):
            raise ValidationError("Az ütemezés nem található.")
        self._conn.execute("UPDATE schedules SET ext_force=? WHERE id=?", (1 if force else 0, int(id)))
        return {"ok": True}

    # Az ütemezés alkalmai: a `next_due` a legrégebbi függő alkalomra mutat, a
    # `schedule_occ` tábla pedig az ettől eltérő sorrendben lezárt (done) vagy
    # elhalasztott (moved) alkalmakat tartja nyilván.
    def _occ_exceptions(self) -> dict[int, dict[str, tuple[str, str | None]]]:
        out: dict[int, dict[str, tuple[str, str | None]]] = {}
        for r in self._q("SELECT * FROM schedule_occ"):
            out.setdefault(r["schedule_id"], {})[r["date"]] = (r["status"], r["moved_to"])
        return out

    def _pending(
        self, sch: Any, until: date, exc: dict[str, tuple[str, str | None]] | None = None
    ) -> list[dict[str, Any]]:
        """Függő alkalmak `until` napig: eredeti nap, tényleges esedékesség, halasztott-e."""
        if exc is None:
            exc = self._occ_exceptions().get(sch["id"], {})
        last_exception = max(exc) if exc else ""
        limit = until.isoformat()
        out = []
        cur: date | None = date.fromisoformat(sch["next_due"])
        count = 0
        while cur is not None and count < 1000:
            iso = cur.isoformat()
            if sch["end_date"] and iso > sch["end_date"]:
                break
            if iso > limit and iso > last_exception:
                break
            status, moved_to = exc.get(iso, (None, None))
            if status == "moved":
                if moved_to <= limit:
                    out.append({"date": iso, "due": moved_to, "moved": True})
            elif status != "done" and iso <= limit:
                out.append({"date": iso, "due": iso, "moved": False})
            cur = _next_date(sch["freq"], sch["interval_n"], sch["anchor_day"], cur)
            count += 1
        out.sort(key=lambda o: (o["due"], o["date"]))
        return out

    def _occ_resolve(self, row: sqlite3.Row, occurrence: str | None) -> str:
        """A kért alkalom eredeti napja; ha nincs megadva, a legkorábbi függő alkalom."""
        exc = self._occ_exceptions().get(row["id"], {})
        if not occurrence:
            pending = self._pending(row, self._today() + timedelta(days=3660), exc)
            if not pending:
                raise ValidationError("Ennek az ütemezésnek nincs függő alkalma.")
            return pending[0]["date"]
        target = _parse_date(occurrence, "alkalom").isoformat()
        cur: date | None = date.fromisoformat(row["next_due"])
        count = 0
        while cur is not None and count < 1000 and cur.isoformat() <= target:
            if cur.isoformat() == target:
                if row["end_date"] and target > row["end_date"]:
                    break
                if exc.get(target, (None, None))[0] == "done":
                    raise ValidationError("Ez az alkalom már le van zárva.")
                return target
            cur = _next_date(row["freq"], row["interval_n"], row["anchor_day"], cur)
            count += 1
        raise ValidationError("Ez a nap nem szerepel az ütemezés alkalmai között.")

    def _occ_mark(self, schedule_id: int, day: str, status: str, moved_to: str | None = None) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO schedule_occ (schedule_id, date, status, moved_to)"
            " VALUES (?,?,?,?)",
            (schedule_id, day, status, moved_to),
        )

    def _schedule_settle(self, schedule_id: int) -> None:
        """A mutatót a legrégebbi függő alkalomra lépteti; ha elfogytak, lezárja."""
        row = self._schedule_raw(schedule_id)
        exc = self._occ_exceptions().get(schedule_id, {})
        cur = date.fromisoformat(row["next_due"])
        while exc.get(cur.isoformat(), (None, None))[0] == "done":
            self._conn.execute(
                "DELETE FROM schedule_occ WHERE schedule_id=? AND date=?",
                (schedule_id, cur.isoformat()),
            )
            nxt = _next_date(row["freq"], row["interval_n"], row["anchor_day"], cur)
            if nxt is None or (row["end_date"] and nxt.isoformat() > row["end_date"]):
                self._conn.execute("UPDATE schedules SET active=0 WHERE id=?", (schedule_id,))
                return
            cur = nxt
        self._conn.execute(
            "UPDATE schedules SET next_due=? WHERE id=?", (cur.isoformat(), schedule_id)
        )

    def _schedule_insert(
        self,
        name: str,
        head: dict[str, Any],
        lines: list[dict[str, Any]],
        freq: str,
        interval_n: int,
        next_due: date,
        end_date: str | None,
        active: bool,
        anchor_day: int | None = None,
        sid: int | None = None,
    ) -> int:
        args = (
            name,
            head["kind"],
            head["account_id"],
            head["to_account_id"],
            head["partner_id"],
            head["amount"],
            json.dumps(lines),
            freq,
            interval_n,
            anchor_day or next_due.day,
            next_due.isoformat(),
            end_date,
            int(bool(active)),
            head["note"],
        )
        if sid:
            self._conn.execute(
                """UPDATE schedules SET name=?, kind=?, account_id=?, to_account_id=?,
                   partner_id=?, amount=?, lines=?, freq=?, interval_n=?, anchor_day=?,
                   next_due=?, end_date=?, active=?, note=? WHERE id=?""",
                (*args, sid),
            )
            return sid
        return self._conn.execute(
            """INSERT INTO schedules (name, kind, account_id, to_account_id, partner_id,
               amount, lines, freq, interval_n, anchor_day, next_due, end_date, active, note)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            args,
        ).lastrowid

    def _schedule_save(self, schedule: dict[str, Any]) -> dict[str, Any]:
        head = self._norm_header(schedule, allow_fx=False)
        lines = self._norm_lines(head["kind"], schedule.get("lines"), head["amount"])
        name = (schedule.get("name") or "").strip()
        if not name:
            raise ValidationError("Az ütemezés neve kötelező.")
        freq = schedule.get("freq") or "monthly"
        if freq not in FREQS:
            raise ValidationError("Érvénytelen ismétlődés.")
        try:
            interval_n = max(int(schedule.get("interval_n") or 1), 1)
        except (TypeError, ValueError) as err:
            raise ValidationError("Érvénytelen ismétlődési köz.") from err
        next_due = _parse_date(schedule.get("next_due"), "esedékesség")
        end_date = schedule.get("end_date") or None
        if end_date:
            end_date = _parse_date(end_date, "záró dátum").isoformat()
        sid = _opt_int(schedule.get("id"))
        if sid:
            old = self._schedule_raw(sid)
            if (old["next_due"], old["freq"], old["interval_n"]) != (
                next_due.isoformat(), freq, interval_n
            ):
                # Megváltozott a sorozat: a korábbi halasztások és lezárások érvényüket vesztik.
                self._conn.execute("DELETE FROM schedule_occ WHERE schedule_id=?", (sid,))
        sid = self._schedule_insert(
            name,
            head,
            lines,
            freq,
            interval_n,
            next_due,
            end_date,
            bool(schedule.get("active", True)),
            sid=sid,
        )
        return {"id": sid}

    def _schedule_delete(self, id: int) -> dict[str, Any]:
        self._conn.execute("DELETE FROM schedule_occ WHERE schedule_id=?", (int(id),))
        self._conn.execute("DELETE FROM schedules WHERE id=?", (int(id),))
        return {"ok": True}

    def _schedule_raw(self, id: int) -> sqlite3.Row:
        row = self._one("SELECT * FROM schedules WHERE id=?", (int(id),))
        if not row:
            raise ValidationError("Az ütemezés nem található.")
        return row

    def _schedule_confirm(
        self,
        id: int,
        date: str | None = None,
        amount: Any = None,
        account_id: Any = None,
        note: str | None = None,
        occurrence: str | None = None,
    ) -> dict[str, Any]:
        """Az esedékes tétel kifizetésének megerősítése.

        Csak ekkor jön létre valódi tranzakció – addig az ütemezett tétel
        semmilyen egyenlegbe vagy kimutatásba nem számít bele.
        """
        row = self._schedule_raw(id)
        if not row["active"]:
            raise ValidationError("Ez az ütemezés már nem aktív.")
        occ = self._occ_resolve(row, occurrence)
        lines = json.loads(row["lines"])
        new_amount = row["amount"] if amount in (None, "") else _to_minor(amount)
        if new_amount <= 0:
            raise ValidationError("Az összegnek nullánál nagyobbnak kell lennie.")
        if new_amount != row["amount"] and lines:
            # Eltérő összegnél a felosztást arányosan igazítjuk, a kerekítési
            # maradék az utolsó sorra kerül.
            scaled = [round(ln["amount"] * new_amount / row["amount"]) for ln in lines]
            scaled[-1] += new_amount - sum(scaled)
            lines = [{**ln, "amount": amt} for ln, amt in zip(lines, scaled)]
        head = {
            "kind": row["kind"],
            "account_id": _opt_int(account_id) or row["account_id"],
            "to_account_id": row["to_account_id"],
            "to_amount": None,
            "partner_id": row["partner_id"],
            "location_id": None,
            "amount": new_amount,
            "note": (note if note is not None else row["note"] or row["name"]).strip(),
        }
        if self._account_currency(head["account_id"]) != self._account_currency(row["account_id"]):
            raise ValidationError("Csak azonos pénznemű számlára könyvelhető.")
        if head["kind"] == "transfer" and head["account_id"] == head["to_account_id"]:
            raise ValidationError("A forrás- és a célszámla nem lehet azonos.")
        paid_on = _parse_date(date) if date else self._today()
        tx_id = self._tx_write(head, lines, paid_on, schedule_id=row["id"])
        self._occ_mark(row["id"], occ, "done")
        self._schedule_settle(row["id"])
        return {"id": tx_id}

    def _schedule_skip(self, id: int, occurrence: str | None = None) -> dict[str, Any]:
        """Egy alkalom kihagyása: nem jön létre bizonylat."""
        row = self._schedule_raw(id)
        if not row["active"]:
            raise ValidationError("Ez az ütemezés már nem aktív.")
        self._occ_mark(row["id"], self._occ_resolve(row, occurrence), "done")
        self._schedule_settle(row["id"])
        return {"ok": True}

    def _schedule_postpone(self, id: int, new_date: str, occurrence: str | None = None) -> dict[str, Any]:
        """Egy alkalom elhalasztása másik napra; a sorozat többi alkalma változatlan."""
        row = self._schedule_raw(id)
        if not row["active"]:
            raise ValidationError("Ez az ütemezés már nem aktív.")
        occ = self._occ_resolve(row, occurrence)
        self._occ_mark(row["id"], occ, "moved", _parse_date(new_date, "új nap").isoformat())
        return {"ok": True}

    def _schedule_close(self, id: int) -> dict[str, Any]:
        """Az ütemezés lezárása: nincs több fizetés, a tétel megmarad lezártként."""
        row = self._schedule_raw(id)
        self._conn.execute("UPDATE schedules SET active=0 WHERE id=?", (row["id"],))
        return {"ok": True}

    def _forecast(self, until: str) -> dict[str, Any]:
        """Tervezett (még ki nem fizetett) tételek a megadott napig."""
        limit = _parse_date(until)
        items: list[dict[str, Any]] = []
        delta: dict[int, int] = {}
        exceptions = self._occ_exceptions()
        for sch in self._schedule_list(active_only=True, counted_only=True):
            for occ in self._pending(sch, limit, exceptions.get(sch["id"], {})):
                items.append(
                    {
                        "schedule_id": sch["id"],
                        "name": sch["name"],
                        "date": occ["due"],
                        "occurrence": occ["date"],
                        "moved": occ["moved"],
                        "kind": sch["kind"],
                        "amount": sch["amount"],
                        "currency": sch["currency"],
                        "account_name": sch["account_name"],
                        "to_account_name": sch["to_account_name"],
                        "partner_name": sch["partner_name"],
                    }
                )
                minor = _to_minor(sch["amount"])
                sign = 1 if sch["kind"] == "income" else -1
                delta[sch["account_id"]] = delta.get(sch["account_id"], 0) + sign * minor
                if sch["kind"] == "transfer":
                    to_id = sch["to_account_id"]
                    delta[to_id] = delta.get(to_id, 0) + minor
        items.sort(key=lambda i: (i["date"], i["name"]))
        accounts = [
            {
                "id": a["id"],
                "name": a["name"],
                "currency": a["currency"],
                "balance": a["balance"],
                "projected": round(a["balance"] + _from_minor(delta.get(a["id"], 0)), 2),
            }
            for a in self._accounts()
            if not a["archived"]
        ]

        def planned(kind: str) -> float:
            return round(
                sum(
                    i["amount"]
                    for i in items
                    if i["kind"] == kind and i["currency"] == self._currency
                ),
                2,
            )

        return {
            "until": limit.isoformat(),
            "items": items,
            "currency": self._currency,
            "planned_expense": planned("expense"),
            "planned_income": planned("income"),
            "accounts": accounts,
        }
