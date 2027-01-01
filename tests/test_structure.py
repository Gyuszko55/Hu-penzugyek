"""A modulokra bontott adatréteg szerkezete: minden művelet megvan, és semmi nem függ a Home Assistanttól."""

import ast
import glob
import os

from loader import COMPONENT, db


def test_every_api_method_is_implemented():
    missing = [name for name in sorted(db.API_METHODS) if not callable(getattr(db.Database, f"_{name}", None))]
    assert missing == []
    assert db.READ_METHODS | db.WRITE_METHODS == db.API_METHODS
    assert not (db.READ_METHODS & db.WRITE_METHODS)


def test_no_method_is_defined_twice():
    """Két modul nem adhatja ugyanazt a metódust – különben az egyik észrevétlenül felülírná a másikat."""
    seen: dict[str, str] = {}
    for base in db.Database.__mro__[1:-1]:
        for name, value in vars(base).items():
            if callable(value) or isinstance(value, staticmethod):
                assert name not in seen or name.startswith("__"), f"{name}: {seen.get(name)} és {base.__name__}"
                seen[name] = base.__name__


def test_engine_does_not_import_home_assistant():
    files = [os.path.join(COMPONENT, "db.py"), os.path.join(COMPONENT, "backup.py")]
    files += glob.glob(os.path.join(COMPONENT, "engine", "*.py")) + glob.glob(os.path.join(COMPONENT, "core", "*.py"))
    assert len(files) > 15
    for path in files:
        tree = ast.parse(open(path, encoding="utf-8").read())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module or ""]
            assert not any(n.split(".")[0] == "homeassistant" for n in names), path
