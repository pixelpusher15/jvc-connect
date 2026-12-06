"""Exceptions raised by pyjvclink."""

from __future__ import annotations


class JvcError(Exception):
    """Base class for every pyjvclink error."""


class JvcConnectionError(JvcError):
    """The projector can't be reached, or the connection broke."""


class JvcBusyError(JvcConnectionError):
    """The projector answered PJ_NG: another controller holds the connection."""


class JvcAuthError(JvcError):
    """The projector rejected the network password (PJNAK)."""


class JvcTimeoutError(JvcError):
    """The projector didn't answer in time."""


class JvcNoAckError(JvcTimeoutError):
    """No ACK came back.

    The projector ignores commands it doesn't know, and adjustment commands
    while it isn't on.
    """


class JvcNoReplyError(JvcTimeoutError):
    """The projector sent an ACK but no reply.

    On the NZ500 this means the setting doesn't apply in the current mode,
    for example an HDR setting while showing SDR.
    """


class JvcUnsupportedError(JvcError):
    """The command or value isn't supported by this model."""


class JvcPowerStateError(JvcError):
    """The projector's power state doesn't allow the request."""

    def __init__(self, message: str, power: str | None) -> None:
        super().__init__(message)
        self.power = power


class JvcWriteError(JvcError):
    """The projector didn't apply a write: the value read back differs."""

    def __init__(self, message: str, requested: object, actual: object) -> None:
        super().__init__(message)
        self.requested = requested
        self.actual = actual


class JvcProtocolError(JvcError):
    """The projector sent something that doesn't fit the protocol."""
