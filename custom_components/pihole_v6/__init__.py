"""The Pi-Hole V6 integration."""

import voluptuous as vol

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service import async_register_platform_entity_service
from homeassistant.helpers.typing import ConfigType

from .coordinator import PiHoleConfigEntry, PiHoleUpdateCoordinator
from .models.const import DOMAIN, SERVICE_DISABLE, SERVICE_DISABLE_ATTR_DURATION

PLATFORMS = [
    Platform.SWITCH,
    Platform.SENSOR,
    Platform.UPDATE,
    Platform.BUTTON,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the service actions."""
    async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_DISABLE,
        entity_domain=Platform.SWITCH,
        schema={
            vol.Required(SERVICE_DISABLE_ATTR_DURATION): vol.All(
                cv.time_period_str, cv.positive_timedelta
            )
        },
        func="async_disable",
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: PiHoleConfigEntry) -> bool:
    """Set up Pi-Hole from a config entry."""
    coordinator = PiHoleUpdateCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    remove_stale_devices(hass, entry)
    return True


@callback
def remove_stale_devices(hass: HomeAssistant, entry: PiHoleConfigEntry) -> None:
    """Remove devices left behind by versions that registered a malformed identifier."""
    device_registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        if (DOMAIN, entry.entry_id) not in device.identifiers:
            device_registry.async_remove_device(device.id)


async def async_unload_entry(hass: HomeAssistant, entry: PiHoleConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
