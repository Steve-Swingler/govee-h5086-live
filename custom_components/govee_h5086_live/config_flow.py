"""Setup and options."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import async_discovered_service_info
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import callback

from .const import (
    CONF_INTERVAL,
    CONF_THRESHOLD,
    DEFAULT_INTERVAL,
    DEFAULT_THRESHOLD,
    DOMAIN,
    NAME_PREFIX,
)


class PlugConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pick a plug that a connectable receiver can hear."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=NAME_PREFIX + address[-5:].replace(":", ""),
                data={CONF_ADDRESS: address},
            )

        configured = self._async_current_ids()
        found = [
            info
            for info in async_discovered_service_info(self.hass, connectable=True)
            if (info.name or "").startswith(NAME_PREFIX)
            and info.address not in configured
        ]
        if not found:
            return self.async_abort(reason="no_devices_found")
        found.sort(key=lambda info: info.rssi, reverse=True)
        choices = {i.address: f"{i.name} (signal {i.rssi} dBm)" for i in found}
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(choices)}),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return PlugOptionsFlow()


class PlugOptionsFlow(OptionsFlow):
    """Tune the running threshold and the read interval."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_THRESHOLD,
                        default=options.get(CONF_THRESHOLD, DEFAULT_THRESHOLD),
                    ): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=1800)),
                    vol.Required(
                        CONF_INTERVAL,
                        default=options.get(CONF_INTERVAL, DEFAULT_INTERVAL),
                    ): vol.All(vol.Coerce(int), vol.Range(min=1, max=8)),
                }
            ),
        )
