"""Sensors that show the installed versions."""

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import callback

from ...entity import PiHoleEntity

# Disabled by default, the update entities show the same versions
VERSION_SENSORS = tuple(
    SensorEntityDescription(
        key=component,
        translation_key=component,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    )
    for component in ("core", "web", "ftl")
)


class PiHoleVersionSensor(PiHoleEntity, SensorEntity):
    """Sensor that shows the installed version of a component."""

    @callback
    def _update_attributes(self) -> None:
        """Update the version."""
        versions = self.coordinator.data.versions
        self._attr_native_value = versions.component(
            self.entity_description.key
        ).local.version
