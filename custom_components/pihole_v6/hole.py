"""Client for the Pi-Hole V6 API."""

import asyncio
from collections.abc import Callable
from http import HTTPStatus
from typing import Any

from aiohttp import ClientError, ClientSession
from pydantic import BaseModel, ValidationError

from .exceptions import HoleAuthException, HoleException
from .models.auth import PiHoleAuth
from .models.config import PiHoleConfig
from .models.const import HEADER_CSRF, HEADER_SID, REQUEST_TIMEOUT
from .models.dns import PiHoleDnsBlocking
from .models.release import Release
from .models.summary import PiHoleSummary
from .models.version import PiHoleVersionInfo


class PiHole:
    """Talk to a Pi-Hole instance."""

    def __init__(
        self,
        client: ClientSession,
        config: PiHoleConfig,
        on_new_session: Callable[[PiHoleConfig], None] | None = None,
    ) -> None:
        """Initialize the client, on_new_session is called after each login."""
        self.client = client
        self.config = config
        self._on_new_session = on_new_session

    async def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json: dict[str, Any] | None = None,
    ) -> tuple[int, Any]:
        """Send a request and return the status with the decoded body."""
        try:
            async with (
                asyncio.timeout(REQUEST_TIMEOUT),
                self.client.request(method, url, headers=headers, json=json) as r,
            ):
                if r.content_type == "application/json":
                    return r.status, await r.json()
                return r.status, await r.text()
        except TimeoutError as err:
            raise HoleException(f"Timeout when connecting to {url}") from err
        except (ClientError, ValueError) as err:
            raise HoleException(f"Error when connecting to {url}: {err}") from err

    async def _call(
        self, method: str, endpoint: str, json: dict[str, Any] | None = None
    ) -> Any:
        """Call an endpoint of the API with the current session."""
        status, body = await self._request(
            method,
            f"{self.config.api_url}{endpoint}",
            headers=self._session_headers,
            json=json,
        )
        if status == HTTPStatus.UNAUTHORIZED:
            raise HoleAuthException("The session is not accepted by Pi-Hole")
        if status >= HTTPStatus.BAD_REQUEST:
            raise HoleException(f"Pi-Hole answered with status {status}: {body}")
        return body

    @staticmethod
    def _parse[_ModelT: BaseModel](model: type[_ModelT], body: Any) -> _ModelT:
        """Validate a response."""
        try:
            return model.model_validate(body)
        except ValidationError as err:
            raise HoleException(f"Unexpected response: {err}") from err

    @property
    def _session_headers(self) -> dict[str, str]:
        """Return the headers of the session, an instance without password has none."""
        headers = {HEADER_SID: self.config.sid, HEADER_CSRF: self.config.csrf}
        return {key: value for key, value in headers.items() if value}

    async def verify_session(self) -> bool:
        """Return if the current session is valid."""
        _, body = await self._request(
            "GET", f"{self.config.api_url}auth", headers=self._session_headers
        )
        return self._parse(PiHoleAuth, body).session.valid

    async def update_session(self) -> None:
        """Log in to get a new session."""
        status, body = await self._request(
            "POST", f"{self.config.api_url}auth", json=self.config.auth_data
        )
        # Bad request is the answer when two-factor is enabled and an app password isn't used
        if status in (
            HTTPStatus.BAD_REQUEST,
            HTTPStatus.UNAUTHORIZED,
            HTTPStatus.FORBIDDEN,
        ):
            raise HoleAuthException("The API key is not accepted by Pi-Hole")
        if status != HTTPStatus.OK:
            raise HoleException(f"Pi-Hole answered with status {status}: {body}")

        session = self._parse(PiHoleAuth, body).session
        if not session.valid:
            raise HoleAuthException("The API key is not accepted by Pi-Hole")

        self.config.csrf = session.csrf
        self.config.sid = session.sid
        if self._on_new_session:
            self._on_new_session(self.config)

    async def ensure_session(self) -> None:
        """Log in if the current session has expired."""
        if not await self.verify_session():
            await self.update_session()

    async def get_blocking(self) -> PiHoleDnsBlocking:
        """Return the status of the blocking."""
        return self._parse(PiHoleDnsBlocking, await self._call("GET", "dns/blocking"))

    async def get_versions(self) -> PiHoleVersionInfo:
        """Return installed and latest versions."""
        return self._parse(PiHoleVersionInfo, await self._call("GET", "info/version"))

    async def get_statistics(self) -> PiHoleSummary:
        """Return the statistics."""
        return self._parse(PiHoleSummary, await self._call("GET", "stats/summary"))

    async def get_latest_release(self, repository: str) -> Release:
        """Return the latest release of a repository on GitHub."""
        status, body = await self._request(
            "GET", f"https://api.github.com/repos/{repository}/releases/latest"
        )
        if status != HTTPStatus.OK:
            raise HoleException(f"GitHub answered with status {status}")
        return self._parse(Release, body)

    async def download(self, url: str) -> bytes:
        """Download a file."""
        try:
            async with self.client.get(url, raise_for_status=True) as r:
                return await r.read()
        except (ClientError, TimeoutError) as err:
            raise HoleException(f"Error when downloading {url}: {err}") from err

    async def toggle(self, blocking: bool = True, timer: float | None = None) -> None:
        """Enable or disable the blocking, the timer is in seconds."""
        await self.ensure_session()
        await self._call("POST", "dns/blocking", {"blocking": blocking, "timer": timer})

    async def run_action(self, action_endpoint: str) -> None:
        """Run an action."""
        await self.ensure_session()
        await self._call("POST", action_endpoint)
