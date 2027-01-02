"""Változásnapló: minden módosítás visszakövethető, a törölt bizonylat visszahozható."""

from __future__ import annotations

import json
import logging
from typing import Any

from ..core.exceptions import ValidationError
from .common import MASTER_TABLES, _from_minor

_LOGGER = logging.getLogger(__name__)
KEEP_ROWS = 5000
# Ezek a műveletek változtatnak a költésen – utánuk a költségkeretek állapotát is megnézzük.
SPENDING = frozenset({"tx_save", "tx_delete", "tx_restore", "quick_add", "schedule_confirm", "bank_commit", "bank_undo"})

# művelet → (mit érint, mi történt, olvasható megnevezés)
AUDITED: dict[str, tuple[str, str, str]] = {
    "tx_save": ("transaction", "save", "Bizonylat"),
    "tx_delete": ("transaction", "delete", "Bizonylat törölve"),
    "tx_restore": ("transaction", "restore", "Törölt bizonylat visszahozva"),
    "quick_add": ("transaction", "create", "Bizonylat rögzítve"),
    "account_save": ("account", "save", "Számla"),
    "account_delete": ("account", "delete", "Számla törölve"),
    "master_save": ("master", "save", "Törzsadat"),
    "master_delete": ("master", "delete", "Törzsadat törölve"),
    "schedule_save": ("schedule", "save", "Ütemezés"),
    "schedule_delete": ("schedule", "delete", "Ütemezés törölve"),
    "schedule_confirm": ("schedule", "confirm", "Ütemezett tétel megerősítve"),
    "schedule_skip": ("schedule", "skip", "Ütemezett alkalom kihagyva"),
    "schedule_postpone": ("schedule", "postpone", "Ütemezett alkalom elhalasztva"),
    "schedule_close": ("schedule", "close", "Ütemezés lezárva"),
    "schedule_ext_force": ("schedule", "update", "Ütemezés: Rezsikövető-elsőbbség átállítva"),
    "budget_save": ("budget", "save", "Költségkeret"),
    "budget_delete": ("budget", "delete", "Költségkeret törölve"),
    "goal_save": ("goal", "save", "Megtakarítási cél"),
    "goal_delete": ("goal", "delete", "Megtakarítási cél törölve"),
    "wealth_save": ("wealth", "save", "Vagyontétel"),
    "wealth_delete": ("wealth", "delete", "Vagyontétel törölve"),
    "wealth_value_save": ("wealth", "value", "Vagyontétel értékelve"),
    "wealth_value_delete": ("wealth", "value_delete", "Értékelés törölve"),
    "doc_add": ("document", "create", "Dokumentum csatolva"),
    "doc_delete": ("document", "delete", "Dokumentum törölve"),
    "doc_purge_orphans": ("document", "delete", "Törölt bizonylatok dokumentumai törölve"),
    "rate_save": ("rate", "save", "Árfolyam"),
    "rate_delete": ("rate", "delete", "Árfolyam törölve"),
    "setting_save": ("setting", "update", "Beállítás módosítva"),
    "import_financisto": ("database", "import", "Financisto-importálás"),
    "bank_commit": ("database", "import", "Banki importálás"),
    "bank_undo": ("database", "undo", "Banki importálás visszavonva"),
    "backup_restore": ("database", "restore", "Visszaállítás mentésből"),
}
_TABLES = {"account": "accounts", "schedule": "schedules", "budget": "budgets", "rate": "rates", "goal": "goals", "wealth": "wealth_items", "document": "documents"}
_MASTER_LABEL = {"partners": "Partner", "categories": "Kategória", "cost_centers": "Költséghely", "locations": "Hely"}
_KIND = {"expense": "kiadás", "income": "bevétel", "transfer": "átvezetés"}
_MONEY_FIELDS = ("amount", "opening_balance", "credit_limit", "to_amount", "orig_amount", "target", "saved")


