"""Switch that enables and disables the blocking."""

from datetime import timedelta
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PiHoleConfigEntry
from .entity import PiHoleEntity
from .models.const import DEFAULT_DISABLE_DURATION

PARALLEL_UPDATES = 1

SWITCH = SwitchEntityDescription(
    key="pi_hole_switch",
    translation_key="pi_hole_switch",
    icon="mdi:pi-hole",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PiHoleConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switch."""
    async_add_entities([ToggleHole(entry.runtime_data, SWITCH)])


class ToggleHole(PiHoleEntity, SwitchEntity):
    """Switch that enables and disables the blocking."""

    @callback
    def _update_attributes(self) -> None:
        """Update the state."""
        self._attr_is_on = self.coordinator.data.blocking.is_blocking

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable the blocking."""
        await self._async_run(self.coordinator.device.toggle())
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable the blocking for the default duration."""
        await self.async_disable(DEFAULT_DISABLE_DURATION)

    async def async_disable(self, duration: timedelta) -> None:
        """Disable the blocking for a duration."""
        await self._async_run(
            self.coordinator.device.toggle(
                blocking=False, timer=duration.total_seconds()
            )
        )
        await self.coordinator.async_request_refresh()
