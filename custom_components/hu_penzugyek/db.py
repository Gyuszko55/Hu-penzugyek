"""SQLite tárolás és üzleti logika a Pénzügyek integrációhoz.

Ez a modul szándékosan nem importál semmit a Home Assistantból, így
önállóan is tesztelhető. Minden hívás a `Database.call()` metóduson megy át.

Az összegek az adatbázisban egész számként (század egységben) vannak tárolva,
hogy az összegzések ne torzuljanak lebegőpontos kerekítés miatt.
"""

from __future__ import annotations

import base64
import calendar
import gzip
import json
import re
import sqlite3
import threading
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from . import backup as _backup
from .core import money
from .core.dates import Clock
from .core.exceptions import ValidationError

SCHEMA_VERSION = 12

KINDS = ("expense", "income", "transfer")
FREQS = ("once", "daily", "weekly", "monthly", "yearly")
ACCOUNT_TYPES = ("bank", "cash", "card", "credit", "savings", "other")
# A bizonylat fizetési állapota (a Financisto szerint): függőben, nem egyeztetett, elszámolva, egyeztetve.
TX_STATUSES = ("PN", "UR", "CL", "RC")
SETTING_KEYS = ("rezsi_home",)  # a Rezsikövető figyelembe vett háztartása (entry_id); hiányában mind
MASTER_TABLES = ("partners", "cost_centers", "categories", "locations")
PATH_SEP = " › "

READ_METHODS = {
    "bootstrap",
    "summary",
    "tx_list",
    "tx_get",
    "tx_export",
    "account_history",
    "backup_list",
    "backup_download",
    "health",
    "partner_defaults",
    "schedule_list",
    "forecast",
    "report",
    "report_monthly",
    "rate_list",
    "statement",
    "entries",
    "budget_list",
    "ext_state",
}
WRITE_METHODS = {
    "account_save",
    "account_delete",
    "master_save",
    "master_delete",
    "tx_save",
    "tx_delete",
    "quick_add",
    "schedule_save",
    "schedule_delete",
    "schedule_confirm",
    "schedule_skip",
    "ext_cover",
    "schedule_ext_force",
    "backup_create",
    "backup_delete",
    "backup_restore",
    "import_financisto",
    "rate_save",
    "rate_delete",
    "budget_save",
    "budget_delete",
    "schedule_postpone",
    "schedule_close",
    "ext_book",
    "setting_save",
}
API_METHODS = READ_METHODS | WRITE_METHODS

_SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    type TEXT NOT NULL DEFAULT 'bank',
    opening_balance INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0,
    currency TEXT NOT NULL DEFAULT '',
    credit_limit INTEGER NOT NULL DEFAULT 0,
    info TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS partners (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS cost_centers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0,
    parent_id INTEGER REFERENCES categories(id)
);
CREATE TABLE IF NOT EXISTS locations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    to_account_id INTEGER REFERENCES accounts(id),
    partner_id INTEGER REFERENCES partners(id),
    amount INTEGER NOT NULL,
    lines TEXT NOT NULL DEFAULT '[]',
    freq TEXT NOT NULL DEFAULT 'monthly',
    interval_n INTEGER NOT NULL DEFAULT 1,
    anchor_day INTEGER NOT NULL DEFAULT 1,
    next_due TEXT NOT NULL,
    end_date TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    kind TEXT NOT NULL,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    to_account_id INTEGER REFERENCES accounts(id),
    partner_id INTEGER REFERENCES partners(id),
    amount INTEGER NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    schedule_id INTEGER REFERENCES schedules(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    location_id INTEGER REFERENCES locations(id),
    to_amount INTEGER,
    time TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'UR',
    orig_currency TEXT NOT NULL DEFAULT '',
    orig_amount INTEGER
);
CREATE TABLE IF NOT EXISTS lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
    category_id INTEGER REFERENCES categories(id),
    cost_center_id INTEGER REFERENCES cost_centers(id),
    amount INTEGER NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS rates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    currency TEXT NOT NULL,
    date TEXT NOT NULL,
    rate REAL NOT NULL,
    UNIQUE (currency, date)
);
CREATE TABLE IF NOT EXISTS budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    amount INTEGER NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS budget_categories (
    budget_id INTEGER NOT NULL REFERENCES budgets(id) ON DELETE CASCADE,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    PRIMARY KEY (budget_id, category_id)
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ext_booked (
    key TEXT PRIMARY KEY,
    tx_id INTEGER NOT NULL REFERENCES transactions(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS ext_links (
    key TEXT PRIMARY KEY,
    account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    cost_center_id INTEGER REFERENCES cost_centers(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS schedule_occ (
    schedule_id INTEGER NOT NULL REFERENCES schedules(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    status TEXT NOT NULL,
    moved_to TEXT,
    PRIMARY KEY (schedule_id, date)
);
CREATE TABLE IF NOT EXISTS budget_cost_centers (
    budget_id INTEGER NOT NULL REFERENCES budgets(id) ON DELETE CASCADE,
    cost_center_id INTEGER NOT NULL REFERENCES cost_centers(id),
    PRIMARY KEY (budget_id, cost_center_id)
);
CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(date);
CREATE INDEX IF NOT EXISTS idx_tx_account ON transactions(account_id);
CREATE INDEX IF NOT EXISTS idx_lines_tx ON lines(transaction_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_cat_unique ON categories(COALESCE(parent_id, 0), name);
"""

_MIGRATE_V1 = """
BEGIN;
ALTER TABLE accounts ADD COLUMN currency TEXT NOT NULL DEFAULT '';
CREATE TABLE categories_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0,
    parent_id INTEGER REFERENCES categories(id)
);
INSERT INTO categories_new (id, name, archived) SELECT id, name, archived FROM categories;
DROP TABLE categories;
ALTER TABLE categories_new RENAME TO categories;
CREATE TABLE IF NOT EXISTS locations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    archived INTEGER NOT NULL DEFAULT 0
);
ALTER TABLE transactions ADD COLUMN location_id INTEGER REFERENCES locations(id);
ALTER TABLE transactions ADD COLUMN to_amount INTEGER;
COMMIT;
"""

# Kimutatás-csoportosítások: a nyers SQL kulcs, amelyet Python oldalon
# oldunk fel névre (a kategóriáknál teljes útvonalra vagy főkategóriára).
_GROUPS = {
    "partner": "t.partner_id",
    "cost_center": "l.cost_center_id",
    "category": "l.category_id",
    "category_top": "l.category_id",
    "location": "t.location_id",
    "account": "t.account_id",
    "month": "substr(t.date, 1, 7)",
}

_REPORT_FROM = """
    FROM lines l
    JOIN transactions t ON t.id = l.transaction_id
    JOIN accounts a ON a.id = t.account_id
"""

# Összeg a fő pénznemre váltva: a tétel napján érvényes (annál nem későbbi)
# árfolyamon; ha csak későbbi van, a legkorábbin. Árfolyam nélkül NULL.
_CONVERT = (
    "l.amount * CASE WHEN a.currency = ? THEN 1.0 ELSE COALESCE("
    "(SELECT r.rate FROM rates r WHERE r.currency = a.currency AND r.date <= t.date"
    " ORDER BY r.date DESC LIMIT 1),"
    "(SELECT r.rate FROM rates r WHERE r.currency = a.currency ORDER BY r.date LIMIT 1)) END"
)

_FIN_ACCOUNT_TYPES = {
    "CASH": "cash",
    "BANK": "bank",
    "DEBIT_CARD": "card",
    "CREDIT_CARD": "credit",
    "ASSET": "savings",
}
_FIN_FREQS = {"DAILY": "daily", "WEEKLY": "weekly", "MONTHLY": "monthly", "YEARLY": "yearly"}


def _to_minor(value: Any) -> int:
    try:
        return money.to_minor(value)
    except (TypeError, ValueError) as err:
        raise ValidationError("Érvénytelen összeg.") from err


_from_minor = money.from_minor


def _parse_date(value: Any, field: str = "dátum") -> date:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as err:
        raise ValidationError(f"Érvénytelen {field}.") from err


def _sort_key(text: str | None) -> str:
    """Ékezetfüggetlen rendezőkulcs (É az E mellé kerül, nem a Z után)."""
    base = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in base if not unicodedata.combining(ch)).casefold()


def _opt_int(value: Any) -> int | None:
    if value in (None, "", 0, "0"):
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as err:
        raise ValidationError("Érvénytelen azonosító.") from err


def _add_months(cur: date, months: int, anchor: int) -> date:
    idx = cur.month - 1 + months
    year = cur.year + idx // 12
    month = idx % 12 + 1
    day = min(anchor, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _next_date(freq: str, n: int, anchor: int, cur: date) -> date | None:
    if freq == "daily":
        return cur + timedelta(days=n)
    if freq == "weekly":
        return cur + timedelta(weeks=n)
    if freq == "monthly":
        return _add_months(cur, n, anchor)
    if freq == "yearly":
        return _add_months(cur, 12 * n, anchor)
    return None


def _prev_range(d_from: date, d_to: date) -> tuple[date, date]:
    """Az összehasonlításhoz használt, közvetlenül megelőző időszak."""
    last_day = calendar.monthrange(d_to.year, d_to.month)[1]
    if d_from.day == 1 and d_to.day == last_day:
        months = (d_to.year - d_from.year) * 12 + d_to.month - d_from.month + 1
        p_from = _add_months(d_from, -months, 1)
        p_to = d_from - timedelta(days=1)
        return p_from, p_to
    length = (d_to - d_from).days
    p_to = d_from - timedelta(days=1)
    return p_to - timedelta(days=length), p_to


class Database:
    """Egyetlen SQLite fájl köré épített, szálbiztos adatréteg."""

    def __init__(self, path: str, currency: str = "HUF", now: Any = None) -> None:
        self._path = path
        self._currency = (currency or "HUF").upper()
        # Az idő forrása: az integráció a Home Assistant időzónás óráját adja át.
        self._clock = Clock(now)
        self.startup_backup: dict[str, Any] | None = None
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None

    # ------------------------------------------------------------------ alap

    def open(self) -> None:
        conn = sqlite3.connect(self._path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if 0 < version < SCHEMA_VERSION:
            # Sémaváltás előtt mindig készül mentés: a frissítés nem veszélyeztetheti a meglévő adatokat.
            self.startup_backup = _backup.create_backup(conn, self._path, "frissites", self._clock.now())
        self._migrate(conn)
        self._conn = conn

    def _migrate(self, conn: sqlite3.Connection) -> None:
        """A séma naprakésszé tétele – új és régi (akár mentésből visszaállított) adatbázison is."""
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise ValidationError(
                "Az adatbázis újabb verzióval készült, mint a telepített integráció. Frissítsd az integrációt."
            )
        if version == 1:
            # 0.1.0-s adatbázis: pénznem, kategória-hierarchia, helyek.
            conn.execute("PRAGMA foreign_keys = OFF")
            conn.executescript(_MIGRATE_V1)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(_SCHEMA)
        # Későbbi verziókban bevezetett oszlopok pótlása régebbi adatbázison.
        for table, column, ddl in (
            ("accounts", "credit_limit", "INTEGER NOT NULL DEFAULT 0"),
            ("accounts", "info", "TEXT NOT NULL DEFAULT ''"),
            ("transactions", "time", "TEXT NOT NULL DEFAULT ''"),
            ("transactions", "status", "TEXT NOT NULL DEFAULT 'UR'"),
            ("transactions", "orig_currency", "TEXT NOT NULL DEFAULT ''"),
            ("transactions", "orig_amount", "INTEGER"),
            # A Rezsikövető kezeli ugyanezt (ext_covered); a felhasználó mégis itt számolja (ext_force).
            ("schedules", "ext_covered", "INTEGER NOT NULL DEFAULT 0"),
            ("schedules", "ext_force", "INTEGER NOT NULL DEFAULT 0"),
            ("schedules", "ext_name", "TEXT NOT NULL DEFAULT ''"),
        ):
            have = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
            if column not in have:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
        conn.execute("UPDATE accounts SET currency = ? WHERE currency = ''", (self._currency,))
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        conn.commit()

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    def call(self, method: str, params: dict[str, Any] | None = None) -> Any:
        """Egy API-metódus futtatása tranzakcióban."""
        if method not in API_METHODS:
            raise ValidationError(f"Ismeretlen művelet: {method}")
        with self._lock:
            if self._conn is None:
                raise ValidationError("Az adatbázis nincs megnyitva.")
            try:
                result = getattr(self, f"_{method}")(**(params or {}))
                self._conn.commit()
                return result
            except sqlite3.IntegrityError as err:
                self._conn.rollback()
                if "UNIQUE" in str(err):
                    raise ValidationError("Ilyen néven már létezik tétel.") from err
                raise ValidationError(
                    "A hivatkozott számla, partner, kategória vagy költséghely nem létezik."
                ) from err
            except TypeError as err:
                self._conn.rollback()
                raise ValidationError(f"Hibás paraméterek: {err}") from err
            except Exception:
                self._conn.rollback()
                raise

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
        return {"ok": True, "safety": safety["name"], "health": self._health()}

    def _health(self) -> dict[str, Any]:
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
        )
        for label, sql in checks:
            count = self._one(sql)[0]
            if count:
                problems.append(f"{count} {label}.")
        counts = {
            name: self._one(f"SELECT COUNT(*) FROM {name}")[0]
            for name in ("accounts", "transactions", "lines", "schedules", "budgets")
        }
        return {"ok": not problems, "problems": problems, "counts": counts,
                "schema_version": SCHEMA_VERSION, "checked": self._clock.stamp()}

    def _q(self, sql: str, args: tuple | list = ()) -> list[sqlite3.Row]:
        return self._conn.execute(sql, args).fetchall()

    def _one(self, sql: str, args: tuple | list = ()) -> sqlite3.Row | None:
        return self._conn.execute(sql, args).fetchone()

    def _today(self) -> date:
        return self._clock.today()

    # ---------------------------------------------------------------- számlák

    def _accounts(self) -> list[dict[str, Any]]:
        rows = self._q(
            """
            SELECT a.id, a.name, a.type, a.archived, a.opening_balance, a.currency,
                a.credit_limit, a.info,
                (SELECT MAX(date) FROM transactions
                 WHERE account_id = a.id OR to_account_id = a.id) AS last_date,
                a.opening_balance
                + COALESCE((SELECT SUM(CASE kind WHEN 'income' THEN amount ELSE -amount END)
                            FROM transactions WHERE account_id = a.id), 0)
                + COALESCE((SELECT SUM(COALESCE(to_amount, amount)) FROM transactions
                            WHERE kind = 'transfer' AND to_account_id = a.id), 0) AS balance
            FROM accounts a ORDER BY a.archived, a.name COLLATE NOCASE
            """
        )
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "type": r["type"],
                "currency": r["currency"],
                "archived": bool(r["archived"]),
                "opening_balance": _from_minor(r["opening_balance"]),
                "balance": _from_minor(r["balance"]),
                "credit_limit": _from_minor(r["credit_limit"]),
                "info": r["info"],
                "last_date": r["last_date"],
            }
            for r in sorted(rows, key=lambda r: (r["archived"], _sort_key(r["name"])))
        ]

    def _account_currency(self, account_id: int) -> str:
        row = self._one("SELECT currency FROM accounts WHERE id=?", (account_id,))
        if not row:
            raise ValidationError("A megadott számla nem létezik.")
        return row["currency"]

    def _account_save(
        self,
        name: str,
        id: int | None = None,
        type: str = "bank",
        opening_balance: Any = 0,
        archived: bool = False,
        currency: str | None = None,
        credit_limit: Any = 0,
        info: str | None = None,
    ) -> dict[str, Any]:
        name = (name or "").strip()
        if not name:
            raise ValidationError("A számla neve kötelező.")
        limit = abs(_to_minor(credit_limit or 0))
        info = (info or "").strip()
        if type not in ACCOUNT_TYPES:
            raise ValidationError("Érvénytelen számlatípus.")
        currency = (currency or self._currency).strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValidationError("A pénznem hárombetűs kód legyen (pl. HUF, EUR).")
        args = (name, type, _to_minor(opening_balance), int(bool(archived)), currency, limit, info)
        if id:
            old = self._one("SELECT currency FROM accounts WHERE id=?", (int(id),))
            if old and old["currency"] != currency:
                used = self._one(
                    "SELECT COUNT(*) AS n FROM transactions WHERE account_id=:i OR to_account_id=:i",
                    {"i": int(id)},
                )["n"]
                if used:
                    raise ValidationError(
                        "A pénznem nem módosítható, mert a számlán már van könyvelt tétel."
                    )
            self._conn.execute(
                "UPDATE accounts SET name=?, type=?, opening_balance=?, archived=?, currency=?,"
                " credit_limit=?, info=? WHERE id=?",
                (*args, int(id)),
            )
            return {"id": int(id)}
        cur = self._conn.execute(
            "INSERT INTO accounts (name, type, opening_balance, archived, currency,"
            " credit_limit, info) VALUES (?,?,?,?,?,?,?)",
            args,
        )
        return {"id": cur.lastrowid}

    def _account_delete(self, id: int) -> dict[str, Any]:
        used = self._one(
            """SELECT (SELECT COUNT(*) FROM transactions WHERE account_id=:i OR to_account_id=:i)
                    + (SELECT COUNT(*) FROM schedules WHERE account_id=:i OR to_account_id=:i) AS n""",
            {"i": int(id)},
        )["n"]
        if used:
            self._conn.execute("UPDATE accounts SET archived=1 WHERE id=?", (int(id),))
            return {"archived": True}
        self._conn.execute("DELETE FROM accounts WHERE id=?", (int(id),))
        return {"archived": False}

    # ------------------------------------------------------------ törzsadatok

    def _cat_info(self) -> dict[int, dict[str, Any]]:
        """Kategóriánként a teljes útvonal, a főkategória és a mélység."""
        rows = {r["id"]: r for r in self._q("SELECT id, name, parent_id FROM categories")}
        info: dict[int, dict[str, Any]] = {}
        for cid in rows:
            chain = [cid]
            while (parent := rows[chain[-1]]["parent_id"]) in rows and parent not in chain:
                chain.append(parent)
            chain.reverse()
            info[cid] = {
                "path": PATH_SEP.join(rows[i]["name"] for i in chain),
                "root": chain[0],
                "root_name": rows[chain[0]]["name"],
                "depth": len(chain) - 1,
                "chain": chain,
            }
        return info

    def _master_list(self, table: str) -> list[dict[str, Any]]:
        if table == "categories":
            info = self._cat_info()
            rows = self._q("SELECT id, name, archived, parent_id FROM categories")
            out = [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "label": info[r["id"]]["path"],
                    "parent_id": r["parent_id"],
                    "depth": info[r["id"]]["depth"],
                    "archived": bool(r["archived"]),
                }
                for r in rows
            ]
            out.sort(key=lambda c: _sort_key(c["label"]))
            return out
        rows = self._q(f"SELECT id, name, archived FROM {table}")
        out = [{"id": r["id"], "name": r["name"], "archived": bool(r["archived"])} for r in rows]
        out.sort(key=lambda r: (r["archived"], _sort_key(r["name"])))
        return out

    def _master_save(
        self,
        table: str,
        name: str,
        id: int | None = None,
        archived: bool = False,
        parent_id: Any = None,
    ) -> dict[str, Any]:
        if table not in MASTER_TABLES:
            raise ValidationError("Ismeretlen törzsadat.")
        name = (name or "").strip()
        if not name:
            raise ValidationError("A név kötelező.")
        if PATH_SEP.strip() in name:
            raise ValidationError(f"A névben nem szerepelhet a(z) {PATH_SEP.strip()} jel.")
        cols, vals = ["name", "archived"], [name, int(bool(archived))]
        if table == "categories":
            parent = _opt_int(parent_id)
            if parent and id:
                info = self._cat_info()
                if parent not in info or int(id) in info[parent]["chain"]:
                    raise ValidationError("A kategória nem lehet saját maga alkategóriája.")
            cols.append("parent_id")
            vals.append(parent)
        if id:
            sets = ", ".join(f"{c}=?" for c in cols)
            self._conn.execute(f"UPDATE {table} SET {sets} WHERE id=?", (*vals, int(id)))
            return {"id": int(id)}
        marks = ",".join("?" * len(cols))
        cur = self._conn.execute(
            f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({marks})", vals
        )
        return {"id": cur.lastrowid}

    def _master_used(self, table: str, id: int) -> bool:
        if table in ("partners", "locations"):
            col = "partner_id" if table == "partners" else "location_id"
            n = self._one(f"SELECT COUNT(*) AS n FROM transactions WHERE {col}=?", (id,))["n"]
            if table == "partners":
                n += self._one("SELECT COUNT(*) AS n FROM schedules WHERE partner_id=?", (id,))["n"]
            return bool(n)
        col = "category_id" if table == "categories" else "cost_center_id"
        if self._one(f"SELECT COUNT(*) AS n FROM lines WHERE {col}=?", (id,))["n"]:
            return True
        if table == "cost_centers" and self._one(
            "SELECT COUNT(*) AS n FROM budget_cost_centers WHERE cost_center_id=?", (id,)
        )["n"]:
            return True
        if table == "categories" and self._one(
            "SELECT COUNT(*) AS n FROM budget_categories WHERE category_id=?", (id,)
        )["n"]:
            return True
        if table == "categories" and self._one(
            "SELECT COUNT(*) AS n FROM categories WHERE parent_id=?", (id,)
        )["n"]:
            return True
        for row in self._q("SELECT lines FROM schedules"):
            if any(ln.get(col) == id for ln in json.loads(row["lines"])):
                return True
        return False

    def _master_delete(self, table: str, id: int) -> dict[str, Any]:
        if table not in MASTER_TABLES:
            raise ValidationError("Ismeretlen törzsadat.")
        id = int(id)
        if self._master_used(table, id):
            self._conn.execute(f"UPDATE {table} SET archived=1 WHERE id=?", (id,))
            return {"archived": True}
        self._conn.execute(f"DELETE FROM {table} WHERE id=?", (id,))
        return {"archived": False}

    def _partner_id(self, partner_id: Any, partner_name: Any) -> int | None:
        """Partner feloldása azonosító vagy név alapján; új nevet létrehoz."""
        pid = _opt_int(partner_id)
        if pid:
            return pid
        name = (partner_name or "").strip()
        if not name:
            return None
        row = self._one("SELECT id FROM partners WHERE name = ? COLLATE NOCASE", (name,))
        if row:
            return row["id"]
        return self._conn.execute("INSERT INTO partners (name) VALUES (?)", (name,)).lastrowid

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
                   p.name AS partner_name, lo.name AS location_name
            FROM transactions t
            JOIN accounts a ON a.id = t.account_id
            LEFT JOIN accounts ta ON ta.id = t.to_account_id
            LEFT JOIN partners p ON p.id = t.partner_id
            LEFT JOIN locations lo ON lo.id = t.location_id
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
                "location_name": r["location_name"],
                "amount": _from_minor(r["amount"]),
                "note": r["note"],
                "time": r["time"],
                "status": r["status"],
                "schedule_id": r["schedule_id"],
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
    ) -> list[dict[str, Any]]:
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
        if par := _opt_int(partner_id):
            where.append("t.partner_id = ?")
            args.append(par)
        if loc := _opt_int(location_id):
            where.append("t.location_id = ?")
            args.append(loc)
        if cat := _opt_int(category_id):
            where.append(
                "EXISTS (SELECT 1 FROM lines x WHERE x.transaction_id = t.id AND x.category_id = ?)"
            )
            args.append(cat)
        if cc := _opt_int(cost_center_id):
            where.append(
                "EXISTS (SELECT 1 FROM lines x WHERE x.transaction_id = t.id AND x.cost_center_id = ?)"
            )
            args.append(cc)
        if search and search.strip():
            where.append(
                "(t.note LIKE ? OR p.name LIKE ? OR EXISTS (SELECT 1 FROM lines x"
                " WHERE x.transaction_id = t.id AND x.note LIKE ?))"
            )
            args += [f"%{search.strip()}%"] * 3
        clause = "WHERE " + " AND ".join(where) if where else ""
        return self._tx_rows(clause, args, min(max(int(limit), 1), 10000), max(int(offset), 0))

    def _account_history(self, account_id: Any, date_from: str | None = None) -> dict[str, Any]:
        """Egy számla napi záróegyenlegei a megadott naptól máig (grafikonhoz).

        Az első pont az időszak előtti nap záróegyenlege; utána csak a mozgásos napok szerepelnek.
        """
        acc = _opt_int(account_id)
        row = self._one("SELECT name, currency, opening_balance FROM accounts WHERE id=?", (acc,))
        if not row:
            raise ValidationError("A megadott számla nem létezik.")
        today = self._today()
        moves = """
            SELECT date, CASE kind WHEN 'income' THEN amount ELSE -amount END AS delta
            FROM transactions WHERE account_id = :acc
            UNION ALL
            SELECT date, COALESCE(to_amount, amount) FROM transactions
            WHERE kind = 'transfer' AND to_account_id = :acc
        """
        first = self._one(f"SELECT MIN(date) AS d FROM ({moves})", {"acc": acc})["d"]
        if date_from:
            start = _parse_date(date_from)
        else:
            start = date.fromisoformat(first) if first else today
        start = min(start, today)
        before = self._one(
            f"SELECT COALESCE(SUM(delta), 0) AS v FROM ({moves}) WHERE date < :start",
            {"acc": acc, "start": start.isoformat()},
        )["v"]
        balance = row["opening_balance"] + before
        points = [{"date": (start - timedelta(days=1)).isoformat(), "balance": _from_minor(balance)}]
        for r in self._q(
            f"SELECT date, SUM(delta) AS v FROM ({moves}) WHERE date >= :start GROUP BY date ORDER BY date",
            {"acc": acc, "start": start.isoformat()},
        ):
            balance += r["v"]
            points.append({"date": r["date"], "balance": _from_minor(balance)})
        if points[-1]["date"] < today.isoformat():
            points.append({"date": today.isoformat(), "balance": points[-1]["balance"]})
        return {"account_id": acc, "name": row["name"], "currency": row["currency"],
                "first_date": first, "points": points}

    def _partner_defaults(self, name: str | None = None) -> dict[str, Any]:
        """A partner legutóbbi bizonylatának kategóriája, költséghelye és helye (kitöltési javaslat)."""
        row = self._one(
            """SELECT t.id, t.kind, t.location_id FROM transactions t
               JOIN partners p ON p.id = t.partner_id
               WHERE p.name = ? COLLATE NOCASE AND t.kind != 'transfer'
               ORDER BY t.date DESC, t.time DESC, t.id DESC LIMIT 1""",
            ((name or "").strip(),),
        )
        if not row:
            return {"found": False}
        line = self._one(
            "SELECT category_id, cost_center_id FROM lines WHERE transaction_id = ?"
            " ORDER BY amount DESC, id LIMIT 1",
            (row["id"],),
        )
        return {
            "found": True,
            "kind": row["kind"],
            "location_id": row["location_id"],
            "category_id": line["category_id"] if line else None,
            "cost_center_id": line["cost_center_id"] if line else None,
        }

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
        tx_id = self._tx_write(head, lines, day, _opt_int(tx.get("id")))
        return {"id": tx_id, "rate": self._rate_from_tx(head, day)}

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
        self._conn.execute("DELETE FROM transactions WHERE id=?", (int(id),))
        return {"ok": True}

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

    # ----------------------------------------------------------- kimutatások

    def _resolver(self, group: str):
        """Nyers SQL kulcs → (megjelenített kulcs, név)."""
        if group == "month":
            return lambda k: (k, k)
        if group in ("category", "category_top"):
            info = self._cat_info()
            if group == "category":
                return lambda k: (k, info[k]["path"] if k in info else None)
            return lambda k: (
                (info[k]["root"], info[k]["root_name"]) if k in info else (None, None)
            )
        table = {
            "partner": "partners",
            "cost_center": "cost_centers",
            "location": "locations",
            "account": "accounts",
        }[group]
        names = {r["id"]: r["name"] for r in self._q(f"SELECT id, name FROM {table}")}
        return lambda k: (k, names.get(k))

    def _report_sums(
        self,
        groups: list[str],
        kind: str,
        d_from: date,
        d_to: date,
        account_ids: Any,
        currency: str | None,
    ) -> dict[tuple, int]:
        """Tételsorok összege a megadott csoportosítások szerint.

        A visszaadott szótár kulcsa a csoportonkénti (kulcs, név) párok sora.
        """
        if kind not in ("expense", "income"):
            raise ValidationError("A kimutatás kiadásra vagy bevételre kérhető.")
        cur = (currency or self._currency).upper()
        where = "WHERE t.kind = ? AND t.date >= ? AND t.date <= ?"
        args: list[Any] = [kind, d_from.isoformat(), d_to.isoformat()]
        amount = "l.amount"
        if cur == "ALL":
            # Minden pénznem a fő pénznemre váltva, a tétel napján érvényes
            # (annál nem későbbi) árfolyamon; ha csak későbbi van, a legkorábbin.
            amount = (
                "l.amount * CASE WHEN a.currency = ? THEN 1.0 ELSE COALESCE("
                "(SELECT r.rate FROM rates r WHERE r.currency = a.currency AND r.date <= t.date"
                " ORDER BY r.date DESC LIMIT 1),"
                "(SELECT r.rate FROM rates r WHERE r.currency = a.currency"
                " ORDER BY r.date LIMIT 1)) END"
            )
            args.insert(0, self._currency)
        else:
            where += " AND a.currency = ?"
            args.append(cur)
        ids = [int(i) for i in (account_ids or []) if _opt_int(i)]
        if ids:
            where += f" AND t.account_id IN ({','.join('?' * len(ids))})"
            args += ids
        cols = ", ".join(f"{_GROUPS[g]} AS k{i}" for i, g in enumerate(groups))
        keys = ", ".join(f"k{i}" for i in range(len(groups)))
        resolvers = [self._resolver(g) for g in groups]
        out: dict[tuple, int] = {}
        for r in self._q(
            f"SELECT {cols}, SUM({amount}) AS total {_REPORT_FROM} {where} GROUP BY {keys}", args
        ):
            if r["total"] is None:  # nincs árfolyam ehhez a pénznemhez
                continue
            key = tuple(res(r[f"k{i}"]) for i, res in enumerate(resolvers))
            out[key] = out.get(key, 0) + round(r["total"])
        return out

    def _report_currency(self, currency: str | None) -> dict[str, Any]:
        cur = (currency or self._currency).upper()
        if cur == "ALL":
            return {"currency": self._currency, "converted": True,
                    "missing_rates": self._missing_rates()}
        return {"currency": cur, "converted": False, "missing_rates": []}

    @staticmethod
    def _check_range(date_from: str, date_to: str) -> tuple[date, date]:
        d_from, d_to = _parse_date(date_from), _parse_date(date_to)
        if d_to < d_from:
            raise ValidationError("A záró dátum nem lehet korábbi a kezdő dátumnál.")
        return d_from, d_to

    def _report(
        self,
        group_by: str,
        date_from: str,
        date_to: str,
        kind: str = "expense",
        then_by: str | None = None,
        account_ids: list[int] | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        if group_by not in _GROUPS or (then_by and then_by not in _GROUPS):
            raise ValidationError("Ismeretlen csoportosítás.")
        if then_by == group_by:
            then_by = None
        d_from, d_to = self._check_range(date_from, date_to)
        p_from, p_to = _prev_range(d_from, d_to)
        current = self._report_sums([group_by], kind, d_from, d_to, account_ids, currency)
        previous = self._report_sums([group_by], kind, p_from, p_to, account_ids, currency)

        children: dict[Any, list[dict[str, Any]]] = {}
        if then_by:
            detail = self._report_sums([group_by, then_by], kind, d_from, d_to, account_ids, currency)
            for (first, second), total in detail.items():
                children.setdefault(first, []).append(
                    {"id": second[0], "name": second[1], "total": _from_minor(total)}
                )
            for items in children.values():
                items.sort(key=lambda c: -c["total"])

        rows = [
            {
                "id": key[0],
                "name": key[1],
                "total": _from_minor(total),
                "prev": _from_minor(previous.get((key,), 0)),
                "children": children.get(key, []),
            }
            for (key,), total in current.items()
        ]
        if group_by == "month":
            rows.sort(key=lambda r: r["id"])
        else:
            rows.sort(key=lambda r: -r["total"])
        return {
            "date_from": d_from.isoformat(),
            "date_to": d_to.isoformat(),
            "prev_from": p_from.isoformat(),
            "prev_to": p_to.isoformat(),
            **self._report_currency(currency),
            "rows": rows,
            "total": _from_minor(sum(current.values())),
            "prev_total": _from_minor(sum(previous.values())),
        }

    def _report_monthly(
        self,
        group_by: str,
        date_from: str,
        date_to: str,
        kind: str = "expense",
        account_ids: list[int] | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        if group_by not in _GROUPS or group_by == "month":
            raise ValidationError("Ismeretlen csoportosítás.")
        d_from, d_to = self._check_range(date_from, date_to)
        months: list[str] = []
        cur = date(d_from.year, d_from.month, 1)
        while cur <= d_to and len(months) < 120:
            months.append(cur.strftime("%Y-%m"))
            cur = _add_months(cur, 1, 1)
        index = {m: i for i, m in enumerate(months)}
        groups: dict[Any, dict[str, Any]] = {}
        sums = self._report_sums([group_by, "month"], kind, d_from, d_to, account_ids, currency)
        for (key, month), total in sums.items():
            grp = groups.setdefault(
                key, {"id": key[0], "name": key[1], "values": [0.0] * len(months)}
            )
            if month[0] in index:
                grp["values"][index[month[0]]] = _from_minor(total)
        rows = list(groups.values())
        for row in rows:
            row["total"] = round(sum(row["values"]), 2)
        rows.sort(key=lambda r: -r["total"])
        return {
            "months": months,
            **self._report_currency(currency),
            "rows": rows,
            "totals": [round(sum(r["values"][i] for r in rows), 2) for i in range(len(months))],
        }

    # ------------------------------------------------ jelentés és lefúrás

    def _amount_sql(self, currency: str | None) -> tuple[str, list[Any], str, list[Any]]:
        """(összeg-kifejezés, elé kerülő paraméterek, WHERE-kiegészítés, paraméterei)."""
        cur = (currency or self._currency).upper()
        if cur == "ALL":
            return _CONVERT, [self._currency], "", []
        return "l.amount", [], " AND a.currency = ?", [cur]

    @staticmethod
    def _account_filter(account_ids: Any) -> tuple[str, list[int]]:
        ids = [int(i) for i in (account_ids or []) if _opt_int(i)]
        if not ids:
            return "", []
        return f" AND t.account_id IN ({','.join('?' * len(ids))})", ids

    def _cat_descendants(self, ids: list[int]) -> list[int]:
        """A megadott kategóriák és minden alkategóriájuk."""
        wanted = set(ids)
        return [cid for cid, item in self._cat_info().items() if wanted & set(item["chain"])]

    def _statement(
        self,
        date_from: str,
        date_to: str,
        account_ids: list[int] | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        """Bevételek és kiadások egy nézetben, kategóriafával és cash flow adatokkal."""
        d_from, d_to = self._check_range(date_from, date_to)
        p_from, p_to = _prev_range(d_from, d_to)
        amount, pre, cur_where, cur_args = self._amount_sql(currency)
        acc_where, acc_args = self._account_filter(account_ids)
        where = (
            "WHERE t.kind IN ('expense', 'income') AND t.date >= ? AND t.date <= ?"
            f"{cur_where}{acc_where}"
        )

        def load(start: date, end: date) -> tuple[dict[str, dict[Any, int]], dict[str, int]]:
            args = [*pre, start.isoformat(), end.isoformat(), *cur_args, *acc_args]
            sums: dict[str, dict[Any, int]] = {"expense": {}, "income": {}}
            for r in self._q(
                f"SELECT t.kind AS kind, l.category_id AS cat, SUM({amount}) AS total"
                f" {_REPORT_FROM} {where} GROUP BY t.kind, l.category_id",
                args,
            ):
                if r["total"] is not None:
                    sums[r["kind"]][r["cat"]] = round(r["total"])
            counts = {"expense": 0, "income": 0}
            for r in self._q(
                f"SELECT t.kind AS kind, COUNT(DISTINCT t.id) AS n {_REPORT_FROM} {where}"
                " GROUP BY t.kind",
                args[len(pre):],
            ):
                counts[r["kind"]] = r["n"]
            return sums, counts

        current, counts = load(d_from, d_to)
        previous, _ = load(p_from, p_to)

        rows = {r["id"]: r for r in self._q("SELECT id, name, parent_id FROM categories")}
        kids: dict[Any, list[int]] = {}
        for cid, row in rows.items():
            parent = row["parent_id"] if row["parent_id"] in rows else None
            kids.setdefault(parent, []).append(cid)

        def tree(cur: dict[Any, int], prev: dict[Any, int]) -> list[dict[str, Any]]:
            def node(cid: int) -> dict[str, Any] | None:
                children = [n for n in (node(k) for k in kids.get(cid, [])) if n]
                own, own_prev = cur.get(cid, 0), prev.get(cid, 0)
                total = own + sum(c["total"] for c in children)
                total_prev = own_prev + sum(c["prev"] for c in children)
                if not children and not own and not own_prev:
                    return None
                if children and (own or own_prev):
                    # A közvetlenül a szülőre könyvelt összeg külön sorban.
                    children.append(
                        {"id": cid, "name": rows[cid]["name"], "total": own, "prev": own_prev,
                         "own": True, "children": []}
                    )
                children.sort(key=lambda c: -abs(c["total"]))
                return {"id": cid, "name": rows[cid]["name"], "total": total, "prev": total_prev,
                        "own": not children, "children": children}

            out = [n for n in (node(k) for k in kids.get(None, [])) if n]
            if cur.get(None) or prev.get(None):
                out.append({"id": None, "name": None, "total": cur.get(None, 0),
                            "prev": prev.get(None, 0), "own": True, "children": []})
            out.sort(key=lambda c: -abs(c["total"]))
            return out

        def to_float(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
            return [
                {**n, "total": _from_minor(n["total"]), "prev": _from_minor(n["prev"]),
                 "children": to_float(n["children"])}
                for n in nodes
            ]

        def side(kind: str) -> dict[str, Any]:
            return {
                "total": _from_minor(sum(current[kind].values())),
                "prev": _from_minor(sum(previous[kind].values())),
                "count": counts[kind],
                "tree": to_float(tree(current[kind], previous[kind])),
            }

        income, expense = side("income"), side("expense")
        today = self._today()
        last = min(d_to, today) if d_from <= today else d_to
        return {
            "date_from": d_from.isoformat(),
            "date_to": d_to.isoformat(),
            "prev_from": p_from.isoformat(),
            "prev_to": p_to.isoformat(),
            **self._report_currency(currency),
            "days": max((last - d_from).days + 1, 1),
            "income": income,
            "expense": expense,
            "net": round(income["total"] - expense["total"], 2),
            "prev_net": round(income["prev"] - expense["prev"], 2),
        }

    def _entries(
        self,
        date_from: str,
        date_to: str,
        kind: str = "expense",
        filters: list[dict[str, Any]] | None = None,
        account_ids: list[int] | None = None,
        currency: str | None = None,
        limit: int = 300,
    ) -> dict[str, Any]:
        """Egy kimutatás-sor mögötti tételsorok (lefúrás)."""
        if kind not in ("expense", "income"):
            raise ValidationError("A lefúrás kiadásra vagy bevételre kérhető.")
        d_from, d_to = self._check_range(date_from, date_to)
        where = "WHERE t.kind = ? AND t.date >= ? AND t.date <= ?"
        args: list[Any] = [kind, d_from.isoformat(), d_to.isoformat()]
        cur = (currency or self._currency).upper()
        if cur != "ALL":
            where += " AND a.currency = ?"
            args.append(cur)
        acc_where, acc_args = self._account_filter(account_ids)
        where += acc_where
        args += acc_args
        for flt in filters or []:
            group, key = flt.get("group"), flt.get("key")
            if group in ("category_tree", "category_top"):
                if key is None:
                    where += " AND l.category_id IS NULL"
                else:
                    ids = self._cat_descendants([int(key)]) or [-1]
                    where += f" AND l.category_id IN ({','.join('?' * len(ids))})"
                    args += ids
            elif group in _GROUPS:
                if key is None:
                    where += f" AND {_GROUPS[group]} IS NULL"
                else:
                    where += f" AND {_GROUPS[group]} = ?"
                    args.append(key)
            else:
                raise ValidationError("Ismeretlen szűrő.")
        limit = min(max(int(limit), 1), 1000)
        rows = self._q(
            f"""
            SELECT t.id AS tx_id, t.date, t.time, t.note AS tx_note, l.note, l.amount,
                   l.category_id, a.name AS account_name, a.currency, p.name AS partner_name,
                   cc.name AS cost_center_name, lo.name AS location_name
            {_REPORT_FROM}
            LEFT JOIN partners p ON p.id = t.partner_id
            LEFT JOIN cost_centers cc ON cc.id = l.cost_center_id
            LEFT JOIN locations lo ON lo.id = t.location_id
            {where}
            ORDER BY t.date DESC, t.time DESC, t.id DESC, l.id LIMIT ?
            """,
            [*args, limit + 1],
        )
        cats = self._cat_info()
        return {
            "kind": kind,
            "truncated": len(rows) > limit,
            "items": [
                {
                    "tx_id": r["tx_id"],
                    "date": r["date"],
                    "time": r["time"],
                    "location_name": r["location_name"],
                    "partner_name": r["partner_name"],
                    "account_name": r["account_name"],
                    "currency": r["currency"],
                    "amount": _from_minor(r["amount"]),
                    "note": r["note"] or r["tx_note"],
                    "category_name": cats[r["category_id"]]["path"] if r["category_id"] in cats else None,
                    "cost_center_name": r["cost_center_name"],
                }
                for r in rows[:limit]
            ],
        }

    # ---------------------------------------------------------- költségvetés

    def _budget_list(self, month: str | None = None) -> list[dict[str, Any]]:
        """Havi keretek az adott hónap költésével és a várható hó végi összeggel.

        A várható összeg: az eddigi költés + a hónapban még esedékes ütemezett
        tételek + az eseti (nem ütemezésből származó) költés napi üteme a hátralévő
        napokra. Így a havonta egyszer fizetett rezsi nem torzítja az előrejelzést.
        """
        today = self._today()
        first = _parse_date(f"{month}-01", "hónap") if month else today.replace(day=1)
        days = calendar.monthrange(first.year, first.month)[1]
        last = first.replace(day=days)
        is_current = first <= today <= last
        elapsed = today.day if is_current else days
        info = self._cat_info()
        latest = self._latest_rates()

        cc_names = {r["id"]: r["name"] for r in self._q("SELECT id, name FROM cost_centers")}
        planned_lines: list[tuple[int | None, int | None, float]] = []
        if is_current:
            for sch in self._q(
                "SELECT s.*, a.currency AS currency FROM schedules s"
                " JOIN accounts a ON a.id = s.account_id WHERE s.active = 1 AND s.kind = 'expense'"
                " AND NOT (s.ext_covered = 1 AND s.ext_force = 0)"
            ):
                rate = 1.0 if sch["currency"] == self._currency else latest.get(sch["currency"])
                if rate is None:
                    continue
                for _occ in self._pending(sch, last):
                    for ln in json.loads(sch["lines"]):
                        planned_lines.append(
                            (ln.get("category_id"), ln.get("cost_center_id"), ln["amount"] * rate)
                        )

        out = []
        for bud in self._q("SELECT * FROM budgets ORDER BY archived, name COLLATE NOCASE"):
            cat_ids = [
                r["category_id"]
                for r in self._q(
                    "SELECT category_id FROM budget_categories WHERE budget_id = ?", (bud["id"],)
                )
            ]
            covered = set(self._cat_descendants(cat_ids))
            # Költséghely-szűrő: üres lista = minden költséghely (a megadatlan is).
            cc_ids = [
                r["cost_center_id"]
                for r in self._q(
                    "SELECT cost_center_id FROM budget_cost_centers WHERE budget_id = ?",
                    (bud["id"],),
                )
            ]
            cc_where = f" AND l.cost_center_id IN ({','.join('?' * len(cc_ids))})" if cc_ids else ""
            spent = adhoc = 0
            if covered:
                marks = ",".join("?" * len(covered))
                for r in self._q(
                    f"SELECT t.schedule_id IS NOT NULL AS scheduled, SUM({_CONVERT}) AS total"
                    f" {_REPORT_FROM} WHERE t.kind = 'expense' AND t.date >= ? AND t.date <= ?"
                    f" AND l.category_id IN ({marks}){cc_where} GROUP BY scheduled",
                    [self._currency, first.isoformat(), last.isoformat(), *covered, *cc_ids],
                ):
                    total = round(r["total"] or 0)
                    spent += total
                    if not r["scheduled"]:
                        adhoc += total
            planned = round(
                sum(
                    amt
                    for cat, cc, amt in planned_lines
                    if cat in covered and (not cc_ids or cc in cc_ids)
                )
            )
            pace = round(adhoc / elapsed * (days - elapsed)) if is_current and elapsed else 0
            projected = spent + planned + max(pace, 0)
            limit = bud["amount"]
            status = "over" if spent > limit else "warn" if projected > limit else "ok"
            out.append(
                {
                    "id": bud["id"],
                    "name": bud["name"],
                    "amount": _from_minor(limit),
                    "archived": bool(bud["archived"]),
                    "category_ids": cat_ids,
                    "categories": [info[c]["path"] for c in cat_ids if c in info],
                    "cost_center_ids": cc_ids,
                    "cost_centers": [cc_names[c] for c in cc_ids if c in cc_names],
                    "month": first.strftime("%Y-%m"),
                    "spent": _from_minor(spent),
                    "planned": _from_minor(planned),
                    "projected": _from_minor(projected),
                    "remaining": _from_minor(limit - spent),
                    "status": status,
                }
            )
        out.sort(key=lambda b: (b["archived"], _sort_key(b["name"])))
        return out

    def _budget_save(self, budget: dict[str, Any]) -> dict[str, Any]:
        name = (budget.get("name") or "").strip()
        if not name:
            raise ValidationError("A keret neve kötelező.")
        amount = _to_minor(budget.get("amount"))
        if amount <= 0:
            raise ValidationError("A keret összegének nullánál nagyobbnak kell lennie.")
        cat_ids = sorted({int(c) for c in (budget.get("category_ids") or []) if _opt_int(c)})
        if not cat_ids:
            raise ValidationError("Legalább egy kategóriát válassz a kerethez.")
        cc_ids = sorted({int(c) for c in (budget.get("cost_center_ids") or []) if _opt_int(c)})
        archived = int(bool(budget.get("archived")))
        bid = _opt_int(budget.get("id"))
        if bid:
            self._conn.execute(
                "UPDATE budgets SET name=?, amount=?, archived=? WHERE id=?",
                (name, amount, archived, bid),
            )
            self._conn.execute("DELETE FROM budget_categories WHERE budget_id=?", (bid,))
            self._conn.execute("DELETE FROM budget_cost_centers WHERE budget_id=?", (bid,))
        else:
            bid = self._conn.execute(
                "INSERT INTO budgets (name, amount, archived) VALUES (?,?,?)",
                (name, amount, archived),
            ).lastrowid
        self._conn.executemany(
            "INSERT INTO budget_categories (budget_id, category_id) VALUES (?,?)",
            [(bid, c) for c in cat_ids],
        )
        self._conn.executemany(
            "INSERT INTO budget_cost_centers (budget_id, cost_center_id) VALUES (?,?)",
            [(bid, c) for c in cc_ids],
        )
        return {"id": bid}

    def _budget_delete(self, id: int) -> dict[str, Any]:
        self._conn.execute("DELETE FROM budget_categories WHERE budget_id=?", (int(id),))
        self._conn.execute("DELETE FROM budget_cost_centers WHERE budget_id=?", (int(id),))
        self._conn.execute("DELETE FROM budgets WHERE id=?", (int(id),))
        return {"ok": True}

    # ------------------------------------------------------------ összesítés

    def _summary(self) -> dict[str, Any]:
        today = self._today()
        month_from = today.replace(day=1).isoformat()
        month_to = today.replace(day=calendar.monthrange(today.year, today.month)[1]).isoformat()
        sums = {
            r["kind"]: r["total"]
            for r in self._q(
                "SELECT t.kind, SUM(t.amount) AS total FROM transactions t"
                " JOIN accounts a ON a.id = t.account_id"
                " WHERE t.date >= ? AND t.date <= ? AND a.currency = ? GROUP BY t.kind",
                (month_from, month_to, self._currency),
            )
        }
        accounts = [a for a in self._accounts() if not a["archived"]]
        totals: dict[str, float] = {}
        for acc in accounts:
            totals[acc["currency"]] = round(totals.get(acc["currency"], 0) + acc["balance"], 2)
        due = [
            {
                "id": s["id"],
                "name": s["name"],
                "kind": s["kind"],
                "amount": s["amount"],
                "currency": s["currency"],
                "next_due": occ["due"],
                "occurrence": occ["date"],
                "moved": occ["moved"],
                "account_id": s["account_id"],
                "account_name": s["account_name"],
                "partner_name": s["partner_name"],
            }
            for s in self._schedule_list(active_only=True, counted_only=True)
            for occ in s["pending"]
            if occ["due"] <= today.isoformat()
        ]
        due.sort(key=lambda item: item["next_due"])
        latest = self._latest_rates()
        missing = self._missing_rates()
        total_all = None
        if not any(cur != self._currency and cur not in latest for cur in totals):
            total_all = round(
                sum(v * (1 if cur == self._currency else latest[cur]) for cur, v in totals.items()), 2
            )
        return {
            "today": today.isoformat(),
            "currency": self._currency,
            "accounts": accounts,
            "total": totals.get(self._currency, 0),
            "totals": totals,
            "total_all": total_all,
            "missing_rates": missing,
            "budgets": [b for b in self._budget_list() if not b["archived"]],
            "month_expense": _from_minor(sums.get("expense")),
            "month_income": _from_minor(sums.get("income")),
            "due": due,
            "due_count": len(due),
        }

    def _bootstrap(self) -> dict[str, Any]:
        return {
            "currency": self._currency,
            "accounts": self._accounts(),
            "partners": self._master_list("partners"),
            "cost_centers": self._master_list("cost_centers"),
            "categories": self._master_list("categories"),
            "locations": self._master_list("locations"),
            "rates": self._rate_list(),
            "settings": {r["key"]: r["value"] for r in self._q("SELECT key, value FROM settings")},
            # Az utoljára rögzített bizonylat számlája: új bizonylatnál ez az alapérték.
            "last_account_id": (
                self._one(
                    "SELECT t.account_id AS id FROM transactions t JOIN accounts a ON a.id = t.account_id"
                    " WHERE a.archived = 0 ORDER BY t.id DESC LIMIT 1"
                )
                or {"id": None}
            )["id"],
            "summary": self._summary(),
        }

    # ------------------------------------------------------------ beállítások

    def _setting_save(self, key: str, value: Any = "") -> dict[str, Any]:
        """Panelbeállítás mentése (pl. melyik Rezsikövető-háztartás számít; üres érték: mind)."""
        if key not in SETTING_KEYS:
            raise ValidationError("Ismeretlen beállítás.")
        value = str(value or "").strip()
        if value:
            self._conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, value)
            )
        else:
            self._conn.execute("DELETE FROM settings WHERE key=?", (key,))
        return {"ok": True}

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
        for table in ("ext_booked", "ext_links", "schedule_occ", "budget_cost_centers", "budget_categories", "budgets", "lines", "transactions", "schedules",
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
                "INSERT INTO accounts (name, type, opening_balance, archived, currency,"
                " credit_limit, info) VALUES (?,?,0,?,?,?,?)",
                (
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
