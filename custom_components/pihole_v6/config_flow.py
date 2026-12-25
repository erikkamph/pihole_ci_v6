"""Config flow of the Pi-Hole V6 integration."""

from collections.abc import Mapping
import logging
from typing import Any

from pydantic import ValidationError
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import (
    CONF_API_KEY,
    CONF_HOST,
    CONF_LOCATION,
    CONF_NAME,
    CONF_PORT,
    CONF_VERIFY_SSL,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .exceptions import HoleAuthException, HoleException
from .hole import PiHole
from .models.config import PiHoleConfig
from .models.const import (
    CONF_SCHEMA,
    DEFAULT_API_KEY,
    DEFAULT_HOST,
    DEFAULT_LOCATION,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

USER_SCHEMA = vol.Schema({vol.Optional(CONF_NAME, default=DEFAULT_NAME): str})
HOST_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
        vol.Required(CONF_SCHEMA, default="http"): vol.In(["http", "https"]),
        vol.Required(CONF_LOCATION, default=DEFAULT_LOCATION): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
        vol.Required(CONF_VERIFY_SSL, default=DEFAULT_VERIFY_SSL): bool,
    }
)
API_SCHEMA = vol.Schema({vol.Required(CONF_API_KEY, default=DEFAULT_API_KEY): str})


class HoleV6ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Pi-Hole."""

    VERSION = 1
    MINOR_VERSION = 0

    def __init__(self) -> None:
        """Initialize the flow."""
        self._config: dict[str, Any] = {}

    def _device(self, data: Mapping[str, Any]) -> PiHole:
        """Return a client, raises ValidationError if the data isn't valid."""
        config = PiHoleConfig.model_validate(dict(data))
        return PiHole(async_get_clientsession(self.hass, config.verify), config)

    async def _async_check_host(self, data: Mapping[str, Any]) -> dict[str, str]:
        """Return errors if Pi-Hole doesn't answer at the address."""
        try:
            await self._device(data).verify_session()
        except ValidationError:
            return {"base": "invalid_url"}
        except HoleException as err:
            _LOGGER.debug("Could not connect: %s", err)
            return {"base": "cannot_connect"}
        return {}

    async def _async_login(
        self, data: Mapping[str, Any]
    ) -> tuple[dict[str, Any], dict[str, str]]:
        """Return the data with a session, or errors if it wasn't possible to log in."""
        device = self._device(data)
        try:
            await device.update_session()
        except HoleAuthException:
            return {}, {"base": "invalid_auth"}
        except HoleException as err:
            _LOGGER.debug("Could not connect: %s", err)
            return {}, {"base": "cannot_connect"}
        return device.config.model_dump(by_alias=True), {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the name of the instance."""
        if user_input is not None:
            self._config.update(user_input)
            return await self.async_step_host()

        return self.async_show_form(step_id="user", data_schema=USER_SCHEMA)

    async def async_step_host(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address of the instance."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._config.update(user_input)
            errors = await self._async_check_host({**self._config, CONF_API_KEY: ""})
            if not errors:
                return await self.async_step_api()

        return self.async_show_form(
            step_id="host",
            data_schema=self.add_suggested_values_to_schema(HOST_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_api(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the API key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data, errors = await self._async_login({**self._config, **user_input})
            if not errors:
                return self.async_create_entry(title=data[CONF_NAME], data=data)

        return self.async_show_form(
            step_id="api", data_schema=API_SCHEMA, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle an API key that isn't accepted anymore."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new API key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            entry = self._get_reauth_entry()
            data, errors = await self._async_login({**entry.data, **user_input})
            if not errors:
                return self.async_update_reload_and_abort(entry, data=data)

        return self.async_show_form(
            step_id="reauth_confirm", data_schema=API_SCHEMA, errors=errors
        )
