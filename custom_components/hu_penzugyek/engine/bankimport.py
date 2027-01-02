"""Banki CSV-importálás: előnézet, duplikációszűrés, jóváhagyás, visszavonás."""

from __future__ import annotations

import base64
import re
from datetime import date, timedelta
from typing import Any

from .. import backup as _backup
from ..core.exceptions import ValidationError
from . import bankcsv
from .common import _from_minor, _opt_int


class BankImport:
    """A kivonat sorai csak jóváhagyás után lesznek bizonylatok; ugyanaz a sor kétszer nem kerül be.

    Az előnézet és a jóváhagyás is a teljes fájlt kapja meg: a szerver mindig maga értelmezi,
    így a felület nem tud eltérő adatot „becsempészni".
    """

    def _bank_parse(self, data_b64: str, account_id: Any, mapping: dict[str, Any] | None) -> dict[str, Any]:
        account = self._one("SELECT id, name, currency FROM accounts WHERE id=?", (_opt_int(account_id),))
        if not account:
            raise ValidationError("Válaszd ki, melyik számlára szól a kivonat.")
        try:
            raw = base64.b64decode(data_b64 or "", validate=True)
        except (ValueError, TypeError) as err:
            raise ValidationError("A fájl nem olvasható.") from err
        if len(raw) > bankcsv.MAX_BYTES:
            raise ValidationError("A kivonat túl nagy (legfeljebb 2,5 MB). Exportáld rövidebb időszakra.")
        delimiter, cells = bankcsv.split_rows(bankcsv.decode(raw))
        columns, data, detected = bankcsv.detect(cells)
        used = {**detected, **{k: v for k, v in (mapping or {}).items() if k in bankcsv.FIELDS}}
        rows = bankcsv.read_rows(data, used)

        # Partner felismerése: a megnevezésben szereplő leghosszabb ismert partnernév.
        partners = sorted(
            ((bankcsv.norm(r["name"]), r["name"]) for r in self._q("SELECT name FROM partners WHERE archived = 0")),
            key=lambda p: -len(p[0]),
        )
        imported = {r["hash"] for r in self._q("SELECT hash FROM import_rows WHERE account_id=?", (account["id"],))}
        existing: dict[tuple[str, str, int], list[int]] = {}
        # Utalvánnyal is fizetett vásárlásnál a bank csak a különbözetet látja, az utalványos tételt nem.
        for r in self._q(
            """SELECT t.id, t.date, t.kind, t.amount - COALESCE(v.amount, 0) AS amount FROM transactions t
               LEFT JOIN transactions v ON v.voucher_for = t.id WHERE t.account_id=? AND t.kind != 'transfer' AND t.voucher_for IS NULL ORDER BY t.id""",
            (account["id"],),
        ):
            existing.setdefault((r["date"], r["kind"], r["amount"]), []).append(r["id"])
        for r in self._q(
            "SELECT id, date, amount, to_amount, account_id, to_account_id FROM transactions WHERE kind='transfer'"
            " AND (account_id=? OR (to_account_id=? AND voucher_for IS NULL))",
            (account["id"], account["id"]),
        ):
            outgoing = r["account_id"] == account["id"]
            existing.setdefault((r["date"], "expense" if outgoing else "income", r["amount"] if outgoing else (r["to_amount"] or r["amount"])), []).append(r["id"])
        defaults: dict[str, dict[str, Any]] = {}
        for row in rows:
            row["duplicate"] = None
            row["similar_id"] = None
            row["partner_name"] = row["partner"]
            row.update(category_id=None, cost_center_id=None, location_id=None, known_partner=False)
            if row["error"]:
                continue
            text = bankcsv.norm(f"{row['partner']} {row['note']}")
            # Csak egész szóként egyezik (a „Lidl" nem találja el a „Lidlike" szót).
            hit = next((name for key, name in partners
                        if len(key) >= 3 and re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", text)), None)
            if hit:
                row["partner_name"], row["known_partner"] = hit, True
                if hit not in defaults:
                    defaults[hit] = self._partner_defaults(hit)
                found = defaults[hit]
                if found.get("found") and found.get("kind") == row["kind"]:
                    row.update(category_id=found["category_id"], cost_center_id=found["cost_center_id"], location_id=found["location_id"])
            if row["currency"] and row["currency"] != account["currency"]:
                row["error"] = f"más pénznem ({row['currency']})"
                continue
            if row["hash"] in imported:
                row["duplicate"] = "már importálva"
                continue
            # A bank könyvelési napja gyakran 1–3 nappal későbbi, mint a vásárlás: a közeli napokat is nézzük.
            day = date.fromisoformat(row["date"])
            for shift in (0, -1, 1, -2, 2, -3, 3):
                same = existing.get(((day + timedelta(days=shift)).isoformat(), row["kind"], abs(row["minor"])))
                if same:
                    row["duplicate"] = "hasonló bizonylat már van" if shift == 0 else f"hasonló bizonylat már van ({abs(shift)} nap eltéréssel)"
                    row["similar_id"] = same.pop(0)  # egy meglévő bizonylat csak egy sorral párosul
                    break
        return {"account": dict(account), "delimiter": delimiter, "columns": columns, "mapping": used, "rows": rows}

    def _bank_preview(self, data_b64: str, account_id: Any, mapping: dict[str, Any] | None = None) -> dict[str, Any]:
        parsed = self._bank_parse(data_b64, account_id, mapping)
        rows = [
            {
                "index": r["index"], "date": r["date"], "time": r["time"], "kind": r.get("kind"),
                "amount": _from_minor(abs(r["minor"])) if r["minor"] is not None else None,
                "partner": r["partner_name"], "original": r["partner"], "known_partner": r["known_partner"], "note": r["note"],
                "category_id": r["category_id"], "cost_center_id": r["cost_center_id"],
                "error": r["error"], "duplicate": r["duplicate"], "similar_id": r["similar_id"], "raw": r["raw"],
                "selected": not r["error"] and not r["duplicate"],
            }
            for r in parsed["rows"]
        ]
        ok = [r for r in rows if not r["error"]]
        return {
            "account_id": parsed["account"]["id"], "account_name": parsed["account"]["name"], "currency": parsed["account"]["currency"],
            "delimiter": parsed["delimiter"], "columns": parsed["columns"], "mapping": parsed["mapping"],
            "fields": [{"key": k, "label": bankcsv.FIELD_LABELS[k]} for k in bankcsv.FIELDS],
            "rows": rows,
            "counts": {"all": len(rows), "new": sum(1 for r in ok if not r["duplicate"]), "duplicate": sum(1 for r in ok if r["duplicate"]),
                       "error": len(rows) - len(ok)},
            "date_from": min((r["date"] for r in ok), default=None), "date_to": max((r["date"] for r in ok), default=None),
        }

    def _bank_commit(self, data_b64: str, account_id: Any, rows: list[dict[str, Any]], mapping: dict[str, Any] | None = None,
                     filename: str | None = None) -> dict[str, Any]:
        """A kijelölt sorok felvétele bizonylatként. Előtte mentés készül; az importálás egyben visszavonható."""
        parsed = self._bank_parse(data_b64, account_id, mapping)
        by_index = {r["index"]: r for r in parsed["rows"]}
        chosen = []
        for pick in rows or []:
            try:
                row = by_index.get(int(pick.get("index")))
            except (TypeError, ValueError):
                row = None
            if row is None:
                raise ValidationError("A kijelölt sor nincs a fájlban – töltsd be újra a kivonatot.")
            if row["error"]:
                raise ValidationError(f"A(z) {row['index'] + 1}. sor nem importálható: {row['error']}.")
            if row["duplicate"] == "már importálva":
                raise ValidationError(f"A(z) {row['index'] + 1}. sor már be van importálva.")
            chosen.append((row, pick))
        if not chosen:
            raise ValidationError("Nincs kijelölt sor.")
        if len({r["index"] for r, _ in chosen}) != len(chosen):
            raise ValidationError("Egy sor kétszer szerepel a kijelölésben.")
        backup_name = _backup.create_backup(self._conn, self._path, "import", self._clock.now())["name"]
        batch = self._conn.execute(
            "INSERT INTO import_batches (at, account_id, filename, row_count) VALUES (?,?,?,?)",
            (self._clock.stamp(), parsed["account"]["id"], (filename or "")[:200], len(chosen)),
        ).lastrowid
        for row, pick in chosen:
            amount = _from_minor(abs(row["minor"]))
            partner = pick.get("partner") if "partner" in pick else row["partner_name"]
            # Ha a megnevezésből ismert partnert választottunk, az eredeti szöveg a megjegyzésben megmarad.
            original = row["partner"] if row["partner"] and bankcsv.norm(row["partner"]) != bankcsv.norm(partner or "") else ""
            note = " · ".join(part for part in (original, row["note"]) if part)[:300]
            tx_id = self._tx_save(
                {
                    "kind": row["kind"], "date": row["date"], "time": row["time"], "status": "CL",
                    "account_id": parsed["account"]["id"], "amount": amount, "partner_name": (partner or "").strip() or None,
                    "location_id": row["location_id"], "note": note,
                    "lines": [{
                        "category_id": _opt_int(pick["category_id"]) if "category_id" in pick else row["category_id"],
                        "cost_center_id": _opt_int(pick["cost_center_id"]) if "cost_center_id" in pick else row["cost_center_id"],
                        "amount": amount,
                    }],
                }
            )["id"]
            self._conn.execute(
                "INSERT INTO import_rows (batch_id, account_id, hash, tx_id) VALUES (?,?,?,?)",
                (batch, parsed["account"]["id"], row["hash"], tx_id),
            )
        return {"batch_id": batch, "created": len(chosen), "backup": backup_name, "name": f"{parsed['account']['name']}: {len(chosen)} bizonylat"}

    def _bank_batches(self, limit: int = 20) -> list[dict[str, Any]]:
        return [
            {
                "id": r["id"], "at": r["at"], "account_name": r["account_name"], "filename": r["filename"], "row_count": r["row_count"],
                "remaining": r["remaining"], "undone": bool(r["undone"]),
            }
            for r in self._q(
                """SELECT b.*, a.name AS account_name,
                          (SELECT COUNT(*) FROM import_rows i JOIN transactions t ON t.id = i.tx_id WHERE i.batch_id = b.id) AS remaining
                   FROM import_batches b LEFT JOIN accounts a ON a.id = b.account_id ORDER BY b.id DESC LIMIT ?""",
                (min(max(int(limit), 1), 200),),
            )
        ]

    def _bank_undo(self, batch_id: int) -> dict[str, Any]:
        """Egy importálás visszavonása: az abból született (még meglévő) bizonylatok törlése."""
        batch = self._one("SELECT * FROM import_batches WHERE id=?", (int(batch_id),))
        if not batch:
            raise ValidationError("Az importálás nem található.")
        if batch["undone"]:
            raise ValidationError("Ezt az importálást már visszavontad.")
        ids = [r["tx_id"] for r in self._q(
            "SELECT i.tx_id FROM import_rows i JOIN transactions t ON t.id = i.tx_id WHERE i.batch_id=?", (int(batch_id),))]
        for tx_id in ids:
            self._tx_delete(tx_id)
        # A sorok ujjlenyomata is törlődik, így a kivonat később újra importálható.
        self._conn.execute("DELETE FROM import_rows WHERE batch_id=?", (int(batch_id),))
        self._conn.execute("UPDATE import_batches SET undone=1 WHERE id=?", (int(batch_id),))
        return {"deleted": len(ids), "name": f"{len(ids)} bizonylat törölve"}
