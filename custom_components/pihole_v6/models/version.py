"""Models for the versions."""

from pydantic import BaseModel, Field, field_validator


class Local(BaseModel):
    """Installed version."""

    branch: str | None = Field(default=None)
    version: str | None = Field(default=None)
    hash: str | None = Field(default=None)


class Remote(BaseModel):
    """Latest version."""

    version: str | None = Field(default=None)
    hash: str | None = Field(default=None)


class BaseVersionInfo(BaseModel):
    """Versions of a component."""

    local: Local = Field(default_factory=Local)
    remote: Remote = Field(default_factory=Remote)

    @field_validator("local", "remote", mode="before")
    @classmethod
    def empty_if_missing(cls, value: object) -> object:
        """Use an empty version when Pi-Hole doesn't know it."""
        return {} if value is None else value


class Version(BaseModel):
    """Versions of all components."""

    core: BaseVersionInfo = Field(default_factory=BaseVersionInfo)
    web: BaseVersionInfo = Field(default_factory=BaseVersionInfo)
    ftl: BaseVersionInfo = Field(default_factory=BaseVersionInfo)

    @field_validator("core", "web", "ftl", mode="before")
    @classmethod
    def empty_if_missing(cls, value: object) -> object:
        """Use empty versions when Pi-Hole doesn't know them."""
        return {} if value is None else value


class PiHoleVersionInfo(BaseModel):
    """Response with the versions."""

    version: Version = Field(default_factory=Version)
    took: float | None = Field(default=None)

    def component(self, name: str) -> BaseVersionInfo:
        """Return the versions of a component."""
        return {
            "core": self.version.core,
            "web": self.version.web,
            "ftl": self.version.ftl,
        }[name]
