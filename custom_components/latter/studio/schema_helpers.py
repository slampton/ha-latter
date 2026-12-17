"""Shared `probatio` schema primitives for Latter Studio command payload validation."""

from __future__ import annotations

import math
from typing import Any

import probatio as vol


def str_cap(max_len: int) -> Any:
    """Return a string validator capped at `max_len` characters."""
    return vol.All(str, vol.Length(max=max_len))


def non_bool_int(val: Any) -> int:
    """Validate an integer while rejecting booleans (`isinstance(True, int)`)."""
    if isinstance(val, bool) or not isinstance(val, int):
        raise vol.Invalid("Expected an integer")
    return val


def non_bool_number(val: Any) -> int | float:
    """Validate a finite int or float while rejecting booleans, NaN, and Inf."""
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise vol.Invalid("Expected a number")
    if not math.isfinite(float(val)):
        raise vol.Invalid("Expected a finite number")
    return val


def strict_schema(fields: dict[Any, Any]) -> vol.Schema:
    """Build a strict Studio payload schema that rejects unknown keys."""
    return vol.Schema(fields, extra=vol.PREVENT_EXTRA)
