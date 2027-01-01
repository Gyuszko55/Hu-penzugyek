"""A pénzügyi motor betöltése Home Assistant nélkül.

A `custom_components/hu_penzugyek/__init__.py` a Home Assistantot importálja, ezért a csomagot
nem importáljuk a szokásos úton: üres csomagként regisztráljuk, és csak a HA-független modulokat
(db, backup, core) töltjük be belőle. Így a tesztek bárhol futnak, ahol van Python.
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMPONENT = os.path.join(ROOT, "custom_components", "hu_penzugyek")


def load(component_dir: str = COMPONENT, alias: str = "hp_engine"):
    """A `db` modul a megadott mappából; több változat is betölthető más-más néven."""
    if alias not in sys.modules:
        package = types.ModuleType(alias)
        package.__path__ = [component_dir]
        sys.modules[alias] = package
    return importlib.import_module(f"{alias}.db")


def load_single_file(path: str, name: str):
    """Egyfájlos (0.15.0 előtti) adatréteg betöltése összehasonlításhoz."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


db = load()
money = importlib.import_module("hp_engine.core.money")
dates = importlib.import_module("hp_engine.core.dates")
backup = importlib.import_module("hp_engine.backup")
