"""Pénzügyek – háztartási pénzügyi nyilvántartás Home Assistanthoz."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import frontend, panel_custom, persistent_notification, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    CONF_ALLOW_NON_ADMIN,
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
from .db import API_METHODS, WRITE_METHODS, Database, ValidationError

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR]
NOTIFICATION_ID = f"{DOMAIN}_due"


@dataclass
class Runtime:
    """Az integráció futás közbeni állapota."""

    db: Database
    coordinator: DataUpdateCoordinator
    currency: str
    allow_non_admin: bool
    notify_service: str


def _runtime(hass: HomeAssistant) -> Runtime | None:
    return hass.data.get(DOMAIN, {}).get("runtime")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Az integráció beállítása."""
    domain_data = hass.data.setdefault(DOMAIN, {})

    currency = (entry.data.get(CONF_CURRENCY) or hass.config.currency or "HUF").upper()
    db = Database(hass.config.path(DB_FILE), currency)
    await hass.async_add_executor_job(db.open)

    async def _update() -> dict[str, Any]:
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

    async def _daily(_now) -> None:
        await coordinator.async_refresh()
        await _async_notify_due(hass, push=True)

    entry.async_on_unload(async_track_time_change(hass, _daily, hour=8, minute=0, second=0))
    entry.async_on_unload(entry.add_update_listener(_async_reload))

    await _async_notify_due(hass, push=False)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Az integráció leállítása."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        frontend.async_remove_panel(hass, PANEL_URL)
        runtime = hass.data[DOMAIN].pop("runtime", None)
        if runtime is not None:
            await hass.async_add_executor_job(runtime.db.close)
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def _async_notify_due(hass: HomeAssistant, push: bool) -> None:
    """Értesítés az esedékes, még meg nem erősített ütemezett tételekről."""
    runtime = _runtime(hass)
    if runtime is None or not runtime.coordinator.data:
        return
    due = runtime.coordinator.data.get("due", [])
    if not due:
        persistent_notification.async_dismiss(hass, NOTIFICATION_ID)
        return
    rows = "\n".join(
        f"- {item['next_due']}: {item['name']} – "
        f"{format(item['amount'], ',.0f').replace(',', ' ')} {item.get('currency', runtime.currency)}"
        for item in due
    )
    message = (
        f"{len(due)} ütemezett tétel vár megerősítésre:\n{rows}\n\n"
        f"[Megnyitás](/{PANEL_URL})"
    )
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
            "message": f"{len(due)} ütemezett tétel vár megerősítésre.\n{rows}",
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
    if method not in API_METHODS:
        connection.send_error(msg["id"], "unknown_method", f"Ismeretlen művelet: {method}")
        return
    try:
        result = await hass.async_add_executor_job(runtime.db.call, method, msg.get("params") or {})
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
def _async_after_write(hass: HomeAssistant) -> None:
    """Módosítás után a szenzorok és az értesítés frissítése."""
    runtime = _runtime(hass)
    if runtime is None:
        return

    async def _refresh() -> None:
        await runtime.coordinator.async_refresh()
        async_dispatcher_send(hass, SIGNAL_UPDATED)
        await _async_notify_due(hass, push=False)

    hass.async_create_task(_refresh())
