"""On while the plugged-in device draws more than the set wattage."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import PlugConfigEntry
from .const import CONF_THRESHOLD, DEFAULT_THRESHOLD
from .entity import PlugEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: PlugConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(
        [
            RunningSensor(
                entry.runtime_data,
                entry.title,
                entry.options.get(CONF_THRESHOLD, DEFAULT_THRESHOLD),
            )
        ]
    )


class RunningSensor(PlugEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, client, title: str, threshold: float) -> None:
        super().__init__(client, title, "running")
        self._threshold = threshold

    @property
    def is_on(self) -> bool | None:
        reading = self.client.reading
        return None if reading is None else reading.power >= self._threshold
