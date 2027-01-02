"""Financisto biztonsági mentés importálása."""

from __future__ import annotations

import base64
import gzip
import re
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from .. import backup as _backup
from ..core.exceptions import ValidationError
from .common import (
    PATH_SEP,
    TX_STATUSES,
    _FIN_ACCOUNT_TYPES,
    _FIN_FREQS,
    _add_months,
    _from_minor,
    _next_date,
)


class Financisto:
    """Financisto biztonsági mentés importálása."""

    # ------------------------------------------------- Financisto-importálás

    @staticmethod
    def _financisto_parse(data_b64: str) -> dict[str, list[dict[str, str]]]:
        try:
            raw = base64.b64decode(data_b64, validate=False)
            if raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            text = raw.decode("utf-8")
        except Exception as err:  # noqa: BLE001
            raise ValidationError("A fájl nem olvasható Financisto mentésként.") from err
        entities: dict[str, list[dict[str, str]]] = {}
        record: dict[str, str] | None = None
        last_key: str | None = None
        for line in text.splitlines():
            if line.startswith("$ENTITY:"):
                record, last_key = {}, None
                entities.setdefault(line[8:].strip(), []).append(record)
            elif line == "$$":
                record = None
            elif record is not None:
                key, sep, value = line.partition(":")
                if sep and re.fullmatch(r"[a-z_0-9]+", key):
                    record[key], last_key = value, key
                elif last_key:
                    record[last_key] += "\n" + line  # többsoros megjegyzés
        if "account" not in entities or "transactions" not in entities:
            raise ValidationError("A fájl nem Financisto mentés (hiányzó számlák vagy tételek).")
        return entities

    @staticmethod
    def _financisto_next_due(tpl: dict[str, str], zone: Any, today: date) -> tuple | None:
        """Financisto ismétlődés → (ismétlődés, köz, következő nap, záró nap)."""
        parts = (tpl.get("recurrence") or "").split("~")
        if len(parts) < 2:
            return None
        freq = _FIN_FREQS.get(parts[1].split(":", 1)[0])
        if not freq:
            return None
        try:
            start = datetime.fromisoformat(parts[0]).date()
        except ValueError:
            return None
        interval = int(m.group(1)) if (m := re.search(r"interval@(\d+)", parts[1])) else 1
        interval = max(interval, 1)
        anchor = start.day
        occurrence = start
        if freq == "monthly":
            if m := re.search(r"monthly_pattern_params_0@(\d+)", parts[1]):
                anchor = min(max(int(m.group(1)), 1), 31)
            occurrence = _add_months(start, 0, anchor)
            if occurrence < start:
                occurrence = _add_months(start, 1, anchor)
        last_ms = int(tpl.get("last_recurrence") or 0)
        last = datetime.fromtimestamp(last_ms / 1000, zone).date() if last_ms else start
        # Az első olyan alkalom, amelyet a Financisto még nem könyvelt le.
        for _ in range(5000):
            if occurrence > last:
                break
            occurrence = _next_date(freq, interval, anchor, occurrence)
        end_date = None
        if len(parts) > 2 and (m := re.search(r"(\d{4}-\d{2}-\d{2})", parts[2])):
            end_date = m.group(1)
        return freq, interval, occurrence, end_date, anchor

    def _import_financisto(
        self, data_b64: str, tz: str | None = None, replace: bool = False
    ) -> dict[str, Any]:
        """Teljes Financisto biztonsági mentés (.backup) betöltése."""
        ents = self._financisto_parse(data_b64)
        existing = self._one(
            """SELECT (SELECT COUNT(*) FROM accounts) + (SELECT COUNT(*) FROM transactions)
                    + (SELECT COUNT(*) FROM schedules) + (SELECT COUNT(*) FROM categories) AS n"""
        )["n"]
        if existing and not replace:
            raise ValidationError(
                "Az adatbázis nem üres. Az importálás minden meglévő adatot lecserél – "
                "ezt külön meg kell erősíteni."
            )
        backup_name = None
        if existing:
            # A lecserélés előtt mentés készül a meglévő adatokról – az importálás így visszacsinálható.
            backup_name = _backup.create_backup(self._conn, self._path, "import", self._clock.now())["name"]
        # Az azonos nevű és pénznemű számla megtartja az azonosítóját: a szenzora és annak előzménye így megmarad.
        old_ids = {(a["name"].casefold(), a["currency"]): a["id"] for a in self._q("SELECT id, name, currency FROM accounts")}
        for table in ("ext_booked", "ext_agreed", "ext_manual", "ext_links", "schedule_occ", "budget_cost_centers", "budget_categories", "budgets", "lines", "transactions", "schedules",
                      "accounts", "partners", "cost_centers", "locations", "rates"):
            self._conn.execute(f"DELETE FROM {table}")
        # Egyetlen utasítással törlünk: az SQLite az utasítás végén ellenőrzi a szülő–gyerek
        # hivatkozást, így nem kell előbb leválasztani az alkategóriákat (az azonos nevű,
        # de más szülő alatti kategóriák miatt a leválasztás névütközést okozna).
        self._conn.execute("DELETE FROM categories")

        try:
            zone = ZoneInfo(tz) if tz else None
        except Exception:  # noqa: BLE001 - ismeretlen időzóna: a szerver helyi ideje
            zone = None

        def title(rec: dict[str, str]) -> str:
            return (rec.get("title") or "").strip()

        def to_date(ms: Any) -> date:
            return datetime.fromtimestamp(int(ms) / 1000, zone).date()

        # --- pénznemek és számlák
        currencies = {c["_id"]: (c.get("name") or self._currency).upper() for c in ents.get("currency", [])}
        account_ids: dict[str, int] = {}
        account_cur: dict[str, str] = {}
        used_names: set[str] = set()
        for acc in ents["account"]:
            name = title(acc) or f"Számla {acc['_id']}"
            base, n = name, 2
            while name.casefold() in used_names:
                name, n = f"{base} ({n})", n + 1
            used_names.add(name.casefold())
            currency = currencies.get(acc.get("currency_id", ""), self._currency)
            account_cur[acc["_id"]] = currency
            account_ids[acc["_id"]] = self._conn.execute(
                "INSERT INTO accounts (id, name, type, opening_balance, archived, currency,"
                " credit_limit, info) VALUES (?,?,?,0,?,?,?,?)",
                (
                    old_ids.get((name.casefold(), currency)),  # None: új azonosító
                    name,
                    _FIN_ACCOUNT_TYPES.get(acc.get("type", ""), "other"),
                    0 if acc.get("is_active", "1") == "1" else 1,
                    currency,
                    abs(int(acc.get("total_limit") or 0)),
                    " #".join(
                        x for x in ((acc.get("issuer") or "").strip(), (acc.get("number") or "").strip()) if x
                    ),
                ),
            ).lastrowid

        # --- árfolyamok: 1 deviza hány fő pénznem (a fordított irányt invertáljuk)
        rates_loaded = 0
        default_id = next(
            (c["_id"] for c in ents.get("currency", []) if c.get("is_default") == "1"), None
        )
        for rec in ents.get("currency_exchange_rate", []):
            if default_id not in (rec.get("from_currency_id"), rec.get("to_currency_id")):
                continue  # csak az alap pénznemhez mért árfolyam használható
            src = currencies.get(rec.get("from_currency_id", ""))
            dst = currencies.get(rec.get("to_currency_id", ""))
            try:
                value = float(rec.get("rate") or 0)
            except ValueError:
                continue
            if not src or not dst or src == dst or value <= 0:
                continue
            if dst == self._currency:
                foreign = src
            elif src == self._currency:
                foreign, value = dst, 1 / value
            else:
                continue
            self._conn.execute(
                "INSERT OR REPLACE INTO rates (currency, date, rate) VALUES (?,?,?)",
                (foreign, to_date(rec.get("rate_date") or 0).isoformat(), round(value, 4)),
            )
            rates_loaded += 1

        # --- kategóriák (a Financisto „nested set” fájából szülő–gyerek fa)
        category_ids: dict[str, int] = {}
        stack: list[dict[str, str]] = []
        siblings: set[tuple[int | None, str]] = set()
        for cat in sorted(ents.get("category", []), key=lambda c: int(c.get("left", 0))):
            if int(cat["_id"]) <= 0:
                continue
            while stack and int(stack[-1].get("right", 0)) < int(cat.get("left", 0)):
                stack.pop()
            parent = category_ids[stack[-1]["_id"]] if stack else None
            name = (title(cat) or f"Kategória {cat['_id']}").replace(PATH_SEP.strip(), "-")
            base, n = name, 2
            while (parent, name.casefold()) in siblings:
                name, n = f"{base} ({n})", n + 1
            siblings.add((parent, name.casefold()))
            category_ids[cat["_id"]] = self._conn.execute(
                "INSERT INTO categories (name, archived, parent_id) VALUES (?,?,?)",
                (name, 0 if cat.get("is_active", "1") == "1" else 1, parent),
            ).lastrowid
            stack.append(cat)

        # --- partnerek, költséghelyek, helyek (név szerint összevonva)
        def load_master(entity: str, table: str) -> dict[str, int]:
            mapping: dict[str, int] = {}
            by_name: dict[str, int] = {}
            for rec in ents.get(entity, []):
                name = title(rec)
                if not name:
                    continue
                key = name.casefold()
                if key not in by_name:
                    by_name[key] = self._conn.execute(
                        f"INSERT INTO {table} (name, archived) VALUES (?,?)",
                        (name, 0 if rec.get("is_active", "1") == "1" else 1),
                    ).lastrowid
                mapping[rec["_id"]] = by_name[key]
            return mapping

        partner_ids = load_master("payee", "partners")
        cost_center_ids = load_master("project", "cost_centers")
        location_ids = load_master("locations", "locations")

        # --- tételek
        all_tx = ents["transactions"]
        children: dict[str, list[dict[str, str]]] = {}
        for tx in all_tx:
            if tx.get("parent_id", "0") not in ("0", ""):
                children.setdefault(tx["parent_id"], []).append(tx)

        def make_lines(tx: dict[str, str], sign: int, total: int) -> list[dict[str, Any]]:
            kids = sorted(children.get(tx["_id"], []), key=lambda k: int(k["_id"]))
            if not kids:
                return [
                    {
                        "category_id": category_ids.get(tx.get("category_id", "")),
                        "cost_center_id": cost_center_ids.get(tx.get("project_id", "")),
                        "amount": total,
                        "note": "",
                    }
                ]
            lines = [
                {
                    "category_id": category_ids.get(kid.get("category_id", "")),
                    "cost_center_id": cost_center_ids.get(kid.get("project_id", "")),
                    "amount": sign * int(kid.get("from_amount") or 0),
                    "note": (kid.get("note") or "").strip(),
                }
                for kid in kids
            ]
            lines = [ln for ln in lines if ln["amount"] != 0]
            diff = total - sum(ln["amount"] for ln in lines)
            if diff != 0 or not lines:
                stats["split_fixed"] += 1
                lines.append(
                    {"category_id": None, "cost_center_id": None, "amount": diff or total,
                     "note": "Felosztási eltérés (import)"}
                )
            return lines

        def header(tx: dict[str, str]) -> dict[str, Any] | None:
            amount = int(tx.get("from_amount") or 0)
            src = account_ids.get(tx.get("from_account_id", ""))
            if amount == 0 or src is None:
                return None
            head = {
                "account_id": src,
                "to_account_id": None,
                "to_amount": None,
                "partner_id": partner_ids.get(tx.get("payee_id", "")),
                "location_id": location_ids.get(tx.get("location_id", "")),
                "amount": abs(amount),
                "note": (tx.get("note") or "").strip(),
            }
            if head["location_id"] is None:
                # Felosztott bizonylatnál a hely a tételsorokon van: ha egyezik, átvesszük.
                places = {
                    location_ids.get(kid.get("location_id", ""))
                    for kid in children.get(tx["_id"], [])
                } - {None}
                if len(places) == 1:
                    head["location_id"] = places.pop()
            orig_cur = currencies.get(tx.get("original_currency_id", ""))
            orig_amount = abs(int(tx.get("original_from_amount") or 0))
            if orig_cur and orig_amount and orig_cur != account_cur[tx["from_account_id"]]:
                head.update(orig_currency=orig_cur, orig_amount=orig_amount)
            dst = tx.get("to_account_id", "0")
            if dst not in ("0", ""):
                if dst not in account_ids or account_ids[dst] == src:
                    return None
                head.update(kind="transfer", to_account_id=account_ids[dst], partner_id=None,
                            orig_currency="", orig_amount=None)
                if account_cur[dst] != account_cur[tx["from_account_id"]]:
                    head["to_amount"] = abs(int(tx.get("to_amount") or 0)) or None
                    if head["to_amount"] is None:
                        return None
            else:
                head["kind"] = "income" if amount > 0 else "expense"
            return head

        stats = {"transactions": 0, "lines": 0, "transfers": 0, "opening": 0, "skipped": 0,
                 "split_fixed": 0, "schedules": 0, "schedules_skipped": [], "templates_skipped": 0}
        for tx in sorted(all_tx, key=lambda t: int(t["_id"])):
            if tx.get("parent_id", "0") not in ("0", ""):
                continue
            template = tx.get("is_template", "0")
            if template == "1":
                stats["templates_skipped"] += 1
                continue
            head = header(tx)
            if template == "2":
                payee = next(
                    (title(p) for p in ents.get("payee", []) if p["_id"] == tx.get("payee_id")), ""
                )
                category = next(
                    (title(c) for c in ents.get("category", []) if c["_id"] == tx.get("category_id")),
                    "",
                )
                name = (
                    (tx.get("template_name") or "").strip()
                    or " – ".join(x for x in (payee, (tx.get("note") or "").strip()) if x)
                    or category
                    or "Ütemezett tétel"
                )
                due = self._financisto_next_due(tx, zone, self._today())
                if head is None or due is None or head["to_amount"] is not None:
                    stats["schedules_skipped"].append(name)
                    continue
                freq, interval, next_due, end_date, anchor = due
                sign = 1 if head["kind"] == "income" else -1
                lines = [] if head["kind"] == "transfer" else make_lines(tx, sign, head["amount"])
                active = not (end_date and next_due.isoformat() > end_date)
                self._schedule_insert(name, head, lines, freq, interval, next_due, end_date,
                                      active, anchor_day=anchor)
                stats["schedules"] += 1
                continue
            if head is None:
                stats["skipped"] += 1
                continue
            note = head["note"]
            is_opening = (
                head["kind"] == "income"
                and tx.get("category_id", "0") in ("0", "")
                and tx.get("payee_id", "0") in ("0", "")
                and tx["_id"] not in children
                and re.match(r"(Nyitó összeg|Nyitó egyenleg|Opening amount)\b", note)
            )
            if is_opening:
                self._conn.execute(
                    "UPDATE accounts SET opening_balance = opening_balance + ? WHERE id = ?",
                    (int(tx["from_amount"]), head["account_id"]),
                )
                stats["opening"] += 1
                continue
            if head["kind"] == "transfer":
                lines = []
                stats["transfers"] += 1
            else:
                lines = make_lines(tx, 1 if head["kind"] == "income" else -1, head["amount"])
            head["time"] = datetime.fromtimestamp(int(tx["datetime"]) / 1000, zone).strftime("%H:%M")
            head["status"] = tx.get("status") if tx.get("status") in TX_STATUSES else "UR"
            self._tx_write(head, lines, to_date(tx["datetime"]))
            stats["transactions"] += 1
            stats["lines"] += len(lines)

        # --- költségkeretek (az ismétlődő példányok közül csak az eredeti)
        budgets_loaded = 0
        seen_budgets: set[str] = set()
        for bud in ents.get("budget", []):
            name = title(bud)
            cat_ids = [category_ids[c] for c in (bud.get("category_id") or "").split(",")
                       if c in category_ids]
            amount = abs(int(bud.get("amount") or 0))
            if (not name or not cat_ids or not amount or name.casefold() in seen_budgets
                    or bud.get("parent_budget_id", "0") not in ("0", "")):
                continue
            seen_budgets.add(name.casefold())
            bid = self._conn.execute(
                "INSERT INTO budgets (name, amount) VALUES (?,?)", (name, amount)
            ).lastrowid
            self._conn.executemany(
                "INSERT INTO budget_categories (budget_id, category_id) VALUES (?,?)",
                [(bid, c) for c in sorted(set(cat_ids))],
            )
            budgets_loaded += 1

        # --- ellenőrzés: az egyenlegek egyezzenek a Financistóban tárolttal
        ours = {a["id"]: a for a in self._accounts()}
        mismatches = []
        for acc in ents["account"]:
            mine = ours[account_ids[acc["_id"]]]
            theirs = _from_minor(int(acc.get("total_amount") or 0))
            if abs(mine["balance"] - theirs) > 0.004:
                mismatches.append({"name": mine["name"], "imported": mine["balance"], "financisto": theirs})
        stats.update(
            accounts=len(account_ids),
            categories=len(category_ids),
            partners=len(set(partner_ids.values())),
            cost_centers=len(set(cost_center_ids.values())),
            locations=len(set(location_ids.values())),
            budgets=budgets_loaded,
            rates=rates_loaded,
            balance_mismatches=mismatches,
        )
        stats["backup"] = backup_name
        return stats
