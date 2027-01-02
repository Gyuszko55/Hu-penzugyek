"""Kapcsolat, sémafrissítés és a műveletek tranzakciós futtatása."""

from __future__ import annotations

import logging
import sqlite3
import threading
from datetime import date
from typing import Any

from .. import backup as _backup
from ..core.dates import Clock
from ..core.exceptions import ValidationError
from .api import API_METHODS, WRITE_METHODS
from .audit import SPENDING
from .schema import SCHEMA_VERSION, _MIGRATE_V1, _SCHEMA

_LOGGER = logging.getLogger(__name__)


class Core:
    """Kapcsolat, sémafrissítés és a műveletek tranzakciós futtatása."""

    def __init__(self, path: str, currency: str = "HUF", now: Any = None) -> None:
        self._path = path
        self._currency = (currency or "HUF").upper()
        # Az idő forrása: az integráció a Home Assistant időzónás óráját adja át.
        self._clock = Clock(now)
        self.startup_backup: dict[str, Any] | None = None
        self._events: list[tuple[str, dict[str, Any]]] = []
        self._ext_events: list[tuple[str, dict[str, Any]]] = []  # a Rezsikövető miatt készült vagy módosult bizonylatoké
        # Fájlműveletek, amelyeknek az adatbázis-tranzakció sorsát kell követniük (lásd a dokumentumoknál).
        self._on_commit: list[Any] = []
        self._on_rollback: list[Any] = []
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
            # A számlák saját sorrendje (0 = nincs beállítva, névsor szerint).
            ("accounts", "position", "INTEGER NOT NULL DEFAULT 0"),
            ("transactions", "time", "TEXT NOT NULL DEFAULT ''"),
            ("transactions", "status", "TEXT NOT NULL DEFAULT 'UR'"),
            ("transactions", "orig_currency", "TEXT NOT NULL DEFAULT ''"),
            ("transactions", "orig_amount", "INTEGER"),
            # Az utalványos átvezetés ahhoz a kiadáshoz tartozik, amelyet részben fedez; vele együtt törlődik.
            ("transactions", "voucher_for", "INTEGER REFERENCES transactions(id) ON DELETE CASCADE"),
            # A Rezsikövető kezeli ugyanezt (ext_covered); a felhasználó mégis itt számolja (ext_force).
            ("schedules", "ext_covered", "INTEGER NOT NULL DEFAULT 0"),
            ("schedules", "ext_force", "INTEGER NOT NULL DEFAULT 0"),
            ("schedules", "ext_name", "TEXT NOT NULL DEFAULT ''"),
            # Költségkeret: a fel nem használt (vagy túlköltött) rész átvitele a következő hónapra.
            ("budgets", "rollover", "INTEGER NOT NULL DEFAULT 0"),
            ("budgets", "rollover_from", "TEXT NOT NULL DEFAULT ''"),
        ):
            have = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
            if column not in have:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_tx_voucher ON transactions(voucher_for) WHERE voucher_for IS NOT NULL")
        conn.execute("UPDATE accounts SET currency = ? WHERE currency = ''", (self._currency,))
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        conn.commit()

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    def call(self, method: str, params: dict[str, Any] | None = None, source: str = "") -> Any:
        """Egy API-metódus futtatása tranzakcióban; a módosítások a változásnaplóba is bekerülnek."""
        if method not in API_METHODS:
            raise ValidationError(f"Ismeretlen művelet: {method}")
        params = params or {}
        with self._lock:
            if self._conn is None:
                raise ValidationError("Az adatbázis nincs megnyitva.")
            self._on_commit, self._on_rollback, self._ext_events = [], [], []
            try:
                writing = method in WRITE_METHODS
                before = self._audit_before(method, params) if writing else None
                budgets = self._budget_states() if method in SPENDING else None
                result = getattr(self, f"_{method}")(**params)
                events = self._ext_events
                if writing:
                    # A naplóbejegyzés a művelet része: ha nem írható meg, a művelet sem történik meg.
                    events = events + self._audit_after(method, params, result, before, source)
                    if budgets is not None:
                        try:
                            events += self._budget_events(budgets)
                        except Exception:  # noqa: BLE001 – a keretfigyelmeztetés csak értesítés, nem adat
                            _LOGGER.exception("A keretfigyelmeztetés számítása nem sikerült (%s)", method)
                self._conn.commit()
                self._run_hooks(self._on_commit)
                self._events.extend(events)
                return result
            except sqlite3.IntegrityError as err:
                self._undo()
                if "UNIQUE" in str(err):
                    raise ValidationError("Ilyen néven már létezik tétel.") from err
                raise ValidationError(
                    "A hivatkozott számla, partner, kategória vagy költséghely nem létezik."
                ) from err
            except TypeError as err:
                self._undo()
                raise ValidationError(f"Hibás paraméterek: {err}") from err
            except Exception:
                self._undo()
                raise

    def _undo(self) -> None:
        self._conn.rollback()
        self._run_hooks(self._on_rollback)

    def _run_hooks(self, hooks: list[Any]) -> None:
        for hook in hooks:
            try:
                hook()
            except OSError:
                _LOGGER.exception("Egy fájlművelet nem sikerült; az épségellenőrzés jelezni fogja")
        self._on_commit, self._on_rollback = [], []

    def pop_events(self) -> list[tuple[str, dict[str, Any]]]:
        """A legutóbbi módosítások eseményei (a Home Assistant felé kibocsátáshoz); kiolvasáskor ürül."""
        with self._lock:
            events, self._events = self._events, []
        return events

    def _q(self, sql: str, args: tuple | list = ()) -> list[sqlite3.Row]:
        return self._conn.execute(sql, args).fetchall()

    def _one(self, sql: str, args: tuple | list = ()) -> sqlite3.Row | None:
        return self._conn.execute(sql, args).fetchone()

    def _today(self) -> date:
        return self._clock.today()
