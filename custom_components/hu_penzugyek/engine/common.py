"""Közös állandók és segédfüggvények."""

from __future__ import annotations

import calendar
import unicodedata
from datetime import date, timedelta
from typing import Any

from ..core import money
from ..core.exceptions import ValidationError

KINDS = ("expense", "income", "transfer")


FREQS = ("once", "daily", "weekly", "monthly", "yearly")


ACCOUNT_TYPES = ("bank", "cash", "card", "credit", "savings", "other")


# A bizonylat fizetési állapota (a Financisto szerint): függőben, nem egyeztetett, elszámolva, egyeztetve.
TX_STATUSES = ("PN", "UR", "CL", "RC")


# rezsi_home: a Rezsikövető figyelembe vett háztartása (entry_id), hiányában mind;
# rezsi_from: az ettől a naptól kifizetett számlákat kínáljuk könyvelésre;
# rezsi_auto: „0”: az ott kifizetett számla bizonylata nem készül el magától
SETTING_KEYS = ("rezsi_home", "rezsi_from", "rezsi_auto")


MASTER_TABLES = ("partners", "cost_centers", "categories", "locations")


PATH_SEP = " › "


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
# árfolyamon; ha csak későbbi van, a legkorábbin – ez becslés, a kimutatás külön jelzi
# (`estimated_rates`). Árfolyam nélkül NULL.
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
