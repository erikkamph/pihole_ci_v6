"""Coordinator that fetches the data from Pi-Hole."""

from dataclasses import dataclass
from datetime import datetime
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from .exceptions import HoleAuthException, HoleException
from .hole import PiHole
from .models.config import PiHoleConfig
from .models.const import (
    DOMAIN,
    INTEGRATION_REPOSITORY,
    MIN_TIME_BETWEEN_UPDATES,
    TIME_BETWEEN_RELEASE_CHECKS,
)
from .models.dns import PiHoleDnsBlocking
from .models.release import Release
from .models.summary import PiHoleSummary
from .models.version import PiHoleVersionInfo

_LOGGER = logging.getLogger(__name__)

type PiHoleConfigEntry = ConfigEntry[PiHoleUpdateCoordinator]


@dataclass
class PiHoleData:
    """Data fetched by the coordinator."""

    blocking: PiHoleDnsBlocking
    versions: PiHoleVersionInfo
    statistics: PiHoleSummary
    release: Release | None


class PiHoleUpdateCoordinator(DataUpdateCoordinator[PiHoleData]):
    """Fetch the data from Pi-Hole."""

    config_entry: PiHoleConfigEntry
    integration_version: str

    def __init__(self, hass: HomeAssistant, entry: PiHoleConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.data[CONF_NAME],
            update_interval=MIN_TIME_BETWEEN_UPDATES,
        )
        config = PiHoleConfig.model_validate(dict(entry.data))
        self.device = PiHole(
            async_get_clientsession(hass, config.verify), config, self._store_session
        )
        self._release: Release | None = None
        self._next_release_check: datetime = dt_util.utcnow()

    @callback
    def _store_session(self, config: PiHoleConfig) -> None:
        """Store the session so that it is used again after a restart."""
        self.hass.config_entries.async_update_entry(
            self.config_entry, data=config.model_dump(by_alias=True)
        )

    async def _async_setup(self) -> None:
        """Look up the installed version of the integration."""
        integration = await async_get_integration(self.hass, DOMAIN)
        self.integration_version = f"v{integration.version}"

    async def _async_update_data(self) -> PiHoleData:
        """Fetch the data."""
        try:
            await self.device.ensure_session()
            blocking = await self.device.get_blocking()
            versions = await self.device.get_versions()
            statistics = await self.device.get_statistics()
        except HoleAuthException as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except HoleException as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        await self._update_release()
        return PiHoleData(blocking, versions, statistics, self._release)

    async def _update_release(self) -> None:
        """Check for a new release, Pi-Hole still works if GitHub doesn't answer."""
        if dt_util.utcnow() < self._next_release_check:
            return
        self._next_release_check = dt_util.utcnow() + TIME_BETWEEN_RELEASE_CHECKS
        try:
            self._release = await self.device.get_latest_release(INTEGRATION_REPOSITORY)
        except HoleException as err:
            _LOGGER.warning("Could not check GitHub for a new release: %s", err)
