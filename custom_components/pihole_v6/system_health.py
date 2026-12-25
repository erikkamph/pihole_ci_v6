"""System health of the Pi-Hole V6 integration."""

from typing import Any

from homeassistant.components import system_health
from homeassistant.core import HomeAssistant, callback

from .coordinator import PiHoleConfigEntry
from .models.const import DOMAIN


@callback
def async_register(
    hass: HomeAssistant, register: system_health.SystemHealthRegistration
) -> None:
    """Register the system health callback."""
    register.async_register_info(system_health_info)


async def system_health_info(hass: HomeAssistant) -> dict[str, Any]:
    """Return the info that is shown in system health."""
    entries: list[PiHoleConfigEntry] = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        return {}
    device = entries[0].runtime_data.device
    return {
        "can_reach_server": system_health.async_check_can_reach_url(
            hass, device.config.api_url
        )
    }
