"""Pénzügyek – háztartási pénzügyi nyilvántartás Home Assistanthoz."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import frontend, panel_custom, persistent_notification, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ALLOW_NON_ADMIN,
    CONF_AMOUNT_SENSORS,
    CONF_CURRENCY,
    CONF_NOTIFY_SERVICE,
    DB_FILE,
    DOMAIN,
    PANEL_COMPONENT,
    PANEL_URL,
    SIGNAL_UPDATED,
    STATIC_URL,
    VERSION,
)
from .db import ADMIN_METHODS, API_METHODS, INTERNAL_METHODS, WRITE_METHODS, Database, ValidationError
from .rezsi_source import SIGNAL_CHANGED, async_send, async_snapshot

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR]
NOTIFICATION_ID = f"{DOMAIN}_due"
SERVICE_ADD = "add_transaction"
REZSI_DELAY = 2  # másodperc: a Rezsikövető jelzése után ennyit várunk
DAILY_HOUR = 8  # a napi mentés és értesítés órája
SERVICE_ADD_SCHEMA = vol.Schema(
    {
        vol.Required("account"): cv.string,
        # Számként vagy szövegként is jöhet ("1240,50"); az ellenőrzést és a kerekítést a pénzügyi motor végzi.
        vol.Required("amount"): vol.Any(int, float, str),
        vol.Optional("kind", default="expense"): vol.In(["expense", "income"]),
        vol.Optional("partner"): cv.string,
        vol.Optional("category"): cv.string,
        vol.Optional("cost_center"): cv.string,
        vol.Optional("location"): cv.string,
        vol.Optional("note"): cv.string,
        vol.Optional("date"): cv.string,
        vol.Optional("time"): cv.string,
    }
)


@dataclass
class Runtime:
    """Az integráció futás közbeni állapota."""

    db: Database
    coordinator: DataUpdateCoordinator
    currency: str
    allow_non_admin: bool
    notify_service: str
    amount_sensors: bool = True
    # A Rezsikövetővel egyszerre egy egyeztetés folyjon: a küldés utáni állapotot csak utána szabad olvasni.
    link_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


def _runtime(hass: HomeAssistant) -> Runtime | None:
    return hass.data.get(DOMAIN, {}).get("runtime")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Az integráció beállítása."""
    domain_data = hass.data.setdefault(DOMAIN, {})

    currency = (entry.data.get(CONF_CURRENCY) or hass.config.currency or "HUF").upper()
    # Az adatréteg a Home Assistant időzónája szerinti órát kapja (a rendszeróra gyakran UTC).
    db = Database(hass.config.path(DB_FILE), currency, now=dt_util.now)
    await hass.async_add_executor_job(db.open)
    if db.startup_backup:
        _LOGGER.info("Verziófrissítés előtt mentés készült: %s", db.startup_backup["name"])
    health = await hass.async_add_executor_job(db.call, "health")
    if not health["ok"]:
        _LOGGER.warning("Az adatbázis ellenőrzése hibát talált: %s", "; ".join(health["problems"]))

    async def _update() -> dict[str, Any]:
        # Az ütemezések változhattak: a párosítás a meglévő Rezsikövető-adatokkal frissül (ezek lekérése: _sync_rezsi).
        await hass.async_add_executor_job(db.call, "ext_sync")
        return await hass.async_add_executor_job(db.call, "summary")

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        config_entry=entry,
        name=DOMAIN,
        update_method=_update,
        # Óránkénti frissítés a naptári váltások (új hónap, új esedékesség) miatt.
        update_interval=timedelta(hours=1),
    )
    await coordinator.async_config_entry_first_refresh()

    runtime = Runtime(
        db=db,
        coordinator=coordinator,
        currency=currency,
        allow_non_admin=entry.options.get(CONF_ALLOW_NON_ADMIN, False),
        notify_service=(entry.options.get(CONF_NOTIFY_SERVICE) or "").strip(),
        amount_sensors=entry.options.get(CONF_AMOUNT_SENSORS, True),
    )
    domain_data["runtime"] = runtime

    websocket_api.async_register_command(hass, ws_call)

    if not domain_data.get("static_registered"):
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    STATIC_URL, str(Path(__file__).parent / "frontend"), cache_headers=False
                )
            ]
        )
        domain_data["static_registered"] = True

    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name=PANEL_COMPONENT,
        sidebar_title="Pénzügyek",
        sidebar_icon="mdi:wallet",
        module_url=f"{STATIC_URL}/panel.js?v={VERSION}",
        require_admin=not runtime.allow_non_admin,
        config={"currency": runtime.currency, "version": VERSION},
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def _add_transaction(call: ServiceCall) -> ServiceResponse:
        """Bizonylat felvétele automatizmusból, szkriptből vagy hangvezérlésből."""
        # Automatizmusnak nincs felhasználója; felhasználónál ugyanaz a jogosultság kell, mint a panelhez.
        if call.context.user_id and not runtime.allow_non_admin:
            user = await hass.auth.async_get_user(call.context.user_id)
            if user is None or not user.is_admin:
                raise ServiceValidationError("Nincs jogosultságod bizonylatot felvenni.")
        try:
            result = await hass.async_add_executor_job(db.call, "quick_add", dict(call.data), "szolgáltatás")
        except ValidationError as err:
            raise ServiceValidationError(str(err)) from err
        _async_after_write(hass)
        return {"id": result["id"]}

    hass.services.async_register(
        DOMAIN,
        SERVICE_ADD,
        _add_transaction,
        schema=SERVICE_ADD_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )

    async def _started(_hass: HomeAssistant) -> None:
        """Induláskor a Rezsikövető később töltődhet be: az adatait a teljes indulás után vesszük át."""
        if dt_util.now().hour >= DAILY_HOUR and not await _daily_done():
            await _daily(None)  # a 8:00-s feladat kimaradt, mert akkor épp nem futott a Home Assistant
            return
        await _async_sync_rezsi(hass)
        await coordinator.async_refresh()
        await _async_notify_due(hass, push=False)

    async def _daily_done() -> bool:
        """Lefutott-e ma a napi feladat (a napi mentés jelzi)."""
        today = dt_util.now().date().isoformat()
        items = (await hass.async_add_executor_job(db.call, "backup_list"))["items"]
        return any(i["reason"] == "napi" and i["created"].startswith(today) for i in items)

    async def _hourly(_now) -> None:
        await _async_sync_rezsi(hass)
        await coordinator.async_refresh()

    async def _daily(_now) -> None:
        try:
            await hass.async_add_executor_job(db.call, "backup_create", {"reason": "napi"})
        except Exception:  # noqa: BLE001 – a mentés hibája ne állítsa meg a napi frissítést
            _LOGGER.exception("A napi automatikus mentés nem sikerült")
        await _async_sync_rezsi(hass)
        await coordinator.async_refresh()
        await _async_notify_due(hass, push=True)

    entry.async_on_unload(async_track_time_change(hass, _daily, hour=DAILY_HOUR, minute=0, second=0))
    # Óránként, de nem egész órakor (akkor fut a legtöbb más automatizmus).
    entry.async_on_unload(async_track_time_change(hass, _hourly, minute=17, second=0))

    pending: list[Any] = []

    async def _rezsi_changed(_now: Any = None) -> None:
        pending.clear()
        if await _async_sync_rezsi(hass):
            await _async_refresh(hass)

    @callback
    def _rezsi_signal(*_args: Any) -> None:
        """A Rezsikövetőben változott valami: kis várakozással, hogy több gyors jelzésből egy egyeztetés legyen."""
        if not pending:
            pending.append(async_call_later(hass, REZSI_DELAY, _rezsi_changed))

    @callback
    def _cancel_pending() -> None:
        while pending:
            pending.pop()()

    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CHANGED, _rezsi_signal))
    entry.async_on_unload(_cancel_pending)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    entry.async_on_unload(async_at_started(hass, _started))

    await _async_notify_due(hass, push=False)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Az integráció leállítása."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        frontend.async_remove_panel(hass, PANEL_URL)
        hass.services.async_remove(DOMAIN, SERVICE_ADD)
        runtime = hass.data[DOMAIN].pop("runtime", None)
        if runtime is not None:
            await hass.async_add_executor_job(runtime.db.close)
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def _async_sync_rezsi(hass: HomeAssistant) -> bool:
    """Egyeztetés a Rezsikövetővel mindkét irányban; igaz, ha emiatt itt bármi változott.

    Előbb a friss állapotot vesszük át, aztán elküldjük, amit itt változtattak (kifizetve, új dátum, törölt bizonylat),
    és a küldés utáni állapotot újra átvesszük. Ami nem küldhető el, az a következő egyeztetésre marad.
    """
    runtime = _runtime(hass)
    if runtime is None:
        return False
    async with runtime.link_lock:
        changed = await _async_take_rezsi(hass)
        if await _async_push_rezsi(hass):
            await _async_take_rezsi(hass)
            changed = True
    return changed


