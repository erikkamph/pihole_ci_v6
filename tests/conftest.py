"""Fixtures with a simulated Pi-Hole."""

from collections.abc import Callable
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.pihole_v6.models import summary
from custom_components.pihole_v6.models.const import DOMAIN
from homeassistant.core import HomeAssistant

API = "http://pi.hole:80/api/"
RELEASE_URL = "https://api.github.com/repos/erikkamph/pihole_ci_v6/releases/latest"
ZIP_URL = "https://github.com/erikkamph/pihole_ci_v6/pihole_v6.zip"
JSON = {"Content-Type": "application/json"}
ENTRY_DATA = {
    "name": "pihole",
    "host": "pi.hole",
    "port": 80,
    "verify_ssl": False,
    "location": "api",
    "scheme": "http",
    "api_key": "secret-key",
}


def session(valid: bool = True, sid: str | None = "new-sid") -> dict[str, Any]:
    """Return the response of the authentication."""
    return {
        "session": {"valid": valid, "sid": sid, "csrf": "new-csrf", "validity": 300},
        "took": 0.1,
    }


def ones(model: type) -> dict[str, int]:
    """Return a value for each field of a model."""
    return dict.fromkeys(model.model_fields, 1)


def component(local: str, remote: str) -> dict[str, Any]:
    """Return the versions of a component."""
    return {
        "local": {"version": local, "branch": "master", "hash": "a"},
        "remote": {"version": remote, "hash": "b"},
    }


RESPONSES: dict[str, dict[str, Any]] = {
    "auth": {"json": session()},
    "login": {"json": session()},
    "dns/blocking": {"json": {"blocking": "enabled", "timer": None, "took": 0.1}},
    "info/version": {
        "json": {
            "version": {
                "core": component("v6.10.0", "v6.9.0"),
                "web": component("v6.1.0", "v6.2.0"),
                "ftl": {"local": None, "remote": None},
                "docker": {"local": "2026.10.0", "remote": "2026.11.0"},
            },
            "took": 0.1,
        }
    },
    "stats/summary": {
        "json": {
            "queries": {
                **ones(summary.Queries),
                "total": 200,
                "percent_blocked": 12.5,
                "types": ones(summary.Types),
                "status": ones(summary.Status),
                "replies": ones(summary.Replies),
            },
            "clients": {"active": 3, "total": 5},
            "gravity": {"domains_being_blocked": 1000, "last_update": 1766620800},
            "took": 0.1,
        }
    },
    "release": {
        "json": {
            "tag_name": "v99.0.0",
            "html_url": "https://github.com/release",
            "body": "Release notes",
            "assets": [{"browser_download_url": ZIP_URL}],
        }
    },
    "action": {"json": {"status": "success"}},
}

type SetResponses = Callable[..., None]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load the integration from this repository."""


@pytest.fixture
def pihole(aioclient_mock: AiohttpClientMocker) -> SetResponses:
    """Simulate Pi-Hole, call the fixture to replace responses."""

    def set_responses(**changes: Any) -> None:
        aioclient_mock.clear_requests()
        responses = {**RESPONSES, **{k.replace("__", "/"): v for k, v in changes.items()}}
        for name, response in responses.items():
            kwargs = {"headers": JSON, **response}
            if name == "login":
                aioclient_mock.post(f"{API}auth", **kwargs)
            elif name == "release":
                aioclient_mock.get(RELEASE_URL, **kwargs)
            elif name == "action":
                for action in ("flush/arp", "flush/logs", "gravity", "restartdns"):
                    aioclient_mock.post(f"{API}action/{action}", **kwargs)
            else:
                aioclient_mock.get(f"{API}{name}", **kwargs)
                if name == "dns/blocking":
                    aioclient_mock.post(f"{API}{name}", **kwargs)

    set_responses()
    return set_responses


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    """Return a config entry."""
    config_entry = MockConfigEntry(domain=DOMAIN, title="pihole", data=dict(ENTRY_DATA))
    config_entry.add_to_hass(hass)
    return config_entry


@pytest.fixture
async def loaded(
    hass: HomeAssistant, entry: MockConfigEntry, pihole: SetResponses
) -> MockConfigEntry:
    """Return a config entry that is set up."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
