"""Tests for the entities."""

import io
import json
from pathlib import Path
from unittest.mock import patch
import zipfile

from aiohttp import ClientConnectionError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.pihole_v6.models.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .conftest import RESPONSES, ZIP_URL, session

TRANSLATIONS = Path(__file__).parent.parent / "custom_components/pihole_v6/translations"
SWITCH = {"entity_id": "switch.pihole_pi_hole"}
UPDATE = {"entity_id": "update.pihole_pi_hole_v6"}


async def test_states(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    """Test the states directly after setup."""
    states = {state.entity_id: state.state for state in hass.states.async_all()}
    assert states["switch.pihole_pi_hole"] == "on"
    assert states["sensor.pihole_pi_hole_blocking"] == "on"
    assert states["sensor.pihole_active_clients_last_24_hours"] == "3"
    assert states["sensor.pihole_total_clients"] == "5"
    assert states["sensor.pihole_total_queries_made"] == "200"
    assert states["sensor.pihole_blocked_queries"] == "1"
    assert states["sensor.pihole_percentage_of_queries_blocked"] == "12.5"
    assert states["sensor.pihole_number_of_queries_forwarded"] == "1"
    assert states["sensor.pihole_number_of_domains_blocked_by_gravity"] == "1000"
    # 6.10 is newer than 6.9
    assert states["update.pihole_update_available_core"] == "off"
    assert states["update.pihole_update_available_web"] == "on"
    assert states["update.pihole_update_available_ftl"] == "unknown"
    assert states["update.pihole_pi_hole_v6"] == "on"

    url = hass.states.get("update.pihole_update_available_core").attributes[
        "release_url"
    ]
    assert url == "https://github.com/pi-hole/pi-hole/releases/tag/v6.10.0"
    url = hass.states.get("update.pihole_update_available_web").attributes["release_url"]
    assert url == "https://github.com/pi-hole/web/releases/tag/v6.2.0"


async def test_unique_ids(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    """Test that the unique ids are kept, otherwise users get new entities."""
    entities = er.async_entries_for_config_entry(er.async_get(hass), loaded.entry_id)
    assert {
        (entity.domain, entity.unique_id.removeprefix(f"{loaded.entry_id}/"))
        for entity in entities
    } == {
        ("switch", "pi_hole_switch"),
        *(
            ("sensor", key)
            for key in (
                "hole_blocking",
                "core",
                "web",
                "ftl",
                "active_clients",
                "total_clients",
                "total_queries",
                "blocked_queries",
                "blocked_percentage",
                "forwarded_queries",
                "gravity_statistics",
            )
        ),
        ("update", "core_update_available"),
        ("update", "ftl_update_available"),
        ("update", "web_update_available"),
        ("update", "erikkamph/pihole_ci_v6"),
        *(
            ("button", key)
            for key in ("flush_arp", "flush_logs", "update_gravity", "restart_dns")
        ),
    }
    assert {e.unique_id.split("/")[1] for e in entities if e.disabled_by} == {
        "core",
        "web",
        "ftl",
    }


async def test_version_sensor(
    hass: HomeAssistant, entry: MockConfigEntry, pihole
) -> None:
    """Test a version sensor that the user has enabled."""
    entity = er.async_get(hass).async_get_or_create(
        "sensor", DOMAIN, f"{entry.entry_id}/core", config_entry=entry
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(entity.entity_id).state == "v6.10.0"


@pytest.mark.parametrize(
    "language", sorted(path.stem for path in TRANSLATIONS.glob("*.json"))
)
async def test_translations(
    hass: HomeAssistant, entry: MockConfigEntry, pihole, language: str
) -> None:
    """Test that the keys match the code and that the names are used."""
    hass.config.language = language
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    names = json.loads((TRANSLATIONS / f"{language}.json").read_text("utf-8"))["entity"]
    used: dict[str, set[str]] = {}
    for entity in er.async_entries_for_config_entry(
        er.async_get(hass), entry.entry_id
    ):
        assert entity.has_entity_name
        used.setdefault(entity.domain, set()).add(entity.translation_key)
        if state := hass.states.get(entity.entity_id):
            name = names[entity.domain][entity.translation_key]["name"]
            assert state.name == f"pihole {name}"
    assert used == {domain: set(keys) for domain, keys in names.items()}


@pytest.mark.parametrize(
    ("domain", "service", "data", "expected"),
    [
        ("switch", "turn_on", {}, {"blocking": True, "timer": None}),
        ("switch", "turn_off", {}, {"blocking": False, "timer": 300}),
        (DOMAIN, "disable", {"duration": "00:00:15"}, {"blocking": False, "timer": 15}),
    ],
)
async def test_switch(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    aioclient_mock,
    domain,
    service,
    data,
    expected,
) -> None:
    """Test the actions of the switch."""
    await hass.services.async_call(domain, service, {**SWITCH, **data}, blocking=True)
    calls = [call for call in aioclient_mock.mock_calls if call[0].lower() == "post"]
    assert calls[-1][2] == expected


async def test_button_with_expired_session(
    hass: HomeAssistant, loaded: MockConfigEntry, pihole, aioclient_mock
) -> None:
    """Test that a button logs in again if it is needed."""
    pihole(
        auth={"status": 401, "json": session(False, None)},
        login={"json": session(sid="another")},
    )
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.pihole_restart_dns"}, blocking=True
    )
    call = aioclient_mock.mock_calls[-1]
    assert str(call[1]).endswith("/action/restartdns")
    assert call[3]["X-FTL-SID"] == "another"


@pytest.mark.parametrize(
    ("domain", "service", "data"),
    [
        ("switch", "turn_on", SWITCH),
        ("switch", "turn_off", SWITCH),
        (DOMAIN, "disable", {**SWITCH, "duration": "00:00:15"}),
        ("button", "press", {"entity_id": "button.pihole_flush_logs"}),
    ],
)
async def test_actions_raise(
    hass: HomeAssistant, loaded: MockConfigEntry, pihole, domain, service, data
) -> None:
    """Test that the user is told when an action fails."""
    pihole(auth={"exc": ClientConnectionError("down")})
    with pytest.raises(HomeAssistantError) as error:
        await hass.services.async_call(domain, service, data, blocking=True)
    assert error.value.translation_key == "action_failed"


async def test_release_notes(
    hass: HomeAssistant, loaded: MockConfigEntry, hass_ws_client
) -> None:
    """Test the release notes."""
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "update/release_notes", **UPDATE})
    # The format of the result differs between versions of Home Assistant
    assert "Release notes" in str((await client.receive_json())["result"])


