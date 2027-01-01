"""Pénzösszegek kezelése lebegőpontos számítás nélkül.

Az adatbázis minden összeget egész számként, a pénznem századrészében tárol (fillér, cent).
A bevitt értékből `Decimal` segítségével lesz egész szám, így a 0,1 + 0,2 jellegű kerekítési
hibák nem jelenhetnek meg. Félnél felfelé kerekítünk (12,345 → 12,35), mint a számlákon.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

MINOR_PER_UNIT = 100
MAX_AMOUNT = Decimal(10) ** 15
_ONE = Decimal(1)
_SPACES = (" ", "\u00a0", "\u202f", "\u2009")


def to_decimal(value: Any) -> Decimal:
    """Szám vagy szöveg (tizedesvesszővel, szóközös ezres tagolással is) pontos tizedes törtként."""
    if isinstance(value, bool) or value is None:
        raise ValueError("nem szám")
    if isinstance(value, Decimal):
        number = value
    elif isinstance(value, int):
        number = Decimal(value)
    elif isinstance(value, float):
        # A float legrövidebb tizedes alakja az, amit a felhasználó beírt (0.1 → "0.1").
        number = Decimal(repr(value))
    else:
        text = str(value).strip()
        for space in _SPACES:
            text = text.replace(space, "")
        text = text.replace("−", "-").replace(",", ".")
        try:
            number = Decimal(text)
        except InvalidOperation as err:
            raise ValueError("nem szám") from err
    if not number.is_finite():
        raise ValueError("nem véges szám")
    # Ennél nagyobb összeg nem fér el az adatbázis egész számában (és elírás is biztosan).
    if abs(number) > MAX_AMOUNT:
        raise ValueError("túl nagy szám")
    return number


def to_minor(value: Any) -> int:
    """Összeg → egész századrész (1 234,5 → 123450)."""
    return int((to_decimal(value) * MINOR_PER_UNIT).quantize(_ONE, rounding=ROUND_HALF_UP))


def from_minor(value: int | None) -> float:
    """Egész századrész → megjeleníthető szám. Számolni az egész értékkel kell, nem ezzel."""
    return (value or 0) / MINOR_PER_UNIT


def convert_minor(amount_minor: int, rate: Any) -> int:
    """Átváltás árfolyammal, egész századrészre kerekítve."""
    return int((Decimal(amount_minor) * to_decimal(rate)).quantize(_ONE, rounding=ROUND_HALF_UP))


def split_evenly(total_minor: int, parts: int) -> list[int]:
    """Összeg szétosztása úgy, hogy a részek összege pontosan az eredeti legyen."""
    if parts <= 0:
        raise ValueError("a részek száma pozitív legyen")
    base, rest = divmod(total_minor, parts)
    return [base + (1 if i < rest else 0) for i in range(parts)]
