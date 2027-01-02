"""Mentés, visszaállítás és az adatbázis épségének ellenőrzése."""

from __future__ import annotations

import base64
import hashlib
import os
import sqlite3
from typing import Any

from .. import backup as _backup
from ..core.exceptions import ValidationError
from .schema import SCHEMA_VERSION


class Safety:
    """Mentés, visszaállítás és az adatbázis épségének ellenőrzése."""

    # ------------------------------------------------- mentés, visszaállítás, ellenőrzés

    def _backup_list(self) -> dict[str, Any]:
        return {"folder": _backup.BACKUP_DIR, "items": _backup.list_backups(self._path)}

    def _backup_create(self, reason: str = "kezi") -> dict[str, Any]:
        if reason not in ("kezi", "napi"):
            raise ValidationError("Ismeretlen mentési ok.")
        if reason == "napi":
            today = self._today().strftime("%Y%m%d")
            for item in _backup.list_backups(self._path):
                if item["reason"] == "napi" and item["name"].split("_")[2] == today:
                    return item  # ma már készült napi mentés
        return _backup.create_backup(self._conn, self._path, reason, self._clock.now())

    def _backup_delete(self, name: str) -> dict[str, Any]:
        _backup.delete_backup(self._path, name)
        return {"ok": True}

    def _backup_download(self, name: str) -> dict[str, Any]:
        return {"name": name, "data_b64": base64.b64encode(_backup.read_backup(self._path, name)).decode()}

    def _backup_restore(self, name: str) -> dict[str, Any]:
        """Visszaállítás mentésből. Előtte a mostani állapotról is mentés készül, így visszacsinálható."""
        safety = _backup.create_backup(self._conn, self._path, "visszaallitas", self._clock.now())
        _backup.restore_into(self._conn, self._path, name)
        self._conn.row_factory = sqlite3.Row
        self._migrate(self._conn)  # régebbi verzió mentése is visszaállítható
        _backup.restore_documents(self._conn, self._path)
        return {"ok": True, "safety": safety["name"], "health": self._health()}

    def _health(self, deep: bool = False) -> dict[str, Any]:
        """Az adatbázis épsége és a könyvelés belső egyezései."""
        problems: list[str] = []
        result = self._one("PRAGMA integrity_check")[0]
        if result != "ok":
            problems.append(f"Sérült adatbázisfájl: {result}")
        broken = self._q("PRAGMA foreign_key_check")
        if broken:
            problems.append(f"{len(broken)} sor nem létező rekordra hivatkozik.")
        checks = (
            ("bizonylat tételsorainak összege eltér a végösszegtől",
             """SELECT COUNT(*) FROM transactions t WHERE t.kind != 'transfer'
                AND t.amount != (SELECT COALESCE(SUM(l.amount), 0) FROM lines l WHERE l.transaction_id = t.id)"""),
            ("átvezetésnek nincs célszámlája",
             "SELECT COUNT(*) FROM transactions WHERE kind = 'transfer' AND to_account_id IS NULL"),
            ("átvezetés forrása és célja ugyanaz a számla",
             "SELECT COUNT(*) FROM transactions WHERE kind = 'transfer' AND to_account_id = account_id"),
            ("bizonylat összege nem pozitív",
             "SELECT COUNT(*) FROM transactions WHERE amount <= 0"),
            ("nem átvezetés bizonylatnak célszámlája van",
             "SELECT COUNT(*) FROM transactions WHERE kind != 'transfer' AND to_account_id IS NOT NULL"),
            ("devizás bizonylatnál az eredeti pénznem és összeg nem tartozik össze",
             """SELECT COUNT(*) FROM transactions
                WHERE (orig_currency != '') != (COALESCE(orig_amount, 0) > 0)"""),
            ("utalványos tétel nem illik a vásárlásához",
             """SELECT COUNT(*) FROM transactions v LEFT JOIN transactions t ON t.id = v.voucher_for
                WHERE v.voucher_for IS NOT NULL AND (t.id IS NULL OR v.kind = 'expense' OR t.kind != 'expense'
                  OR COALESCE(v.to_account_id, v.account_id) != t.account_id OR v.amount > t.amount OR v.date != t.date)"""),
            ("árfolyam értéke nem pozitív",
             "SELECT COUNT(*) FROM rates WHERE rate <= 0"),
        )
        for label, sql in checks:
            count = self._one(sql)[0]
            if count:
                problems.append(f"{count} {label}.")
        docs_dir = os.path.join(os.path.dirname(os.path.abspath(self._path)), "hu_penzugyek_docs")
        lost = changed = 0
        for r in self._q("SELECT stored, size, sha256 FROM documents"):
            path = os.path.join(docs_dir, r["stored"])
            if not os.path.isfile(path):
                lost += 1
            elif os.path.getsize(path) != r["size"]:
                changed += 1
            elif deep:  # a teljes tartalom ellenőrzése lassabb, ezért csak kérésre
                with open(path, "rb") as handle:
                    changed += hashlib.sha256(handle.read()).hexdigest() != r["sha256"]
        if lost:
            problems.append(f"{lost} csatolt dokumentum fájlja hiányzik a tárolóból.")
        if changed:
            problems.append(f"{changed} csatolt dokumentum fájlja megsérült vagy megváltozott.")
        # A bejegyzés nélküli fájl nem adathiba (semmi nem hiányzik), ezért nem rontja az eredményt; külön jelezzük.
        stray = len(self._doc_stray_files())
        counts = {
            name: self._one(f"SELECT COUNT(*) FROM {name}")[0]
            for name in ("accounts", "transactions", "lines", "schedules", "budgets")
        }
        return {"ok": not problems, "problems": problems, "counts": counts, "stray_files": stray,
                "schema_version": SCHEMA_VERSION, "checked": self._clock.stamp()}