def zip_file() -> bytes:
    """Return a release."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as file:
        file.writestr("manifest.json", "new")
    return data.getvalue()


@pytest.mark.parametrize("backup", [True, False])
async def test_install(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    aioclient_mock,
    tmp_path: Path,
    backup: bool,
) -> None:
    """Test installing a release of the integration."""
    installed = tmp_path / "custom_components" / DOMAIN / "manifest.json"
    installed.parent.mkdir(parents=True)
    installed.write_text("old")
    aioclient_mock.get(ZIP_URL, content=zip_file())

    with patch.object(hass.config, "config_dir", str(tmp_path)):
        await hass.services.async_call(
            "update", "install", {**UPDATE, "backup": backup}, blocking=True
        )
    assert installed.read_text() == "new"
    copy = tmp_path / f"{DOMAIN}.bak" / "manifest.json"
    assert copy.exists() is backup
    assert not backup or copy.read_text() == "old"
    assert hass.states.get(UPDATE["entity_id"]).attributes["in_progress"] is False


@pytest.mark.parametrize(
    "download", [{"content": b"not a zip"}, {"exc": ClientConnectionError("down")}]
)
async def test_install_fails(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    aioclient_mock,
    tmp_path: Path,
    download,
) -> None:
    """Test that the installed files are kept if the release can't be used."""
    installed = tmp_path / "custom_components" / DOMAIN / "manifest.json"
    installed.parent.mkdir(parents=True)
    installed.write_text("old")
    aioclient_mock.get(ZIP_URL, **download)

    with (
        patch.object(hass.config, "config_dir", str(tmp_path)),
        pytest.raises(HomeAssistantError),
    ):
        await hass.services.async_call(
            "update", "install", {**UPDATE, "backup": True}, blocking=True
        )
    assert installed.read_text() == "old"
    assert hass.states.get(UPDATE["entity_id"]).attributes["in_progress"] is False


async def test_install_without_file(
    hass: HomeAssistant, entry: MockConfigEntry, pihole
) -> None:
    """Test a release without a file."""
    pihole(release={"json": {**RESPONSES["release"]["json"], "assets": []}})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("update", "install", UPDATE, blocking=True)
