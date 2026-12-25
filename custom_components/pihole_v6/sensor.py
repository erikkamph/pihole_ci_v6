"""Sensors of the Pi-Hole V6 integration."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PiHoleConfigEntry
from .entity import PiHoleEntity
from .models.sensors.blocking import BLOCKING_SENSOR, PiHoleBlockingSensor
from .models.sensors.statistic import STATISTIC_SENSORS, PiHoleStatisticSensor
from .models.sensors.version import VERSION_SENSORS, PiHoleVersionSensor

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PiHoleConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    entities: list[PiHoleEntity] = [PiHoleBlockingSensor(coordinator, BLOCKING_SENSOR)]
    entities.extend(
        PiHoleVersionSensor(coordinator, description) for description in VERSION_SENSORS
    )
    entities.extend(
        PiHoleStatisticSensor(coordinator, description)
        for description in STATISTIC_SENSORS
    )
    async_add_entities(entities)
