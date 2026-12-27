"""Govee H5086 Live Power: a read-only power monitor over Bluetooth."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant

from .client import PlugClient
from .const import CONF_INTERVAL, DEFAULT_INTERVAL

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]

type PlugConfigEntry = ConfigEntry[PlugClient]


async def async_setup_entry(hass: HomeAssistant, entry: PlugConfigEntry) -> bool:
    """Start reading one plug."""
    client = PlugClient(
        hass,
        entry.data[CONF_ADDRESS],
        entry.title,
        entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL),
    )
    entry.runtime_data = client
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    client.start()
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PlugConfigEntry) -> bool:
    """Stop reading and release the Bluetooth connection."""
    await entry.runtime_data.stop()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: PlugConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
