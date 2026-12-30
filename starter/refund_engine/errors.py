"""Errors raised by the refund engine."""


class InvalidCancellation(ValueError):
    """The cancellation request itself is wrong (unknown seat, bad mode, ...)."""


class CancellationNotAllowed(Exception):
    """The policy does not allow this cancellation (for example too close to departure)."""
