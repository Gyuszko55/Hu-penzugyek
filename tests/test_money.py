"""Pénzkezelés: a bevitt összegből pontosan, kerekítési hiba nélkül lesz tárolt egész szám."""

from decimal import Decimal

import pytest

from loader import db, money


@pytest.mark.parametrize(
    ("value", "minor"),
    [
        (0, 0), (1, 100), (1240, 124000), (0.1, 10), (0.01, 1), (31.45, 3145), (18990.5, 1899050),
        ("1240", 124000), ("1 234,5", 123450), ("1\u00a0234,50", 123450), ("12.345,", None), ("0,1", 10),
        ("-500", -50000), ("−500", -50000), (Decimal("12.34"), 1234), ("1e3", 100000),
        # félnél felfelé kerekítünk – lebegőpontos számítással ezek hol felfelé, hol lefelé mennének
        ("1.005", 101), ("2.675", 268), ("0.125", 13), (1.005, 101), (2.675, 268), ("-1.005", -101),
        (0.1 + 0.2, 30), (1.1 * 3, 330),
    ],
)
def test_to_minor(value, minor):
    if minor is None:
        with pytest.raises(ValueError):
            money.to_minor(value)
    else:
        assert money.to_minor(value) == minor


@pytest.mark.parametrize("value", [None, "", "abc", "12,3,4", True, float("nan"), float("inf"), [], {}])
def test_to_minor_rejects(value):
    with pytest.raises((ValueError, TypeError)):
        money.to_minor(value)
    with pytest.raises(db.ValidationError):
        db._to_minor(value)


def test_sums_are_exact():
    # 0,10 Ft tízszer pontosan 1 Ft – egész számokkal számolva nincs halmozódó hiba
    assert sum(money.to_minor(0.1) for _ in range(10)) == money.to_minor(1)
    assert sum(money.to_minor("0,01") for _ in range(100000)) == money.to_minor(1000)


def test_convert_and_split():
    assert money.convert_minor(3145, "362.48013") == 1140000  # 31,45 EUR → 11 400,00 Ft
    assert money.convert_minor(1140000, Decimal(1) / Decimal("362.48013")) == 3145
    assert money.split_evenly(10000, 3) == [3334, 3333, 3333]
    assert sum(money.split_evenly(1, 7)) == 1
    with pytest.raises(ValueError):
        money.split_evenly(100, 0)


def test_from_minor_round_trip():
    for minor in (0, 1, 99, 100, 3145, 123456789, -52760):
        assert money.to_minor(money.from_minor(minor)) == minor


@pytest.mark.parametrize("value", ["1e400", "1e16", 10**16, "-1e16", "9" * 40])
def test_absurdly_large_amounts_are_refused_cleanly(value):
    with pytest.raises(ValueError):
        money.to_minor(value)
    assert money.to_minor("999999999999999") == 99999999999999900
