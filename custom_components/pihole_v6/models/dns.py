"""Models for the blocking."""

from enum import StrEnum

from pydantic import BaseModel, Field


class BlockingEnum(StrEnum):
    """Status of the blocking."""

    enabled = "enabled"
    disabled = "disabled"
    failed = "failed"
    unknown = "unknown"


class PiHoleDnsBlocking(BaseModel):
    """Response with the status of the blocking."""

    blocking: BlockingEnum
    timer: float | None = Field(default=None)
    took: float

    @property
    def is_blocking(self) -> bool:
        """Return if the blocking is enabled."""
        return self.blocking in (BlockingEnum.enabled, BlockingEnum.failed)
