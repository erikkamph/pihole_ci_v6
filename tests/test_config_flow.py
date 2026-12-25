"""Tests for the config flow."""

from typing import Any

from aiohttp import ClientConnectionError
import pytest

from custom_components.pihole_v6.models.const import DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import ENTRY_DATA, session

HOST = {k: ENTRY_DATA[k] for k in ("host", "port", "verify_ssl", "location", "scheme")}
DOWN = {"exc": ClientConnectionError("down")}


async def start(hass: HomeAssistant) -> str:
    """Start a flow and enter the name."""
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    result = await flow.async_configure(result["flow_id"], {"name": "pihole"})
    assert result["step_id"] == "host"
    return result["flow_id"]


async def finish(hass: HomeAssistant, flow_id: str) -> None:
    """Enter correct details and check the entry."""
    flow = hass.config_entries.flow
    if flow.async_get(flow_id)["step_id"] == "host":
        result = await flow.async_configure(flow_id, HOST)
        assert result["step_id"] == "api"
    result = await flow.async_configure(flow_id, {"api_key": "secret-key"})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "pihole"
    assert result["data"] == {**ENTRY_DATA, "sid": "new-sid", "csrf": "new-csrf"}


async def test_flow(hass: HomeAssistant, pihole) -> None:
    """Test a flow without errors, and that only one instance is allowed."""
    await finish(hass, await start(hass))

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


@pytest.mark.parametrize(
    "auth",
    [
        DOWN,
        {"exc": TimeoutError()},
        {"text": "<html>", "headers": {"Content-Type": "text/html"}},
    ],
)
async def test_host_errors(hass: HomeAssistant, pihole, auth: dict[str, Any]) -> None:
    """Test that the connection is checked, and that the flow recovers."""
    pihole(auth=auth)
    flow_id = await start(hass)
    result = await hass.config_entries.flow.async_configure(flow_id, HOST)
    assert result["step_id"] == "host"
    assert result["errors"] == {"base": "cannot_connect"}

    pihole()
    await finish(hass, flow_id)


async def test_invalid_url(hass: HomeAssistant, pihole) -> None:
    """Test an address that isn't valid."""
    flow_id = await start(hass)
    result = await hass.config_entries.flow.async_configure(
        flow_id, {**HOST, "host": "not a host"}
    )
    assert result["step_id"] == "host"
    assert result["errors"] == {"base": "invalid_url"}
    await finish(hass, flow_id)


LOGIN_ERRORS = pytest.mark.parametrize(
    ("login", "error"),
    [
        ({"status": 401, "json": session(False, None)}, "invalid_auth"),
        ({"status": 400, "json": {"error": {"key": "bad_request"}}}, "invalid_auth"),
        ({"json": session(False, None)}, "invalid_auth"),
        ({"status": 429, "json": {"error": {"key": "rate"}}}, "cannot_connect"),
        (DOWN, "cannot_connect"),
    ],
)


@LOGIN_ERRORS
async def test_login_errors(
    hass: HomeAssistant, pihole, login: dict[str, Any], error: str
) -> None:
    """Test that the API key is checked, and that the flow recovers."""
    pihole(auth={"status": 401, "json": session(False, None)}, login=login)
    flow_id = await start(hass)
    flow = hass.config_entries.flow
    result = await flow.async_configure(flow_id, HOST)
    assert result["step_id"] == "api"
    result = await flow.async_configure(flow_id, {"api_key": "wrong"})
    assert result["step_id"] == "api"
    assert result["errors"] == {"base": error}

    pihole()
    await finish(hass, flow_id)


@LOGIN_ERRORS
async def test_reauth(
    hass: HomeAssistant, pihole, loaded, login: dict[str, Any], error: str
) -> None:
    """Test entering a new API key."""
    flow = hass.config_entries.flow
    result = await loaded.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    pihole(login=login)
    result = await flow.async_configure(result["flow_id"], {"api_key": "wrong"})
    assert result["errors"] == {"base": error}
    assert loaded.data["api_key"] == "secret-key"

    pihole()
    result = await flow.async_configure(result["flow_id"], {"api_key": "new-key"})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert loaded.data["api_key"] == "new-key"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