async def _async_push_rezsi(hass: HomeAssistant) -> bool:
    """Az itt megváltozott fizetések elküldése; igaz, ha volt mit."""
    if (runtime := _runtime(hass)) is None:
        return False
    sent = False
    for item in await hass.async_add_executor_job(runtime.db.call, "ext_pending"):
        try:
            ok = await async_send(hass, item)
        except Exception as err:  # noqa: BLE001 – a Rezsikövető nélkül is működnie kell mindennek
            _LOGGER.info("A fizetés most nem küldhető el a Rezsikövetőnek, később újrapróbáljuk: %s", str(err) or type(err).__name__)
            continue
        await hass.async_add_executor_job(runtime.db.call, "ext_sent", {"key": item["key"], "day": item["day"], "ok": ok})
        sent = True
    return sent


async def _async_take_rezsi(hass: HomeAssistant) -> bool:
    """A Rezsikövető friss adatainak átvétele; igaz, ha emiatt itt változott valami."""
    snapshot = await async_snapshot(hass)
    runtime = _runtime(hass)
    if runtime is None:
        return False  # közben leállították az integrációt
    try:
        result = await hass.async_add_executor_job(runtime.db.call, "ext_sync", {"snapshot": snapshot})
    except Exception:  # noqa: BLE001 – a Rezsikövető nélkül is működnie kell mindennek
        _LOGGER.exception("A Rezsikövető adatainak feldolgozása nem sikerült")
        return False
    _async_fire_events(hass)
    return bool(result["changed"])