class Audit:
    """A módosító műveletek naplózása ugyanabban az adatbázis-tranzakcióban, mint maga a művelet."""

    def _audit_id(self, method: str, params: dict[str, Any]) -> int | None:
        for holder in (params, params.get("tx") or {}, params.get("schedule") or {}, params.get("budget") or {}, params.get("goal") or {}, params.get("item") or {}):
            try:
                if holder.get("id") not in (None, ""):
                    return int(holder["id"])
            except (TypeError, ValueError, AttributeError):
                continue
        return None

    def _audit_before(self, method: str, params: dict[str, Any]) -> dict[str, Any] | None:
        """A módosítás előtti állapot – ebből derül ki, mi változott, és ebből hozható vissza a törölt bizonylat."""
        if method not in AUDITED or method in ("wealth_value_save", "wealth_value_delete"):
            return None  # az értékelésnél az azonosító nem a vagyontételé
        entity = AUDITED[method][0]
        ident = self._audit_id(method, params)
        if ident is None:
            return None
        try:
            if entity == "transaction":
                return self._tx_get(ident)
            table = _TABLES.get(entity) or (params.get("table") if params.get("table") in MASTER_TABLES else None)
            if not table:
                return None
            row = self._one(f"SELECT * FROM {table} WHERE id = ?", (ident,))
            if not row:
                return None
            data = dict(row)
            for field in _MONEY_FIELDS:
                if isinstance(data.get(field), int):
                    data[field] = _from_minor(data[field])
            return data
        except ValidationError:
            return None

    def _audit_tx_text(self, tx: dict[str, Any]) -> str:
        sign = {"expense": "−", "income": "+"}.get(tx.get("kind"), "")
        who = tx.get("partner_name") or (f"→ {tx.get('to_account_name')}" if tx.get("kind") == "transfer" else _KIND.get(tx.get("kind"), ""))
        amount = f"{tx.get('amount', 0):,.2f}".replace(",", " ").replace(".", ",")
        text = f"{tx.get('date', '')} · {who} · {sign}{amount} {tx.get('currency', '')} · {tx.get('account_name', '')}"
        if tx.get("voucher"):
            part = f"{tx['voucher']['amount']:,.2f}".replace(",", " ").replace(".", ",")
            text += f" · ebből utalvánnyal {part} {tx.get('currency', '')}"
        return text

    def _audit_after(
        self, method: str, params: dict[str, Any], result: Any, before: dict[str, Any] | None, source: str
    ) -> list[tuple[str, dict[str, Any]]]:
        """Naplósor írása; visszaadja a Home Assistant felé kibocsátandó eseményeket."""
        if method not in AUDITED:
            return []
        entity, action, label = AUDITED[method]
        ident = self._audit_id(method, params)
        new_id = result.get("id") if isinstance(result, dict) else None
        after: dict[str, Any] | None = None
        summary = ""
        events: list[tuple[str, dict[str, Any]]] = []
        if entity == "transaction":
            if action == "delete":
                summary = self._audit_tx_text(before) if before else f"#{ident}"
                if before:
                    events.append(("transaction_deleted", self._audit_event(before)))
            else:
                after = self._tx_get(new_id or ident)
                summary = self._audit_tx_text(after)
                created = before is None
                if action == "save":
                    action = "create" if created else "update"
                    label = "Bizonylat rögzítve" if created else "Bizonylat módosítva"
                events.append(("transaction_created" if created else "transaction_updated", self._audit_event(after)))
            ident = new_id or ident
        elif entity == "schedule" and action == "confirm":
            tx_id = result.get("transaction_id") or result.get("tx_id") or new_id if isinstance(result, dict) else None
            summary = (before or {}).get("name", "")
            if tx_id:
                after = self._tx_get(tx_id)
                summary = f"{summary} · {self._audit_tx_text(after)}"
                events.append(("transaction_created", self._audit_event(after) | {"schedule_id": ident}))
        else:
            if action == "save":
                action = "create" if before is None else "update"
                label = f"{label} {'felvéve' if before is None else 'módosítva'}"
            if entity == "master":
                label = label.replace("Törzsadat", _MASTER_LABEL.get(params.get("table"), "Törzsadat"))
            source_data = params.get("schedule") or params.get("budget") or params.get("goal") or params.get("item") or params
            name = (source_data.get("name") if isinstance(source_data, dict) else None) or (before or {}).get("name")
            if entity == "rate":
                name = f"{params.get('currency') or (before or {}).get('currency', '')} {params.get('date') or (before or {}).get('date', '')}".strip()
            if method == "wealth_value_save":
                owner = self._one("SELECT name, currency FROM wealth_items WHERE id=?", (params.get("item_id"),))
                name = f"{owner['name'] if owner else ''}: {params.get('value')} {owner['currency'] if owner else ''}".strip()
                ident = params.get("item_id")
            if entity == "setting":
                name = f"{params.get('key')} = {params.get('value')}"
            if entity == "database":
                name = params.get("name") or (isinstance(result, dict) and result.get("name")) or (
                    f"{result.get('transactions')} bizonylat" if isinstance(result, dict) and "transactions" in result else "")
            summary = str(name or "")
            ident = new_id or ident
            after = {k: v for k, v in (source_data if isinstance(source_data, dict) else {}).items() if k not in ("data_b64", "rows")} or None
            if entity == "document":
                summary = str(params.get("name") or (isinstance(result, dict) and result.get("name")) or (before or {}).get("name") or "")
        self._conn.execute(
            "INSERT INTO audit_log (at, entity, entity_id, action, label, summary, old_data, new_data, source)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (
                self._clock.stamp(), entity, ident, action, label, summary[:300],
                json.dumps(before, ensure_ascii=False, default=str) if before else None,
                json.dumps(after, ensure_ascii=False, default=str) if after else None,
                source,
            ),
        )
        self._conn.execute("DELETE FROM audit_log WHERE id <= (SELECT MAX(id) FROM audit_log) - ?", (KEEP_ROWS,))
        return events

    def _budget_states(self) -> dict[int, dict[str, Any]]:
        return {b["id"]: b for b in self._budget_list()}

    def _budget_events(self, before: dict[int, dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
        """Esemény, ha egy keret a módosítás hatására figyelmeztető vagy túllépett állapotba került."""
        rank = {"ok": 0, "warn": 1, "over": 2}
        events = []
        for ident, now in self._budget_states().items():
            was = before.get(ident, {}).get("status", "ok")
            if rank.get(now["status"], 0) > rank.get(was, 0):
                events.append((
                    "budget_exceeded" if now["status"] == "over" else "budget_warning",
                    {"budget_id": ident, "name": now["name"], "amount": now["amount"], "spent": now["spent"],
                     "projected": now["projected"], "currency": now.get("currency", self._currency)},
                ))
        return events

    @staticmethod
    def _audit_event(tx: dict[str, Any]) -> dict[str, Any]:
        return {
            "transaction_id": tx["id"], "kind": tx["kind"], "amount": tx["amount"], "currency": tx["currency"],
            "date": tx["date"], "account": tx["account_name"], "partner": tx.get("partner_name"),
            "category": (tx["lines"][0].get("category_name") if tx.get("lines") else None),
        }

    def _audit_list(self, limit: int = 50, offset: int = 0, entity: str | None = None) -> dict[str, Any]:
        where, args = "", []
        if entity:
            where, args = "WHERE entity = ?", [entity]
        total = self._one(f"SELECT COUNT(*) FROM audit_log {where}", args)[0]
        rows = self._q(
            f"SELECT id, at, entity, entity_id, action, label, summary, source, restored_id,"
            f" old_data IS NOT NULL AS has_old FROM audit_log {where} ORDER BY id DESC LIMIT ? OFFSET ?",
            [*args, min(max(int(limit), 1), 500), max(int(offset), 0)],
        )
        return {
            "total": total,
            "items": [
                {
                    "id": r["id"], "at": r["at"], "entity": r["entity"], "entity_id": r["entity_id"], "action": r["action"],
                    "label": r["label"], "summary": r["summary"], "source": r["source"],
                    "can_restore": r["entity"] == "transaction" and r["action"] == "delete" and bool(r["has_old"]) and r["restored_id"] is None,
                    "restored": r["restored_id"] is not None,
                }
                for r in rows
            ],
        }

    def _tx_restore(self, audit_id: int) -> dict[str, Any]:
        """Törölt bizonylat visszahozása a naplóban őrzött állapotából (új azonosítóval)."""
        row = self._one("SELECT * FROM audit_log WHERE id = ?", (int(audit_id),))
        if not row or row["entity"] != "transaction" or row["action"] != "delete" or not row["old_data"]:
            raise ValidationError("Ez a naplósor nem törölt bizonylat.")
        if row["restored_id"] is not None:
            raise ValidationError("Ezt a bizonylatot már visszahoztad.")
        old = json.loads(row["old_data"])
        tx = {k: old.get(k) for k in ("kind", "date", "time", "status", "account_id", "to_account_id", "to_amount", "amount",
                                       "partner_name", "location_id", "note", "orig_currency", "orig_amount", "voucher")}
        tx["lines"] = [{k: ln.get(k) for k in ("category_id", "cost_center_id", "amount", "note")} for ln in old.get("lines") or []]
        new_id = self._tx_save(tx)["id"]
        # A törölt bizonylat megmaradt dokumentumai visszakerülnek hozzá.
        if old.get("id"):
            self._conn.execute("UPDATE documents SET tx_id = ? WHERE tx_id IS NULL AND orig_tx_id = ?", (new_id, old["id"]))
            self._conn.execute("UPDATE documents SET orig_tx_id = ? WHERE tx_id = ?", (new_id, new_id))
        self._conn.execute("UPDATE audit_log SET restored_id = ? WHERE id = ?", (new_id, int(audit_id)))
        return {"id": new_id}
