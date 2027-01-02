"""Bizonylatok és tételsoraik: ellenőrzés, mentés, listázás, exportálás."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from ..core.exceptions import ValidationError
from .common import KINDS, TX_STATUSES, _from_minor, _opt_int, _parse_date, _to_minor


class Transactions:
    """Bizonylatok és tételsoraik: ellenőrzés, mentés, listázás, exportálás."""

    # ------------------------------------------------------- közös ellenőrzés

    def _norm_header(self, data: dict[str, Any], allow_fx: bool = True) -> dict[str, Any]:
        kind = data.get("kind")
        if kind not in KINDS:
            raise ValidationError("Érvénytelen típus.")
        account_id = _opt_int(data.get("account_id"))
        if not account_id:
            raise ValidationError("A számla megadása kötelező.")
        currency = self._account_currency(account_id)
        amount = _to_minor(data.get("amount"))
        if amount <= 0:
            raise ValidationError("A végösszegnek nullánál nagyobbnak kell lennie.")
        to_account_id = None
        to_amount = None
        partner_id = None
        orig_currency = ""
        orig_amount = None
        if kind == "transfer":
            to_account_id = _opt_int(data.get("to_account_id"))
            if not to_account_id:
                raise ValidationError("Átvezetésnél a célszámla megadása kötelező.")
            if to_account_id == account_id:
                raise ValidationError("A forrás- és a célszámla nem lehet azonos.")
            if self._account_currency(to_account_id) != currency:
                if not allow_fx:
                    raise ValidationError("Eltérő pénznemű számlák közti átvezetés nem ütemezhető.")
                to_amount = _to_minor(data.get("to_amount"))
                if to_amount <= 0:
                    raise ValidationError(
                        "Eltérő pénznemű számlák között a jóváírt összeget is meg kell adni."
                    )
        else:
            partner_id = self._partner_id(data.get("partner_id"), data.get("partner_name"))
            # Devizában fizetett tétel: az eredeti pénznem és összeg a számla pénznemében
            # levont összeg mellett (pl. EUR számláról HUF-ban fizetve).
            orig_currency = str(data.get("orig_currency") or "").strip().upper()
            if allow_fx and orig_currency and orig_currency != currency:
                if not re.fullmatch(r"[A-Z]{3}", orig_currency):
                    raise ValidationError("A pénznem hárombetűs kód legyen (pl. EUR).")
                orig_amount = _to_minor(data.get("orig_amount"))
                if orig_amount <= 0:
                    raise ValidationError("Eltérő pénznemnél az eredeti összeget is meg kell adni.")
            else:
                orig_currency = ""
        return {
            "orig_currency": orig_currency,
            "orig_amount": orig_amount,
            "kind": kind,
            "account_id": account_id,
            "to_account_id": to_account_id,
            "to_amount": to_amount,
            "partner_id": partner_id,
            "location_id": _opt_int(data.get("location_id")),
            "amount": amount,
            "note": (data.get("note") or "").strip(),
            "time": self._norm_time(data.get("time")),
            "status": self._norm_status(data.get("status")),
        }

    @staticmethod
    def _norm_status(value: Any) -> str:
        status = str(value or "UR").strip().upper()
        if status not in TX_STATUSES:
            raise ValidationError("Érvénytelen fizetési állapot.")
        return status

    @staticmethod
    def _norm_time(value: Any) -> str:
        text = str(value or "").strip()[:5]
        if not text:
            return ""
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", text):
            raise ValidationError("Az időpont formátuma óó:pp legyen.")
        return text

    @staticmethod
    def _norm_lines(kind: str, lines: Any, amount: int) -> list[dict[str, Any]]:
        """Tételsorok ellenőrzése: a sorok összege a végösszeggel egyezzen."""
        if kind == "transfer":
            return []
        out = []
        for ln in lines or []:
            ln_amount = _to_minor(ln.get("amount"))
            if ln_amount == 0:
                continue
            out.append(
                {
                    "category_id": _opt_int(ln.get("category_id")),
                    "cost_center_id": _opt_int(ln.get("cost_center_id")),
                    "amount": ln_amount,
                    "note": (ln.get("note") or "").strip(),
                }
            )
        if not out:
            return [{"category_id": None, "cost_center_id": None, "amount": amount, "note": ""}]
        diff = amount - sum(ln["amount"] for ln in out)
        if diff != 0:
            raise ValidationError(
                f"A tételsorok összege nem egyezik a végösszeggel (eltérés: {_from_minor(diff):g})."
            )
        return out

    @staticmethod
    def _lines_out(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{**ln, "amount": _from_minor(ln["amount"])} for ln in lines]

    # ----------------------------------------------------------- tranzakciók

    def _tx_rows(self, where: str, args: list, limit: int, offset: int) -> list[dict[str, Any]]:
        rows = self._q(
            f"""
            SELECT t.*, a.name AS account_name, a.currency AS currency,
                   ta.name AS to_account_name, ta.currency AS to_currency,
                   p.name AS partner_name, lo.name AS location_name,
                   vt.id AS v_id, vt.account_id AS v_account_id, vt.amount AS v_amount, va.name AS v_account_name, vt.kind AS v_kind,
                   (SELECT COUNT(*) FROM documents d WHERE d.tx_id = t.id) AS doc_count
            FROM transactions t
            JOIN accounts a ON a.id = t.account_id
            LEFT JOIN accounts ta ON ta.id = t.to_account_id
            LEFT JOIN partners p ON p.id = t.partner_id
            LEFT JOIN locations lo ON lo.id = t.location_id
            LEFT JOIN transactions vt ON vt.voucher_for = t.id
            LEFT JOIN accounts va ON va.id = vt.account_id
            {where}
            ORDER BY t.date DESC, t.time DESC, t.id DESC LIMIT ? OFFSET ?
            """,
            [*args, int(limit), int(offset)],
        )
        result = {
            r["id"]: {
                "id": r["id"],
                "date": r["date"],
                "kind": r["kind"],
                "account_id": r["account_id"],
                "account_name": r["account_name"],
                "currency": r["currency"],
                "to_account_id": r["to_account_id"],
                "to_account_name": r["to_account_name"],
                "to_currency": r["to_currency"],
                "to_amount": _from_minor(r["to_amount"]) if r["to_amount"] is not None else None,
                "orig_currency": r["orig_currency"] or None,
                "orig_amount": _from_minor(r["orig_amount"]) if r["orig_currency"] and r["orig_amount"] else None,
                "partner_id": r["partner_id"],
                "partner_name": r["partner_name"],
                "location_id": r["location_id"],
                "doc_count": r["doc_count"],
                "location_name": r["location_name"],
                "amount": _from_minor(r["amount"]),
                "note": r["note"],
                "time": r["time"],
                "status": r["status"],
                "schedule_id": r["schedule_id"],
                # Utalvánnyal is fizetett kiadásnál az utalványos rész (számla nélkül: most kapott utalvány, pl.
                # palackvisszaváltás); a hozzá készült átvezetésnél vagy bevételnél a kiadás azonosítója.
                "voucher": {
                    "id": r["v_id"],
                    "account_id": r["v_account_id"] if r["v_kind"] == "transfer" else None,
                    "account_name": r["v_account_name"] if r["v_kind"] == "transfer" else None,
                    "amount": _from_minor(r["v_amount"]),
                } if r["v_id"] else None,
                "voucher_for": r["voucher_for"],
                "balance": None,
                "to_balance": None,
                "lines": [],
            }
            for r in rows
        }
        if result:
            # A számla egyenlege a bizonylat után (átvezetésnél mindkét oldalon).
            marks = ",".join("?" * len(result))
            for r in self._q(
                f"""
                WITH mv AS (
                    SELECT id AS tx_id, account_id AS acc, date, time, 0 AS side,
                           CASE kind WHEN 'income' THEN amount ELSE -amount END AS delta
                    FROM transactions
                    UNION ALL
                    SELECT id, to_account_id, date, time, 1, COALESCE(to_amount, amount)
                    FROM transactions WHERE kind = 'transfer' AND to_account_id IS NOT NULL
                ), run AS (
                    SELECT tx_id, acc, side, SUM(delta) OVER (
                        PARTITION BY acc ORDER BY date, time, tx_id ROWS UNBOUNDED PRECEDING
                    ) AS bal FROM mv
                )
                SELECT run.tx_id, run.side, run.bal + a.opening_balance AS bal
                FROM run JOIN accounts a ON a.id = run.acc WHERE run.tx_id IN ({marks})
                """,
                list(result),
            ):
                key = "to_balance" if r["side"] else "balance"
                result[r["tx_id"]][key] = _from_minor(r["bal"])
        if result:
            cats = self._cat_info()
            marks = ",".join("?" * len(result))
            for ln in self._q(
                f"""
                SELECT l.*, cc.name AS cost_center_name
                FROM lines l
                LEFT JOIN cost_centers cc ON cc.id = l.cost_center_id
                WHERE l.transaction_id IN ({marks}) ORDER BY l.id
                """,
                list(result),
            ):
                cat = cats.get(ln["category_id"])
                result[ln["transaction_id"]]["lines"].append(
                    {
                        "category_id": ln["category_id"],
                        "category_name": cat["path"] if cat else None,
                        "cost_center_id": ln["cost_center_id"],
                        "cost_center_name": ln["cost_center_name"],
                        "amount": _from_minor(ln["amount"]),
                        "note": ln["note"],
                    }
                )
        return list(result.values())

    def _tx_list(
        self,
        date_from: str | None = None,
        date_to: str | None = None,
        account_id: Any = None,
        partner_id: Any = None,
        category_id: Any = None,
        cost_center_id: Any = None,
        location_id: Any = None,
        search: str | None = None,
        limit: int = 200,
        offset: int = 0,
        kind: str | None = None,
        status: str | None = None,
        currency: str | None = None,
        split: str | None = None,
    ) -> list[dict[str, Any]]:
        """Bizonylatok a szűrők szerint. A partner, kategória, költséghely és hely „none” értéke: nincs megadva.

        A kategória az alkategóriáival együtt számít; kind: „no_transfer” is lehet; split: „yes” vagy „no”.
        """
        where, args = [], []
        if date_from:
            where.append("t.date >= ?")
            args.append(_parse_date(date_from).isoformat())
        if date_to:
            where.append("t.date <= ?")
            args.append(_parse_date(date_to).isoformat())
        if acc := _opt_int(account_id):
            where.append("(t.account_id = ? OR t.to_account_id = ?)")
            args += [acc, acc]
        for column, value in (("partner_id", partner_id), ("location_id", location_id)):
            if value == "none":
                where.append(f"t.{column} IS NULL AND t.kind <> 'transfer'")
            elif wanted := _opt_int(value):
                where.append(f"t.{column} = ?")
                args.append(wanted)
        for column, value in (("category_id", category_id), ("cost_center_id", cost_center_id)):
            if value == "none":
                where.append(
                    f"t.kind <> 'transfer' AND (EXISTS (SELECT 1 FROM lines x WHERE x.transaction_id = t.id AND x.{column} IS NULL)"
                    " OR NOT EXISTS (SELECT 1 FROM lines x WHERE x.transaction_id = t.id))"
                )
            elif wanted := _opt_int(value):
                ids = self._cat_descendants([wanted]) or [wanted] if column == "category_id" else [wanted]
                where.append(
                    "EXISTS (SELECT 1 FROM lines x WHERE x.transaction_id = t.id"
                    f" AND x.{column} IN ({','.join('?' * len(ids))}))"
                )
                args += ids
        if kind == "no_transfer":
            where.append("t.kind <> 'transfer'")
        elif kind:
            where.append("t.kind = ?")
            args.append(kind)
        if status:
            where.append("t.status = ?")
            args.append(status)
        if currency:
            where.append("(a.currency = ? OR ta.currency = ? OR t.orig_currency = ?)")
            args += [currency] * 3
        if split in ("yes", "no"):
            where.append(f"(SELECT COUNT(*) FROM lines x WHERE x.transaction_id = t.id) {'>' if split == 'yes' else '<='} 1")
        if search and search.strip():
            where.append(
                "(t.note LIKE ? OR p.name LIKE ? OR EXISTS (SELECT 1 FROM lines x"
                " WHERE x.transaction_id = t.id AND x.note LIKE ?))"
            )
            args += [f"%{search.strip()}%"] * 3
        clause = "WHERE " + " AND ".join(where) if where else ""
        return self._tx_rows(clause, args, min(max(int(limit), 1), 10000), max(int(offset), 0))

    def _tx_export(self, **filters: Any) -> dict[str, Any]:
        """A szűrt bizonylatok CSV-ben, tételsoronként (pontosvesszővel, tizedesvesszővel – Excelhez)."""
        filters.pop("limit", None)
        filters.pop("offset", None)
        rows = []
        offset = 0
        while True:
            page = self._tx_list(**filters, limit=1000, offset=offset)
            rows += page
            if len(page) < 1000:
                break
            offset += 1000

        def num(value: Any) -> str:
            return "" if value is None else f"{value:.2f}".replace(".", ",")

        def cell(value: Any) -> str:
            text = "" if value is None else str(value)
            if text[:1] in ("=", "+", "@") or (text[:1] == "-" and not text[1:2].isdigit()):
                text = "'" + text  # táblázatkezelőben ne fusson képletként
            return '"' + text.replace('"', '""') + '"' if any(c in text for c in ';"\n\r') else text

        kinds = {"expense": "Kiadás", "income": "Bevétel", "transfer": "Átvezetés"}
        head = ["Dátum", "Idő", "Típus", "Számla", "Célszámla", "Partner", "Hely", "Kategória",
                "Költséghely", "Összeg", "Pénznem", "Bizonylat összege", "Eredeti összeg",
                "Eredeti pénznem", "Jóváírt összeg", "Állapot", "Megjegyzés", "Tétel megjegyzése"]
        out = [";".join(head)]
        for tx in rows:
            sign = -1 if tx["kind"] == "expense" else 1
            lines = tx["lines"] or [{"category_name": None, "cost_center_name": None,
                                     "amount": tx["amount"], "note": ""}]
            for ln in lines:
                out.append(";".join([
                    cell(tx["date"]), cell(tx["time"]), kinds[tx["kind"]], cell(tx["account_name"]),
                    cell(tx["to_account_name"]), cell(tx["partner_name"]), cell(tx["location_name"]),
                    cell(ln["category_name"]), cell(ln["cost_center_name"]),
                    num(sign * ln["amount"] if tx["kind"] != "transfer" else ln["amount"]),
                    cell(tx["currency"]), num(sign * tx["amount"] if tx["kind"] != "transfer" else tx["amount"]),
                    num(sign * tx["orig_amount"] if tx["orig_amount"] else None),
                    cell(tx["orig_currency"]), num(tx["to_amount"]), cell(tx["status"]),
                    cell(tx["note"]), cell(ln["note"]),
                ]))
        return {"filename": f"bizonylatok_{self._today().isoformat()}.csv",
                "csv": "\ufeff" + "\r\n".join(out) + "\r\n", "count": len(rows)}

    def _quick_add(
        self,
        account: str,
        amount: Any,
        kind: str = "expense",
        partner: str | None = None,
        category: str | None = None,
        cost_center: str | None = None,
        location: str | None = None,
        note: str | None = None,
        date: str | None = None,
        time: str | None = None,
        status: str | None = None,
    ) -> dict[str, Any]:
        """Bizonylat felvétele nevekkel (Home Assistant-szolgáltatásból, automatizmusból)."""
        if kind not in ("expense", "income"):
            raise ValidationError("A típus kiadás (expense) vagy bevétel (income) lehet.")

        def find(table: str, name: str | None, label: str) -> int | None:
            name = (name or "").strip()
            if not name:
                return None
            rows = self._q(f"SELECT id FROM {table} WHERE name = ? COLLATE NOCASE", (name,))
            if not rows:
                raise ValidationError(f"Nincs ilyen {label}: {name}")
            if len(rows) > 1:
                raise ValidationError(f"Több ilyen nevű {label} van: {name}")
            return rows[0]["id"]

        account_id = find("accounts", account, "számla")
        if not account_id:
            raise ValidationError("A számla megadása kötelező.")
        defaults = self._partner_defaults(partner) if partner else {"found": False}
        category_id = find("categories", category, "kategória")
        cost_center_id = find("cost_centers", cost_center, "költséghely")
        location_id = find("locations", location, "hely")
        if defaults["found"]:
            category_id = category_id or defaults["category_id"]
            cost_center_id = cost_center_id or defaults["cost_center_id"]
            location_id = location_id or defaults["location_id"]
        return self._tx_save(
            {
                "kind": kind,
                "account_id": account_id,
                "amount": amount,
                "partner_name": partner,
                "location_id": location_id,
                "note": note,
                "date": date or self._today().isoformat(),
                "time": time if time is not None else self._clock.hhmm(),
                "status": status,
                "lines": [{"category_id": category_id, "cost_center_id": cost_center_id, "amount": amount}],
            }
        )

    def _tx_get(self, id: int) -> dict[str, Any]:
        rows = self._tx_rows("WHERE t.id = ?", [int(id)], 1, 0)
        if not rows:
            raise ValidationError("A bizonylat nem található.")
        return rows[0]

    def _tx_write(
        self,
        head: dict[str, Any],
        lines: list[dict[str, Any]],
        tx_date: date,
        tx_id: int | None = None,
        schedule_id: int | None = None,
    ) -> int:
        values = (
            tx_date.isoformat(),
            head["kind"],
            head["account_id"],
            head["to_account_id"],
            head.get("to_amount"),
            head["partner_id"],
            head.get("location_id"),
            head["amount"],
            head["note"],
            head.get("time") or "",
            head.get("status") or "UR",
            head.get("orig_currency") or "",
            head.get("orig_amount") if head.get("orig_currency") else None,
        )
        if tx_id:
            if not self._one("SELECT 1 FROM transactions WHERE id=?", (tx_id,)):
                raise ValidationError("A bizonylat nem található.")
            self._conn.execute(
                """UPDATE transactions SET date=?, kind=?, account_id=?, to_account_id=?,
                   to_amount=?, partner_id=?, location_id=?, amount=?, note=?, time=?, status=?,
                   orig_currency=?, orig_amount=?
                   WHERE id=?""",
                (*values, tx_id),
            )
            self._conn.execute("DELETE FROM lines WHERE transaction_id=?", (tx_id,))
        else:
            tx_id = self._conn.execute(
                """INSERT INTO transactions
                   (date, kind, account_id, to_account_id, to_amount, partner_id, location_id,
                    amount, note, time, status, orig_currency, orig_amount, schedule_id, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (*values, schedule_id, self._clock.stamp()),
            ).lastrowid
        self._conn.executemany(
            "INSERT INTO lines (transaction_id, category_id, cost_center_id, amount, note)"
            " VALUES (?,?,?,?,?)",
            [
                (tx_id, ln["category_id"], ln["cost_center_id"], ln["amount"], ln["note"])
                for ln in lines
            ],
        )
        return tx_id

    def _tx_save(self, tx: dict[str, Any]) -> dict[str, Any]:
        head = self._norm_header(tx)
        lines = self._norm_lines(head["kind"], tx.get("lines"), head["amount"])
        day = _parse_date(tx.get("date"))
        old_id = _opt_int(tx.get("id"))
        self._voucher_guard(old_id)
        tx_id = self._tx_write(head, lines, day, old_id)
        self._voucher_sync(tx_id, head, day, tx)
        return {"id": tx_id, "rate": self._rate_from_tx(head, day)}

    # ---------------------------------------------------- utalvánnyal fizetett rész

    def _voucher_guard(self, tx_id: int | None) -> None:
        """Az utalványos rész önmagában nem módosítható és nem törölhető, csak a kiadásával együtt."""
        row = self._one("SELECT voucher_for FROM transactions WHERE id=?", (tx_id,)) if tx_id else None
        if row and row["voucher_for"]:
            raise ValidationError("Ez a tétel egy utalvánnyal fizetett vásárláshoz tartozik; a vásárlás bizonylatán módosítható.")

    def _voucher_sync(self, tx_id: int, head: dict[str, Any], day: date, tx: dict[str, Any]) -> None:
        """A kiadás utalványos része: átvezetés az utalványszámláról, vagy számla nélkül bevétel a fizető számlán.

        Számla nélküli az éppen kapott utalvány (pl. palackvisszaváltás), amelyet sehol nem vettek még fel. A kiadás a teljes árral marad meg, a fizető számláról így csak a különbözet fogy. Ha a hívó nem
        küld „voucher" mezőt, a meglévő rész marad, és a kiadás új adataihoz igazodik.
        """
        have = self._one("SELECT id, kind, account_id, amount FROM transactions WHERE voucher_for=?", (tx_id,))
        if "voucher" in tx:
            want = tx["voucher"] or {}
            amount, account_id = _to_minor(want.get("amount") or 0), _opt_int(want.get("account_id"))
        else:
            amount, account_id = (have["amount"], have["account_id"] if have["kind"] == "transfer" else None) if have else (0, None)
        if head["kind"] != "expense" or amount == 0:
            if have:
                self._conn.execute("DELETE FROM transactions WHERE id=?", (have["id"],))
            return
        if amount < 0:
            raise ValidationError("Az utalvánnyal fizetett összeg nem lehet negatív.")
        if amount > head["amount"]:
            raise ValidationError("Az utalvánnyal fizetett összeg nem lehet több a vásárlás összegénél.")
        if account_id and account_id == head["account_id"]:
            raise ValidationError("Az utalvány számlája nem lehet azonos a fizető számlával.")
        if account_id and self._account_currency(account_id) != self._account_currency(head["account_id"]):
            raise ValidationError("Az utalvány számlája ugyanolyan pénznemű legyen, mint a fizető számla.")
        partner = self._one("SELECT name FROM partners WHERE id=?", (head["partner_id"],)) if head["partner_id"] else None
        like = None if account_id else self._voucher_like(have["id"] if have and have["kind"] == "income" else None)
        move = {
            "kind": "transfer" if account_id else "income", "account_id": account_id or head["account_id"],
            "to_account_id": head["account_id"] if account_id else None, "partner_id": like["partner_id"] if like else None, "amount": amount,
            "note": f"Utalvány: {partner['name']}" if partner else "Utalvány", "time": head["time"], "status": head["status"],
        }
        lines = [] if account_id else [{
            "category_id": like["category_id"] if like else None, "cost_center_id": like["cost_center_id"] if like else None,
            "amount": amount, "note": ""}]
        move_id = self._tx_write(move, lines, day, have["id"] if have else None)
        self._conn.execute("UPDATE transactions SET voucher_for=? WHERE id=?", (tx_id, move_id))

    def _voucher_like(self, move_id: int | None) -> Any:
        """A most kapott utalvány partnere és kategóriája: a korábbi palackvisszaváltásé, módosításkor a saját eddigije."""
        sql = """SELECT t.partner_id, l.category_id, l.cost_center_id FROM transactions t JOIN lines l ON l.transaction_id = t.id
                 LEFT JOIN partners p ON p.id = t.partner_id LEFT JOIN categories c ON c.id = l.category_id WHERE t.kind = 'income' AND """
        if move_id:
            return self._one(sql + "t.id = ?", (move_id,))
        names = " OR ".join(f"{col} LIKE '%{word}%'" for col in ("p.name", "c.name", "t.note") for word in ("mohu", "repont", "palack"))
        return self._one(sql + f"(t.voucher_for IS NOT NULL OR {names}) ORDER BY t.date DESC, t.id DESC LIMIT 1")

    def _rate_from_tx(self, head: dict[str, Any], day: date) -> dict[str, Any] | None:
        """Devizás bizonylatból az aznapi árfolyam rögzítése (1 deviza = ennyi fő pénznem).

        Csak akkor számolható, ha a két pénznem egyike a fő pénznem.
        """
        if not head.get("orig_currency") or not head.get("orig_amount") or not head["amount"]:
            return None
        account_cur = self._account_currency(head["account_id"])
        if head["orig_currency"] == self._currency:
            currency, value = account_cur, head["orig_amount"] / head["amount"]
        elif account_cur == self._currency:
            currency, value = head["orig_currency"], head["amount"] / head["orig_amount"]
        else:
            return None
        value = round(value, 5)
        self._conn.execute(
            "INSERT OR REPLACE INTO rates (currency, date, rate) VALUES (?,?,?)",
            (currency, day.isoformat(), value),
        )
        return {"currency": currency, "date": day.isoformat(), "rate": value}

    def _tx_delete(self, id: int) -> dict[str, Any]:
        self._voucher_guard(int(id))  # a kiadással együtt az utalványos átvezetése is törlődik
        self._conn.execute("DELETE FROM transactions WHERE id=?", (int(id),))
        return {"ok": True}