def ext_digest(items: list[dict[str, Any]], today: str) -> str:
    """A Rezsikövető teendői: fizetendő (lejárt, ma esedékes), illetve kifizetett, de még le nem könyvelt számlák."""
    parts = []
    for title, group in (
        ("Rezsikövető – lejárt", [i for i in items if i["state"] == "open" and i["due"] < today]),
        ("Rezsikövető – ma esedékes", [i for i in items if i["state"] == "open" and i["due"] >= today]),
        ("Rezsikövető – kifizetve, könyvelésre vár", [i for i in items if i["state"] == "paid"]),
    ):
        if group:
            total = sum(i["amount"] for i in group)
            parts.append(f"**{title}** ({len(group)} tétel, {_money(total, group[0]['currency'])})")
            parts += [f"- {i['due']}: {i['name']} – {_money(i['amount'], i['currency'])}" for i in group]
    return "\n".join(parts)


def _money(value: float, cur: str) -> str:
    return f"{format(value, ',.0f').replace(',', ' ')} {cur}"


def due_digest(due: list[dict[str, Any]], currency: str, today: str) -> str:
    """Az esedékes tételek két csoportban (lejárt, ma esedékes), csoportonként összeggel."""

    parts = []
    for title, items in (
        ("Lejárt", [i for i in due if i["next_due"] < today]),
        ("Ma esedékes", [i for i in due if i["next_due"] >= today]),
    ):
        if not items:
            continue
        totals: dict[str, float] = {}
        for item in items:
            cur = item.get("currency", currency)
            totals[cur] = totals.get(cur, 0) + item["amount"]
        total = " + ".join(_money(v, c) for c, v in totals.items())
        parts.append(f"**{title}** ({len(items)} tétel, {total})")
        parts += [
            f"- {item['next_due']}: {item['name']} – {_money(item['amount'], item.get('currency', currency))}"
            for item in items
        ]
    return "\n".join(parts)


