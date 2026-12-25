"""Diagnostics of the Pi-Hole V6 integration."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant

from .coordinator import PiHoleConfigEntry
from .models.const import CONF_CSRF, CONF_SID

TO_REDACT = [CONF_SID, CONF_CSRF, CONF_API_KEY]


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PiHoleConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    data = entry.runtime_data.data
    return {
        "entry_data": async_redact_data(entry.data, TO_REDACT),
        "data": {
            "blocking": data.blocking.model_dump(mode="json"),
            "versions": data.versions.model_dump(mode="json"),
            "statistics": data.statistics.model_dump(mode="json"),
            "release": data.release.model_dump(mode="json") if data.release else None,
        },
    }
