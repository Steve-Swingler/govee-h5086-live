"""Shared entity base."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from .client import PlugClient


class PlugEntity(Entity):
    """An entity fed by a PlugClient."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, client: PlugClient, title: str, key: str) -> None:
        self.client = client
        self._attr_translation_key = key
        self._attr_unique_id = f"{client.address}_live_{key}"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, client.address)},
            manufacturer="Govee",
            model="H5086",
            name=title,
        )

    @property
    def available(self) -> bool:
        return self.client.available

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.client.add_listener(self._updated))

    def _updated(self) -> None:
        self.async_write_ha_state()