async def _async_notify_due(hass: HomeAssistant, push: bool) -> None:
    """Értesítés az esedékes, még meg nem erősített ütemezett tételekről."""
    runtime = _runtime(hass)
    if runtime is None or not runtime.coordinator.data:
        return
    due = runtime.coordinator.data.get("due", [])
    ext_due = runtime.coordinator.data.get("ext_due", [])
    if not due and not ext_due:
        persistent_notification.async_dismiss(hass, NOTIFICATION_ID)
        return
    today = dt_util.now().date().isoformat()
    rows = "\n".join(part for part in (due_digest(due, runtime.currency, today), ext_digest(ext_due, today)) if part)
    heads = ([f"{len(due)} ütemezett tétel vár megerősítésre"] if due else []) + (
        [f"{len(ext_due)} számla a Rezsikövetőből"] if ext_due else [])
    head = ", ".join(heads)
    # A Home Assistant értesítését minden felhasználó látja: a részletek csak akkor kerülnek bele, ha a panel is nyitott nekik.
    message = f"{head}:\n{rows}" if runtime.allow_non_admin else f"{head}."
    message += f"\n\n[Megnyitás](/{PANEL_URL})"
    persistent_notification.async_create(
        hass, message, title="Pénzügyek – esedékes tételek", notification_id=NOTIFICATION_ID
    )
    if not push or not runtime.notify_service:
        return
    service = runtime.notify_service.removeprefix("notify.")
    if not hass.services.has_service("notify", service):
        _LOGGER.warning("A megadott értesítő szolgáltatás nem létezik: notify.%s", service)
        return
    await hass.services.async_call(
        "notify",
        service,
        {
            "title": "Pénzügyek – esedékes tételek",
            "message": f"{head}.\n{rows.replace('**', '')}",
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/call",
        vol.Required("method"): str,
        vol.Optional("params"): dict,
    }
)
@websocket_api.async_response
async def ws_call(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """A panel minden kérése ezen az egy parancson keresztül érkezik."""
    runtime = _runtime(hass)
    if runtime is None:
        connection.send_error(msg["id"], "not_ready", "Az integráció nincs betöltve.")
        return
    if not connection.user.is_admin and not runtime.allow_non_admin:
        connection.send_error(msg["id"], "unauthorized", "Nincs jogosultságod ehhez.")
        return
    method = msg["method"]
    if method == "ext_refresh":
        # A Rezsikövető friss állapota (a panel nyitásakor, hogy az ott imént fizetettnek jelölt számla is látszódjon).
        changed = await _async_sync_rezsi(hass)
        if (runtime := _runtime(hass)) is None:
            connection.send_error(msg["id"], "not_ready", "Az integráció nincs betöltve.")
            return
        result = await hass.async_add_executor_job(runtime.db.call, "ext_items")
        connection.send_result(msg["id"], {**result, "changed": changed})
        hass.async_create_task(runtime.coordinator.async_refresh())
        return
    if method not in API_METHODS or method in INTERNAL_METHODS:
        connection.send_error(msg["id"], "unknown_method", f"Ismeretlen művelet: {method}")
        return
    if method in ADMIN_METHODS and not connection.user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "Ehhez a művelethez rendszergazdai jogosultság kell.")
        return
    try:
        result = await hass.async_add_executor_job(runtime.db.call, method, msg.get("params") or {}, "panel")
    except ValidationError as err:
        connection.send_error(msg["id"], "invalid", str(err))
        return
    except Exception:  # noqa: BLE001 - a panelnek mindig választ kell kapnia
        _LOGGER.exception("Váratlan hiba a(z) %s művelet közben", method)
        connection.send_error(msg["id"], "unknown_error", "Váratlan hiba, részletek a naplóban.")
        return
    connection.send_result(msg["id"], result)
    if method in WRITE_METHODS:
        _async_after_write(hass)


@callback
def _async_fire_events(hass: HomeAssistant) -> None:
    """A módosítások eseményként is megjelennek, automatizmusok indíthatók róluk."""
    if (runtime := _runtime(hass)) is not None:
        for kind, data in runtime.db.pop_events():
            hass.bus.async_fire(f"{DOMAIN}_{kind}", data)


async def _async_refresh(hass: HomeAssistant) -> None:
    """A szenzorok és az értesítés frissítése."""
    if (runtime := _runtime(hass)) is None:
        return
    await runtime.coordinator.async_refresh()
    async_dispatcher_send(hass, SIGNAL_UPDATED)
    await _async_notify_due(hass, push=False)


@callback
def _async_after_write(hass: HomeAssistant) -> None:
    """Módosítás után: események, a fizetés továbbítása a Rezsikövetőnek, szenzorok és értesítés."""
    if (runtime := _runtime(hass)) is None:
        return
    _async_fire_events(hass)

    async def _follow() -> None:
        if await hass.async_add_executor_job(runtime.db.call, "ext_pending"):
            await _async_sync_rezsi(hass)
        await _async_refresh(hass)

    hass.async_create_task(_follow())
