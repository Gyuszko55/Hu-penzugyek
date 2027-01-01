"""Idő és dátum egy helyről: a pénzügyi „ma" a Home Assistant időzónája szerint értendő.

A Home Assistant gyakran UTC-re állított rendszeren fut; a rendszeróra szerinti nap éjfél körül
eltérhet a felhasználó napjától. Ezért az adatréteg nem a rendszerórát kérdezi, hanem egy
kívülről kapott órát – az integráció a Home Assistant időzónás óráját adja át.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime


class Clock:
    """A pillanatnyi időt adó forrás; tesztben rögzített időre cserélhető."""

    def __init__(self, now: Callable[[], datetime] | None = None) -> None:
        self._now = now or datetime.now

    def now(self) -> datetime:
        return self._now()

    def today(self) -> date:
        return self._now().date()

    def stamp(self) -> str:
        """Rekord létrehozásának időpontja (helyi idő, másodpercre)."""
        return self._now().replace(tzinfo=None).isoformat(timespec="seconds")

    def hhmm(self) -> str:
        return self._now().strftime("%H:%M")


def fixed_clock(moment: datetime) -> Clock:
    return Clock(lambda: moment)
