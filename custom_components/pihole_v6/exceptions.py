"""Exceptions raised by the Pi-Hole client."""


class HoleException(Exception):
    """Raised when there's an error with the pi-hole instance communication."""


class HoleAuthException(HoleException):
    """Raised when pi-hole does not accept the API key."""
