"""Szenzorok: számlaegyenlegek, havi összegek, esedékes tételek."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from .const import DOMAIN, VERSION


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    runtime = hass.data[DOMAIN]["runtime"]
    coordinator: DataUpdateCoordinator = runtime.coordinator
    currency: str = runtime.currency

    counters = [DueSensor(coordinator, entry, runtime.amount_sensors), BudgetSensor(coordinator, entry, runtime.amount_sensors)]
    if not runtime.amount_sensors:
        # Összeg nem kerülhet szenzorba: csak a darabszámok maradnak, a korábbi összeg-szenzorok törlődnek.
        _remove_entities(hass, entry, lambda key: key.startswith("account_") or key in SUMMARY_KEYS)
        async_add_entities(counters)
        return

    async_add_entities(
        [
            SummarySensor(coordinator, entry, currency, "total", "Összes egyenleg", "mdi:sigma"),
            SummarySensor(
                coordinator, entry, currency, "total_all", "Összes egyenleg átszámítva", "mdi:sigma"
            ),
            SummarySensor(coordinator, entry, currency, "net_worth", "Nettó vagyon", "mdi:scale-balance"),
            SummarySensor(
                coordinator, entry, currency, "month_expense", "Havi kiadás", "mdi:cash-minus"
            ),
            SummarySensor(
                coordinator, entry, currency, "month_income", "Havi bevétel", "mdi:cash-plus"
            ),
            *counters,
        ]
    )

    known: set[int] = set()

    @callback
    def _add_new_accounts() -> None:
        existing = (coordinator.data or {}).get("account_ids") or []
        if existing:
            # A már nem létező számlák szenzorai ne maradjanak „nem elérhető” állapotban.
            keep = {f"account_{i}" for i in existing}
            _remove_entities(hass, entry, lambda key: key.startswith("account_") and key not in keep)
            known.intersection_update(existing)  # mentésből visszahozott számla szenzora újra létrejöhet
        new = [
            AccountSensor(coordinator, entry, currency, account)
            for account in (coordinator.data or {}).get("accounts", [])
            if account["id"] not in known
        ]
        known.update(sensor.account_id for sensor in new)
        if new:
            async_add_entities(new)

    _add_new_accounts()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_accounts))


SUMMARY_KEYS = frozenset({"total", "total_all", "net_worth", "month_expense", "month_income"})


@callback
def _remove_entities(hass: HomeAssistant, entry: ConfigEntry, unwanted: Callable[[str], bool]) -> None:
    """A feltételnek megfelelő saját entitások törlése a nyilvántartásból (a kulcs: az egyedi azonosító vége)."""
    registry, prefix = er.async_get(hass), f"{entry.entry_id}_"
    for item in er.async_entries_for_config_entry(registry, entry.entry_id):
        if item.unique_id.startswith(prefix) and unwanted(item.unique_id.removeprefix(prefix)):
            registry.async_remove(item.entity_id)


class _Base(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    # A tételes listák nem kerülnek az előzmények közé.
    _unrecorded_attributes = frozenset({"items", "rezsikoveto", "expected_over"})

    def __init__(self, coordinator: DataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Pénzügyek",
            entry_type=DeviceEntryType.SERVICE,
            sw_version=VERSION,
        )


class SummarySensor(_Base):
    """Összesítő érték (összes egyenleg, havi kiadás, havi bevétel)."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_state_class = SensorStateClass.TOTAL

    def __init__(self, coordinator, entry, currency: str, key: str, name: str, icon: str) -> None:
        super().__init__(coordinator, entry)
        self._key = key
        self._attr_name = name
        self._attr_icon = icon
        self._attr_native_unit_of_measurement = currency
        self._attr_unique_id = f"{entry.entry_id}_{key}"

    @property
    def native_value(self) -> float | None:
        return (self.coordinator.data or {}).get(self._key)


class AccountSensor(_Base):
    """Egy számla aktuális egyenlege – csak a ténylegesen kifizetett tételekből."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:wallet"

    def __init__(self, coordinator, entry, currency: str, account: dict[str, Any]) -> None:
        super().__init__(coordinator, entry)
        self.account_id: int = account["id"]
        self._attr_name = account["name"]
        self._attr_native_unit_of_measurement = account.get("currency") or currency
        self._attr_unique_id = f"{entry.entry_id}_account_{account['id']}"

    def _account(self) -> dict[str, Any] | None:
        for account in (self.coordinator.data or {}).get("accounts", []):
            if account["id"] == self.account_id:
                return account
        return None

    @property
    def available(self) -> bool:
        return super().available and self._account() is not None

    @property
    def native_value(self) -> float | None:
        account = self._account()
        return account["balance"] if account else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        account = self._account()
        return {"account_type": account["type"]} if account else None


class BudgetSensor(_Base):
    """A túllépett havi költségkeretek száma."""

    _attr_name = "Túllépett keretek"
    _attr_icon = "mdi:chart-donut"

    def __init__(self, coordinator, entry, details: bool = True) -> None:
        super().__init__(coordinator, entry)
        self._details = details
        self._attr_unique_id = f"{entry.entry_id}_budgets_over"

    def _budgets(self) -> list[dict[str, Any]]:
        return (self.coordinator.data or {}).get("budgets", [])

    @property
    def native_value(self) -> int:
        return sum(1 for b in self._budgets() if b["status"] == "over")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self._details:
            return {}
        return {
            "expected_over": [b["name"] for b in self._budgets() if b["status"] == "warn"],
            "items": [
                {k: b[k] for k in ("name", "amount", "spent", "projected", "status")}
                for b in self._budgets()
            ],
        }


class DueSensor(_Base):
    """A teendők száma: megerősítésre váró ütemezett tételek és a Rezsikövető esedékes vagy könyvelendő számlái."""

    _attr_name = "Esedékes tételek"
    _attr_icon = "mdi:calendar-alert"

    def __init__(self, coordinator, entry, details: bool = True) -> None:
        super().__init__(coordinator, entry)
        self._details = details
        self._attr_unique_id = f"{entry.entry_id}_due"

    @property
    def native_value(self) -> int | None:
        return (self.coordinator.data or {}).get("due_count")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self._details:
            return {}
        data = self.coordinator.data or {}
        return {"items": data.get("due", []), "rezsikoveto": data.get("ext_due", [])}
