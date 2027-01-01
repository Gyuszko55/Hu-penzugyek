"""Az adatbázis mentése és visszaállítása.

A mentések a fő adatbázis mellett, a `hu_penzugyek_backups` mappában vannak, egy-egy önálló
SQLite-fájlként. A másolás az SQLite saját mentő eljárásával történik, ezért működő adatbázisról
is következetes pillanatkép készül.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import sqlite3
from datetime import datetime
from typing import Any

from .core.exceptions import ValidationError

_LOGGER = logging.getLogger(__name__)
BACKUP_DIR = "hu_penzugyek_backups"
# A csatolt dokumentumok mappája, és a másolatuk a mentésmappán belül (a fájlok tartalma sosem változik).
DOCS_DIR = "hu_penzugyek_docs"
DOCS_COPY = "dokumentumok"
# Miért készült a mentés, és hányat őrzünk meg belőle (a kézi mentésből a legtöbbet).
REASONS = {
    "kezi": ("kézi mentés", 30),
    "napi": ("napi automatikus mentés", 14),
    "frissites": ("verziófrissítés előtt", 10),
    "import": ("importálás előtt", 10),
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
    try:
        copy_documents(conn, db_path)
        if reason == "napi":
            prune_documents(conn, db_path)
    except OSError:
        # Az adatbázis mentése ettől még érvényes.
        _LOGGER.exception("A csatolt dokumentumok mentése nem sikerült")
    return next(b for b in list_backups(db_path) if b["name"] == name)


def _documents(conn: sqlite3.Connection) -> dict[str, int]:
    """A nyilvántartott dokumentumfájlok neve és mérete (régi adatbázisban még nincs ilyen tábla)."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='documents'").fetchone():
        return {}
    return {r[0]: r[1] for r in conn.execute("SELECT stored, size FROM documents") if r[0]}


def _copy_missing(names: dict[str, int], source: str, target: str) -> int:
    """A hiányzó fájlok átmásolása; a sérült (eltérő méretű) forrás kimarad, a meglévő másolat érintetlen."""
    copied = 0
    for name, size in names.items():
        src, dst = os.path.join(source, name), os.path.join(target, name)
        if os.path.exists(dst) or not os.path.isfile(src) or os.path.getsize(src) != size:
            continue
        os.makedirs(target, exist_ok=True)
        shutil.copyfile(src, f"{dst}.tmp")
        os.replace(f"{dst}.tmp", dst)
        copied += 1
    return copied


def _doc_folders(db_path: str) -> tuple[str, str]:
    return os.path.join(os.path.dirname(os.path.abspath(db_path)), DOCS_DIR), os.path.join(backup_dir(db_path), DOCS_COPY)


def copy_documents(conn: sqlite3.Connection, db_path: str) -> int:
    """Az új dokumentumok másolása a mentésmappába."""
    docs, copies = _doc_folders(db_path)
    return _copy_missing(_documents(conn), docs, copies)


def restore_documents(conn: sqlite3.Connection, db_path: str) -> int:
    """A visszaállított adatbázis hiányzó dokumentumfájljainak pótlása a másolatból."""
    docs, copies = _doc_folders(db_path)
    return _copy_missing(_documents(conn), copies, docs)


def prune_documents(conn: sqlite3.Connection, db_path: str) -> int:
    """Azok a másolatok törölhetők, amelyekre sem az élő adatbázis, sem egyetlen megőrzött mentés nem hivatkozik."""
    copies = _doc_folders(db_path)[1]
    if not os.path.isdir(copies):
        return 0
    needed = set(_documents(conn))
    for item in list_backups(db_path):
        try:
            saved = sqlite3.connect(f"file:{os.path.join(backup_dir(db_path), item['name'])}?mode=ro", uri=True)
            try:
                needed |= set(_documents(saved))
            finally:
                saved.close()
        except sqlite3.Error:
            return 0  # olvashatatlan mentésnél inkább semmit nem törlünk
    extra = [n for n in os.listdir(copies) if n not in needed]
    for name in extra:
        os.remove(os.path.join(copies, name))
    return len(extra)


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
