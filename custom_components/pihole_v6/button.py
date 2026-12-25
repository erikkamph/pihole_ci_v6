"""Buttons that run actions on Pi-Hole."""

from dataclasses import dataclass

from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PiHoleConfigEntry
from .entity import PiHoleEntity

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class PiHoleButtonEntityDescription(ButtonEntityDescription):
    """Describes a button."""

    endpoint: str
    device_class: ButtonDeviceClass | None = ButtonDeviceClass.UPDATE
    entity_category: EntityCategory | None = EntityCategory.CONFIG
    icon: str | None = "mdi:gesture-tap-button"


BUTTONS = (
    PiHoleButtonEntityDescription(
        key="flush_arp", translation_key="flush_arp", endpoint="action/flush/arp"
    ),
    PiHoleButtonEntityDescription(
        key="flush_logs", translation_key="flush_logs", endpoint="action/flush/logs"
    ),
    PiHoleButtonEntityDescription(
        key="update_gravity",
        translation_key="update_gravity",
        endpoint="action/gravity",
    ),
    PiHoleButtonEntityDescription(
        key="restart_dns", translation_key="restart_dns", endpoint="action/restartdns"
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PiHoleConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the buttons."""
    async_add_entities(
        ActionButton(entry.runtime_data, description) for description in BUTTONS
    )


class ActionButton(PiHoleEntity, ButtonEntity):
    """Button that runs an action on Pi-Hole."""

    entity_description: PiHoleButtonEntityDescription

    async def async_press(self) -> None:
        """Run the action."""
        await self._async_run(
            self.coordinator.device.run_action(self.entity_description.endpoint)
        )
