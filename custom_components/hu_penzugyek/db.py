"""SQLite tárolás és üzleti logika a Pénzügyek integrációhoz.

Ez a modul szándékosan nem importál semmit a Home Assistantból, így
önállóan is tesztelhető. Minden hívás a `Database.call()` metóduson megy át.

Az összegek az adatbázisban egész számként (század egységben) vannak tárolva,
hogy az összegzések ne torzuljanak lebegőpontos kerekítés miatt.
"""

from __future__ import annotations

from .core.exceptions import ValidationError
from .engine.api import ADMIN_METHODS, API_METHODS, INTERNAL_METHODS, READ_METHODS, WRITE_METHODS
from .engine.accounts import Accounts
from .engine.audit import Audit
from .engine.bankimport import BankImport
from .engine.base import Core
from .engine.budgets import Budgets
from .engine.cashflow import Cashflow
from .engine.documents import Documents
from .engine.goals import Goals
from .engine.financisto import Financisto
from .engine.masters import Masters
from .engine.printing import Printing
from .engine.rates import Rates
from .engine.reports import Reports
from .engine.review import Review
from .engine.rezsi import Rezsi
from .engine.rezsilink import RezsiLink
from .engine.safety import Safety
from .engine.schedules import Schedules
from .engine.summary import Summary
from .engine.transactions import Transactions
from .engine.wealth import Wealth
from .engine.common import _from_minor, _to_minor
from .engine.schema import SCHEMA_VERSION

__all__ = ["ADMIN_METHODS", "API_METHODS", "INTERNAL_METHODS", "READ_METHODS", "SCHEMA_VERSION", "WRITE_METHODS", "Database", "ValidationError"]


class Database(Audit, Safety, Goals, Cashflow, BankImport, Wealth, Documents, Accounts, Masters, Transactions, Schedules, Reports, Review, Printing, Budgets, Summary, Rates, Rezsi, RezsiLink, Financisto, Core):
    """Egyetlen SQLite fájl köré épített, szálbiztos adatréteg.

    A műveletek területenként külön modulban vannak (`engine/`); ez az osztály fogja össze őket.
    """
