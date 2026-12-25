"""Models for a release on GitHub."""

from pydantic import BaseModel, Field


class Asset(BaseModel):
    """A file of a release."""

    browser_download_url: str


class Release(BaseModel):
    """A release on GitHub."""

    tag_name: str
    html_url: str
    body: str | None = Field(default=None)
    assets: list[Asset] = Field(default_factory=list)

    @property
    def zip_url(self) -> str | None:
        """Return the url of the zip file."""
        return self.assets[0].browser_download_url if self.assets else None
