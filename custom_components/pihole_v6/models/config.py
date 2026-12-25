"""Configuration of a Pi-Hole instance."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from validators import url

from homeassistant.const import (
    CONF_API_KEY,
    CONF_HOST,
    CONF_LOCATION,
    CONF_NAME,
    CONF_PORT,
    CONF_VERIFY_SSL,
)


class PiHoleConfig(BaseModel):
    """Configuration of a Pi-Hole instance."""

    model_config = ConfigDict(populate_by_name=True)

    host: str = Field(alias=CONF_HOST)
    scheme: str = Field(alias="scheme")
    port: int = Field(alias=CONF_PORT)
    verify: bool = Field(default=True, alias=CONF_VERIFY_SSL)
    api_key: str = Field(alias=CONF_API_KEY)
    name: str = Field(default="Pi-Hole", alias=CONF_NAME)
    location: str = Field(alias=CONF_LOCATION)
    sid: str | None = Field(default="", alias="sid")
    csrf: str | None = Field(default="", alias="csrf")

    @property
    def api_url(self) -> str:
        """Return the base url of the API."""
        return f"{self.scheme}://{self.host}:{self.port}/{self.location}/"

    @property
    def auth_data(self) -> dict[str, str]:
        """Return the data used to log in."""
        return {"password": self.api_key}

    @model_validator(mode="after")
    def validate_url(self) -> Self:
        """Check that the parts make up a valid url."""
        if not url(self.api_url, simple_host=True):
            raise ValueError("Schema, host, port and location must make up a valid url")
        return self
