"""Az adatbázis mentése és visszaállítása.

A mentések a fő adatbázis mellett, a `hu_penzugyek_backups` mappában vannak, egy-egy önálló
SQLite-fájlként. A másolás az SQLite saját mentő eljárásával történik, ezért működő adatbázisról
is következetes pillanatkép készül.
"""

from __future__ import annotations

import os
import re
import sqlite3
from datetime import datetime
from typing import Any

from .core.exceptions import ValidationError

BACKUP_DIR = "hu_penzugyek_backups"
# Miért készült a mentés, és hányat őrzünk meg belőle (a kézi mentésből a legtöbbet).
REASONS = {
    "kezi": ("kézi mentés", 30),
    "napi": ("napi automatikus mentés", 14),
    "frissites": ("verziófrissítés előtt", 10),
    "import": ("Financisto-importálás előtt", 10),
    "visszaallitas": ("visszaállítás előtt", 10),
}
_NAME = re.compile(r"^hu_penzugyek_(\d{8}_\d{6})_([a-z]+)(?:_\d+)?\.db$")


def backup_dir(db_path: str) -> str:
    return os.path.join(os.path.dirname(os.path.abspath(db_path)), BACKUP_DIR)


def _full(db_path: str, name: str) -> str:
    """A mentés teljes útja – csak a mentésmappában lévő, szabályos nevű fájl fogadható el."""
    if not isinstance(name, str) or not _NAME.match(name):
        raise ValidationError("Érvénytelen mentésnév.")
    path = os.path.join(backup_dir(db_path), name)
    if not os.path.isfile(path):
        raise ValidationError("A mentés nem található.")
    return path


def list_backups(db_path: str) -> list[dict[str, Any]]:
    folder = backup_dir(db_path)
    out = []
    if os.path.isdir(folder):
        for name in os.listdir(folder):
            match = _NAME.match(name)
            if not match:
                continue
            stamp = datetime.strptime(match.group(1), "%Y%m%d_%H%M%S")
            reason = match.group(2)
            out.append(
                {
                    "name": name,
                    "created": stamp.isoformat(timespec="seconds"),
                    "reason": reason,
                    "reason_label": REASONS.get(reason, (reason, 0))[0],
                    "size": os.path.getsize(os.path.join(folder, name)),
                }
            )
    out.sort(key=lambda b: b["name"], reverse=True)
    return out


def create_backup(conn: sqlite3.Connection, db_path: str, reason: str, now: datetime) -> dict[str, Any]:
    """Pillanatkép a megnyitott adatbázisról; a régi, azonos okú mentésekből csak a legújabbak maradnak."""
    if reason not in REASONS:
        raise ValidationError("Ismeretlen mentési ok.")
    folder = backup_dir(db_path)
    os.makedirs(folder, exist_ok=True)
    base = f"hu_penzugyek_{now.strftime('%Y%m%d_%H%M%S')}_{reason}"
    name = f"{base}.db"
    counter = 1
    while os.path.exists(os.path.join(folder, name)):
        counter += 1
        name = f"{base}_{counter}.db"
    target = os.path.join(folder, name)
    dest = sqlite3.connect(target)
    try:
        conn.backup(dest)
    finally:
        dest.close()
    problem = check_file(target)
    if problem:
        os.remove(target)
        raise ValidationError(f"A mentés nem sikerült: {problem}")
    keep = REASONS[reason][1]
    same = [b for b in list_backups(db_path) if b["reason"] == reason]
    for old in same[keep:]:
        os.remove(os.path.join(folder, old["name"]))
    return next(b for b in list_backups(db_path) if b["name"] == name)


def check_file(path: str) -> str | None:
    """Ép SQLite-adatbázis-e a fájl, és a Pénzügyeké-e. Hiba esetén a hiba szövege."""
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except sqlite3.Error as err:
        return str(err)
    try:
        result = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            return f"sérült adatbázis ({result})"
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"accounts", "transactions", "lines"} <= tables:
            return "nem a Pénzügyek adatbázisa"
        return None
    except sqlite3.Error as err:
        return str(err)
    finally:
        conn.close()


def restore_into(conn: sqlite3.Connection, db_path: str, name: str) -> None:
    """A mentés tartalmának visszatöltése a megnyitott adatbázisba (a kapcsolat nyitva marad)."""
    path = _full(db_path, name)
    problem = check_file(path)
    if problem:
        raise ValidationError(f"A mentés nem állítható vissza: {problem}")
    source = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        source.backup(conn)
    finally:
        source.close()


def delete_backup(db_path: str, name: str) -> None:
    os.remove(_full(db_path, name))


def read_backup(db_path: str, name: str) -> bytes:
    with open(_full(db_path, name), "rb") as handle:
        return handle.read()
