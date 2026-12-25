"""Models for the authentication."""

from pydantic import BaseModel, Field


class PiHoleSession(BaseModel):
    """A session on Pi-Hole."""

    valid: bool = Field(default=False)
    totp: bool = Field(default=False)
    sid: str | None = Field(default=None)
    csrf: str | None = Field(default=None)
    validity: int = Field(default=0)
    message: str | None = Field(default=None)


class PiHoleAuth(BaseModel):
    """Response of the authentication."""

    session: PiHoleSession
    took: float = Field(default=0)
