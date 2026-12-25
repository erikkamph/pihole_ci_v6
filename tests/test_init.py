"""Tests for setup, unloading and availability."""

from datetime import timedelta
import logging
from typing import Any

from aiohttp import ClientConnectionError
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.pihole_v6.models.const import DOMAIN
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.loader import async_get_integration
from homeassistant.setup import async_setup_component

from .conftest import session

EXPIRED = {"status": 401, "json": session(False, None)}
DOWN = {"exc": ClientConnectionError("down")}


def messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Return what the integration has logged."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.name.startswith(f"custom_components.{DOMAIN}") and record.levelno >= logging.INFO
    ]


async def test_action_is_registered_without_entry(hass: HomeAssistant) -> None:
    """Test that the action exists even if no entry is loaded."""
    assert await async_setup_component(hass, DOMAIN, {})
    assert hass.services.has_service(DOMAIN, "disable")


async def test_reload(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    """Test that a reload keeps the device and unloading works."""
    registry = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(registry, loaded.entry_id)
    assert [device.identifiers for device in devices] == [{(DOMAIN, loaded.entry_id)}]
    assert devices[0].sw_version == "v6.10.0"

    assert await hass.config_entries.async_reload(loaded.entry_id)
    await hass.async_block_till_done()
    after = dr.async_entries_for_config_entry(registry, loaded.entry_id)
    assert [device.id for device in after] == [devices[0].id]

    assert await hass.config_entries.async_unload(loaded.entry_id)
    assert loaded.state is ConfigEntryState.NOT_LOADED


async def test_stale_device(
    hass: HomeAssistant, entry: MockConfigEntry, pihole
) -> None:
    """Test that devices of old versions are removed without losing entities."""
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)
    old = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("old", "device")}
    )
    entity = entity_registry.async_get_or_create(
        "switch",
        DOMAIN,
        f"{entry.entry_id}/pi_hole_switch",
        suggested_object_id="my_switch",
        config_entry=entry,
        device_id=old.id,
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    devices = dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    assert [device.identifiers for device in devices] == [{(DOMAIN, entry.entry_id)}]
    assert hass.states.get(entity.entity_id).state == "on"


async def test_not_available_at_start(
    hass: HomeAssistant, entry: MockConfigEntry, pihole, caplog, freezer
) -> None:
    """Test that Home Assistant tries again, and that only Home Assistant logs it."""
    pihole(auth=DOWN)
    await hass.config_entries.async_setup(entry.entry_id)
    for _ in range(3):
        freezer.tick(timedelta(minutes=10))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    # Home Assistant logs each attempt itself, the integration adds nothing
    assert [text for text in messages(caplog) if "not ready yet" not in text] == []

    pihole()
    freezer.tick(timedelta(minutes=10))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED


async def test_unavailable(
    hass: HomeAssistant, loaded: MockConfigEntry, pihole, caplog
) -> None:
    """Test that entities are unavailable, and that it is logged once."""
    coordinator = loaded.runtime_data
    caplog.clear()
    pihole(auth=DOWN)
    for _ in range(3):
        await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert {state.state for state in hass.states.async_all()} == {"unavailable"}
    assert len(messages(caplog)) == 1

    caplog.clear()
    pihole()
    for _ in range(3):
        await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert "unavailable" not in {state.state for state in hass.states.async_all()}
    assert len(messages(caplog)) == 1


@pytest.mark.parametrize(
    "response",
    [
        {"status": 500, "json": {}},
        {"json": {"unexpected": True}},
    ],
)
async def test_unexpected_response(
    hass: HomeAssistant, loaded: MockConfigEntry, pihole, response
) -> None:
    """Test responses that can't be used."""
    pihole(stats__summary=response)
    await loaded.runtime_data.async_refresh()
    assert not loaded.runtime_data.last_update_success


@pytest.mark.parametrize(
    "responses",
    [
        {"auth": EXPIRED, "login": EXPIRED},
        {"info__version": {"status": 401, "json": {}}},
    ],
)
async def test_reauth_is_started(
    hass: HomeAssistant, loaded: MockConfigEntry, pihole, responses
) -> None:
    """Test that the user is asked for a new API key."""
    pihole(**responses)
    await loaded.runtime_data.async_refresh()
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


async def test_expired_session(
    hass: HomeAssistant, loaded: MockConfigEntry, pihole
) -> None:
    """Test that a new session is stored."""
    pihole(auth=EXPIRED, login={"json": session(sid="another")})
    await loaded.runtime_data.async_refresh()
    assert loaded.runtime_data.last_update_success
    assert loaded.data["sid"] == "another"


@pytest.mark.parametrize("release", [DOWN, {"status": 403, "json": {}}])
async def test_github_not_available(
    hass: HomeAssistant, entry: MockConfigEntry, pihole, release
) -> None:
    """Test that Pi-Hole works without GitHub."""
    pihole(release=release)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("update.pihole_pi_hole_v6").state == "unknown"


async def test_diagnostics(
    hass: HomeAssistant, hass_client: ClientSessionGenerator, loaded: MockConfigEntry
) -> None:
    """Test that diagnostics are available and don't contain secrets."""
    result = await get_diagnostics_for_config_entry(hass, hass_client, loaded)
    assert result["data"]["blocking"]["blocking"] == "enabled"
    assert result["data"]["release"]["tag_name"] == "v99.0.0"
    assert result["entry_data"]["host"] == "pi.hole"
    for secret in ("api_key", "sid", "csrf"):
        assert result["entry_data"].get(secret, "**REDACTED**") == "**REDACTED**"
    assert "secret-key" not in str(result)


async def test_system_health(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client, pihole
) -> None:
    """Test the system health, with and without a loaded entry."""
    assert await async_setup_component(hass, "system_health", {})
    client = await hass_ws_client(hass)

    async def info() -> dict[str, Any]:
        await client.send_json_auto_id({"type": "system_health/info"})
        updates: dict[str, Any] = {}
        while (message := await client.receive_json()).get("event", {}).get(
            "type"
        ) != "finish":
            event = message.get("event", {})
            if event.get("type") == "initial":
                updates = event["data"][DOMAIN]["info"]
            elif event.get("domain") == DOMAIN:
                updates[event["key"]] = event.get("data", event.get("error"))
        return updates

    assert set(await info()) == {"can_reach_server"}
    await hass.config_entries.async_unload(loaded.entry_id)
    assert await info() == {}


async def test_brand(hass: HomeAssistant) -> None:
    """Test that Home Assistant finds the images."""
    assert (await async_get_integration(hass, DOMAIN)).has_branding
