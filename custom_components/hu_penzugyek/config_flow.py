"""Beállítási folyamat a Pénzügyek integrációhoz."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback

from .const import CONF_ALLOW_NON_ADMIN, CONF_AMOUNT_SENSORS, CONF_CURRENCY, CONF_NOTIFY_SERVICE, DOMAIN

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_NOTIFY_SERVICE, default=""): str,
        vol.Optional(CONF_ALLOW_NON_ADMIN, default=False): bool,
        vol.Optional(CONF_AMOUNT_SENSORS, default=True): bool,
    }
)


class PenzugyekConfigFlow(ConfigFlow, domain=DOMAIN):
    """Egyetlen példány létrehozása."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            currency = user_input[CONF_CURRENCY].strip().upper()
            return self.async_create_entry(title="Pénzügyek", data={CONF_CURRENCY: currency})
        schema = vol.Schema(
            {vol.Required(CONF_CURRENCY, default=self.hass.config.currency or "HUF"): str}
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return PenzugyekOptionsFlow()


class PenzugyekOptionsFlow(OptionsFlow):
    """Értesítés és hozzáférés beállítása."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, self.config_entry.options
            ),
        )
