"""Sémafrissítés: előtte mentés készül, utána az adatok változatlanok; újabb adatbázist nem nyitunk meg."""

import os
import shutil
import sqlite3

import pytest

import sample
from loader import backup, db

HERE = os.path.dirname(os.path.abspath(__file__))


def _old_copy(tmp_path, version):
    path = str(tmp_path / "hu_penzugyek.db")
    shutil.copy(os.path.join(HERE, "fixtures", "sample_0_15_0.db"), path)
    conn = sqlite3.connect(path)
    if version <= 11:
        for column in ("ext_covered", "ext_force", "ext_name"):
            conn.execute(f"ALTER TABLE schedules DROP COLUMN {column}")
    if version <= 10:
        for column in ("orig_currency", "orig_amount"):
            conn.execute(f"ALTER TABLE transactions DROP COLUMN {column}")
    conn.execute(f"PRAGMA user_version = {version}")
    conn.commit()
    conn.close()
    return path


@pytest.mark.parametrize("version", [10, 11])
def test_upgrade_backs_up_then_migrates(tmp_path, version):
    path = _old_copy(tmp_path, version)
    rows = sqlite3.connect(path).execute("SELECT COUNT(*), SUM(amount) FROM transactions").fetchone()
    database = db.Database(path, "HUF", now=lambda: sample.NOW)
    database.open()
    made = database.startup_backup
    assert made and made["reason"] == "frissites"
    # a mentés a frissítés ELŐTTI állapot: még a régi sémaverzióval
    saved = sqlite3.connect(os.path.join(backup.backup_dir(path), made["name"]))
    assert saved.execute("PRAGMA user_version").fetchone()[0] == version
    assert saved.execute("SELECT COUNT(*), SUM(amount) FROM transactions").fetchone() == rows
    saved.close()
    assert database._conn.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert tuple(database._conn.execute("SELECT COUNT(*), SUM(amount) FROM transactions").fetchone()) == rows
    assert database.call("health")["ok"]
    # a régi mentés visszaállítható, és visszaállítás után is naprakész a séma
    database.call("backup_restore", {"name": made["name"]})
    assert database._conn.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert len(database.call("schedule_list")) == 4
    database.close()


def test_current_version_opens_without_backup(tmp_path):
    path = _old_copy(tmp_path, db.SCHEMA_VERSION)
    database = db.Database(path, "HUF", now=lambda: sample.NOW)
    database.open()
    assert database.startup_backup is None and not os.path.isdir(backup.backup_dir(path))
    database.close()


def test_new_database_needs_no_backup(tmp_path):
    database = db.Database(str(tmp_path / "uj.db"), "HUF")
    database.open()
    assert database.startup_backup is None and database.call("health")["ok"]
    database.close()


def test_newer_database_is_refused_untouched(tmp_path):
    path = _old_copy(tmp_path, db.SCHEMA_VERSION)
    conn = sqlite3.connect(path)
    conn.execute(f"PRAGMA user_version = {db.SCHEMA_VERSION + 5}")
    conn.commit()
    conn.close()
    before = open(path, "rb").read()
    with pytest.raises(db.ValidationError):
        db.Database(path, "HUF").open()
    assert open(path, "rb").read() == before
