"""Base entity of the Pi-Hole V6 integration."""

from collections.abc import Awaitable

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import PiHoleUpdateCoordinator
from .exceptions import HoleException
from .models.const import DOMAIN


class PiHoleEntity(CoordinatorEntity[PiHoleUpdateCoordinator]):
    """Base for all entities."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: PiHoleUpdateCoordinator, description: EntityDescription
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.entity_description = description
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}/{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Pi-Hole",
            configuration_url=coordinator.device.config.api_url,
            sw_version=coordinator.data.versions.component("core").local.version,
        )
        self._update_attributes()

    @callback
    def _update_attributes(self) -> None:
        """Update the attributes from the data of the coordinator."""

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle new data."""
        self._update_attributes()
        super()._handle_coordinator_update()

    async def _async_run(self, action: Awaitable[None]) -> None:
        """Run an action and tell the user if it fails."""
        try:
            await action
        except HoleException as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="action_failed",
                translation_placeholders={"error": str(err)},
            ) from err
