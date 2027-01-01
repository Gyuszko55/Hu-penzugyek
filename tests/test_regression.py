"""Az új pénzügyi motor ugyanazt számolja, mint a 0.15.0.

A `fixtures/golden_0_15_0.json` azt rögzíti, amit a 0.15.0 adatrétege a mintaadatból számolt.
Két úton ellenőrizzük: (1) a mintaadatot az új motorral újra felvéve, (2) a 0.15.0-val készült
adatbázisfájlt az új motorral megnyitva. Mindkét eredménynek egyeznie kell a rögzítettel.
"""

import json
import os
import shutil

import sample
from loader import db

HERE = os.path.dirname(os.path.abspath(__file__))
GOLDEN = json.load(open(os.path.join(HERE, "fixtures", "golden_0_15_0.json"), encoding="utf-8"))


def _normal(value):
    return json.loads(json.dumps(value, ensure_ascii=False, sort_keys=True))


# A 0.15.0 óta hozzáadott mezők: ezek hiánya a régi eredményben nem eltérés.
NEWER = {"estimated_rates"}


def _diff(a, b, path=""):
    """Az első néhány eltérés helye – hogy a hibaüzenet megmondja, mi változott."""
    if type(a) is not type(b):
        return [f"{path}: {a!r} != {b!r}"]
    if isinstance(a, dict):
        out = []
        for key in sorted(set(a) | set(b)):
            if key in NEWER and key not in b:
                continue
            if key not in a or key not in b:
                out.append(f"{path}.{key}: csak az egyikben van")
            else:
                out += _diff(a[key], b[key], f"{path}.{key}")
        return out[:10]
    if isinstance(a, list):
        if len(a) != len(b):
            return [f"{path}: {len(a)} != {len(b)} elem"]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += _diff(x, y, f"{path}[{i}]")
        return out[:10]
    return [] if a == b else [f"{path}: {a!r} != {b!r}"]


def test_rebuilt_sample_matches_0_15_0(tmp_path):
    database = db.Database(str(tmp_path / "new.db"), "HUF", now=lambda: sample.NOW)
    database.open()
    ids = sample.build(database)
    assert ids == GOLDEN["ids"]
    assert _diff(_normal(sample.snapshot(database, ids)), GOLDEN["snapshot"]) == []
    assert database.call("health")["ok"]
    database.close()


def test_database_file_from_0_15_0_matches(tmp_path):
    path = tmp_path / "old.db"
    shutil.copy(os.path.join(HERE, "fixtures", "sample_0_15_0.db"), path)
    database = db.Database(str(path), "HUF", now=lambda: sample.NOW)
    database.open()
    assert _diff(_normal(sample.snapshot(database, GOLDEN["ids"])), GOLDEN["snapshot"]) == []
    health = database.call("health")
    assert health["ok"], health["problems"]
    database.close()


def test_balance_equals_opening_plus_movements(tmp_path):
    """Minden számlán: egyenleg = nyitóegyenleg + a mozgások összege (egész századrészben számolva)."""
    database = db.Database(str(tmp_path / "b.db"), "HUF", now=lambda: sample.NOW)
    database.open()
    sample.build(database)
    conn = database._conn
    for acc in database.call("bootstrap")["accounts"]:
        moved = conn.execute(
            """SELECT COALESCE(SUM(CASE kind WHEN 'income' THEN amount ELSE -amount END), 0) FROM transactions WHERE account_id = ?""",
            (acc["id"],),
        ).fetchone()[0] + conn.execute(
            "SELECT COALESCE(SUM(COALESCE(to_amount, amount)), 0) FROM transactions WHERE kind = 'transfer' AND to_account_id = ?", (acc["id"],)
        ).fetchone()[0]
        opening = conn.execute("SELECT opening_balance FROM accounts WHERE id = ?", (acc["id"],)).fetchone()[0]
        assert round(acc["balance"] * 100) == opening + moved, acc["name"]
        history = database.call("account_history", {"account_id": acc["id"]})["points"]
        assert history[-1]["balance"] == acc["balance"], acc["name"]
    database.close()
