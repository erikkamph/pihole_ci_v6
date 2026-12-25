"""Update entities of the Pi-Hole V6 integration."""

import io
from pathlib import Path
import shutil
from typing import Any
import zipfile

from homeassistant.components.update import (
    UpdateEntity,
    UpdateEntityDescription,
    UpdateEntityFeature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import PiHoleConfigEntry
from .entity import PiHoleEntity
from .exceptions import HoleException
from .models.const import DOMAIN, INTEGRATION_REPOSITORY

PARALLEL_UPDATES = 1

COMPONENT_REPOSITORIES = {"core": "pi-hole", "ftl": "FTL", "web": "web"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PiHoleConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the update entities."""
    coordinator = entry.runtime_data
    entities: list[PiHoleEntity] = [
        PiHoleComponentUpdate(
            coordinator,
            UpdateEntityDescription(
                key=f"{component}_update_available",
                translation_key=f"{component}_update_available",
                icon="mdi:pi-hole",
            ),
        )
        for component in COMPONENT_REPOSITORIES
    ]
    entities.append(
        IntegrationUpdate(
            coordinator,
            UpdateEntityDescription(
                key=INTEGRATION_REPOSITORY,
                translation_key="integration_update_available",
                icon="mdi:pi-hole",
            ),
        )
    )
    async_add_entities(entities)


class IntegrationUpdate(PiHoleEntity, UpdateEntity):
    """Update of this integration."""

    _attr_supported_features = (
        UpdateEntityFeature.RELEASE_NOTES
        | UpdateEntityFeature.INSTALL
        | UpdateEntityFeature.PROGRESS
        | UpdateEntityFeature.BACKUP
    )

    @callback
    def _update_attributes(self) -> None:
        """Update the versions."""
        self._attr_installed_version = self.coordinator.integration_version
        if release := self.coordinator.data.release:
            self._attr_latest_version = release.tag_name
            self._attr_release_url = release.html_url

    async def async_release_notes(self) -> str | None:
        """Return the release notes."""
        release = self.coordinator.data.release
        return release.body if release else None

    async def async_install(
        self, version: str | None, backup: bool, **kwargs: Any
    ) -> None:
        """Install the latest release, it is used after a restart."""
        self._attr_in_progress = True
        self.async_write_ha_state()
        await self._async_run(self._async_update_integration(backup))

    async def _async_update_integration(self, backup: bool) -> None:
        """Download the release and replace the files."""
        release = self.coordinator.data.release
        if release is None or release.zip_url is None:
            raise HoleException("The release has no file to install")

        data = await self.coordinator.device.download(release.zip_url)
        await self.hass.async_add_executor_job(self._replace_files, data, backup)

    def _replace_files(self, data: bytes, backup: bool) -> None:
        """Replace the files of the integration."""
        path = Path(self.hass.config.path("custom_components", DOMAIN))
        # Not in custom_components, Home Assistant would load the backup as well
        backup_path = Path(self.hass.config.path(f"{DOMAIN}.bak"))
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as file:
                if backup:
                    shutil.rmtree(backup_path, ignore_errors=True)
                    shutil.copytree(path, backup_path)
                file.extractall(path)
        except (OSError, zipfile.BadZipFile) as err:
            raise HoleException(f"Could not replace the files: {err}") from err


class PiHoleComponentUpdate(PiHoleEntity, UpdateEntity):
    """Update of a component of Pi-Hole."""

    @callback
    def _update_attributes(self) -> None:
        """Update the versions."""
        component = self.entity_description.key.removesuffix("_update_available")
        versions = self.coordinator.data.versions.component(component)
        installed = self._attr_installed_version = versions.local.version
        latest = self._attr_latest_version = versions.remote.version

        version = installed
        if latest and installed and self.version_is_newer(latest, installed):
            version = latest
        repository = f"https://github.com/pi-hole/{COMPONENT_REPOSITORIES[component]}"
        self._attr_release_url = f"{repository}/releases/tag/{version}"
