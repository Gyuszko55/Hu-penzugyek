"""A Rezsikövető (hu_rezsi) adatainak átvétele a háttérben, nyitott panel nélkül.

Ugyanazokat a parancsokat kérdezi le, amelyeket a Rezsikövető saját panelje is használ, csak belülről, egy
helyettesítő kapcsolattal. A Rezsikövetőben semmit nem módosít. A számítás a Home Assistanttól független
motorban van (`engine/rezsi.py`); ez a modul csak összegyűjti és a szükséges mezőkre szűkíti az adatokat.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

_LOGGER = logging.getLogger(__name__)
REZSI_DOMAIN = "hu_rezsi"
TIMEOUT = 30


class _Connection:
    """A websocket-kapcsolat helyettesítője: a választ nem elküldi, hanem visszaadja."""

    def __init__(self, future: asyncio.Future) -> None:
        self._future = future

    def send_result(self, _ident: int, result: Any = None) -> None:
        if not self._future.done():
            self._future.set_result(result)

    def send_error(self, _ident: int, code: str, message: str, *_args: Any, **_kwargs: Any) -> None:
        if not self._future.done():
            self._future.set_exception(RuntimeError(f"{code}: {message}"))


async def _ask(hass: Any, command: str, **params: Any) -> dict[str, Any]:
    registered = (hass.data.get("websocket_api") or {}).get(command)
    if registered is None:
        raise RuntimeError(f"A Rezsikövető nem ismeri ezt a parancsot: {command}")
    future = asyncio.get_running_loop().create_future()
    registered[0](hass, _Connection(future), {"id": 1, "type": command, **params})
    return await asyncio.wait_for(future, TIMEOUT)


def _day(value: Any) -> str:
    return str(value)[:10] if value else ""


def _amount(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def slim_home(home: dict[str, Any], statement: dict[str, Any]) -> dict[str, Any]:
    """Egy háztartás a motornak: fiókok, előfizetés-tételek, számlák és várható számlák."""
    meta = {f.get("sid"): f for f in home.get("fiokok") or []}
    accounts = []
    for f in statement.get("fiokok") or []:
        m = meta.get(f.get("sid")) or {}
        bills = []
        for x in f.get("szamlak") or []:
            pay = x.get("fizetes") or {}
            due = _day(pay.get("utemezett") or pay.get("hatarido") or x.get("hatarido") or x.get("kelte"))
            bills.append({
                "number": str(x.get("sorszam") or ""),
                "state": x.get("penztar_jelleg") or "",
                "amount": _amount(x.get("penztar_osszeg")),
                "due": due,
                "paid_on": _day(pay.get("datum")) or due,
            })
        expected = []
        for v in f.get("varhato") or []:
            amount = v.get("penztar_osszeg")
            expected.append({"name": v.get("nev") or "", "due": _day(v.get("hatarido") or v.get("kelte")),
                             "amount": _amount(v.get("osszeg") if amount is None else amount)})
        accounts.append({
            "sid": f.get("sid"),
            "name": (f.get("nev") or "").strip(),
            "utility": f.get("kozmu") or "",
            "category": m.get("kategoria") or "rezsi",
            # A szolgáltató nevét csak a számlakimutatás adja át, a fiókadat nem.
            "provider": f.get("szolgaltato") or "",
            "itemized": bool(m.get("teteles") or m.get("tetelek")),
            "items": [{"key": str(t.get("kulcs")), "name": t.get("nev") or "", "provider": t.get("szolgaltato") or "",
                       "amount": _amount(t.get("kovetkezo_osszeg_ft") or t.get("osszeg_ft"))} for t in m.get("tetelek") or []],
            "bills": bills,
            "expected": expected,
        })
    return {"entry_id": home.get("entry_id"), "name": home.get("nev") or "", "accounts": accounts}


async def async_snapshot(hass: Any) -> dict[str, Any]:
    """A Rezsikövető pillanatképe.

    status: `absent` – nincs telepítve; `unavailable` – van, de most nem olvasható (indul, hibás); `ok`.
    """
    entries = [e for e in hass.config_entries.async_entries(REZSI_DOMAIN) if not getattr(e, "disabled_by", None)]
    if not entries:
        return {"status": "absent"}
    try:
        data = await _ask(hass, f"{REZSI_DOMAIN}/adatok")
        homes = []
        for home in data.get("haztartasok") or []:
            statement = await _ask(hass, f"{REZSI_DOMAIN}/szamla_kimutatas", entry_id=home["entry_id"])
            homes.append(slim_home(home, statement))
    except Exception as err:  # noqa: BLE001 – a másik integráció hibája nem állíthatja meg a pénzügyeket
        _LOGGER.debug("A Rezsikövető adatai most nem olvashatók", exc_info=True)
        return {"status": "unavailable", "error": str(err) or type(err).__name__}
    loaded = {h["entry_id"] for h in homes}
    return {"status": "ok", "homes": homes, "missing": [e.entry_id for e in entries if e.entry_id not in loaded]}
