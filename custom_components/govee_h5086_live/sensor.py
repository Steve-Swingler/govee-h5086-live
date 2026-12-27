"""Power sensors.

A reading arrives every couple of seconds. To keep Home Assistant's database
small, a sensor is written at once when its value really moves, and otherwise
at most once a minute.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import time

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import PlugConfigEntry
from .const import STATUSES
from .entity import PlugEntity
from .protocol import PowerReading

HEARTBEAT = 60.0


@dataclass(frozen=True, kw_only=True)
class PlugSensorDescription(SensorEntityDescription):
    value: Callable[[PowerReading], float]
    deadband: float


SENSORS = (
    PlugSensorDescription(
        key="power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda r: r.power,
        deadband=0.5,
    ),
    PlugSensorDescription(
        key="current",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value=lambda r: r.current,
        deadband=0.01,
    ),
    PlugSensorDescription(
        key="voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda r: r.voltage,
        deadband=2.0,
    ),
    PlugSensorDescription(
        key="energy_today",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
        value=lambda r: r.energy_wh,
        deadband=0.1,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: PlugConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    client = entry.runtime_data
    async_add_entities(
        [
            *(PowerSensor(client, entry.title, description) for description in SENSORS),
            StatusSensor(client, entry.title),
        ]
    )


class PowerSensor(PlugEntity, SensorEntity):
    entity_description: PlugSensorDescription

    def __init__(self, client, title: str, description: PlugSensorDescription) -> None:
        super().__init__(client, title, description.key)
        self.entity_description = description
        self._written: float | None = None
        self._written_at = 0.0
        self._written_available: bool | None = None

    @property
    def native_value(self) -> float | None:
        reading = self.client.reading
        return None if reading is None else self.entity_description.value(reading)

    def _updated(self) -> None:
        value, now, available = self.native_value, time.monotonic(), self.available
        if (
            available == self._written_available
            and value is not None
            and self._written is not None
            and round(abs(value - self._written), 3) < self.entity_description.deadband
            and now - self._written_at < HEARTBEAT
        ):
            return
        self._written, self._written_at = value, now
        self._written_available = available
        self.async_write_ha_state()


class StatusSensor(PlugEntity, SensorEntity):
    """What the Bluetooth connection is doing; always available."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_options = STATUSES

    def __init__(self, client, title: str) -> None:
        super().__init__(client, title, "status")

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str:
        return self.client.status
