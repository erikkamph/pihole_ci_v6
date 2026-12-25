"""Sensor that shows if the blocking is enabled."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import callback

from ...entity import PiHoleEntity

BLOCKING_SENSOR = BinarySensorEntityDescription(
    key="hole_blocking",
    translation_key="hole_blocking",
    icon="mdi:pi-hole",
    device_class=BinarySensorDeviceClass.RUNNING,
    entity_category=EntityCategory.DIAGNOSTIC,
)


class PiHoleBlockingSensor(PiHoleEntity, BinarySensorEntity):
    """Sensor that shows if the blocking is enabled."""

    @callback
    def _update_attributes(self) -> None:
        """Update the state."""
        self._attr_is_on = self.coordinator.data.blocking.is_blocking
