"""Compact elapsed-time labels and subtitle/chapter timestamps.

Standalone on purpose: this file imports only the standard library and nothing else
from ``py_common``, so it can be copied into a skill on its own.

Everything takes and returns seconds, the Python convention (``time.monotonic()`` and
ffprobe both give seconds). Negative and non-finite input raises ``ValueError``.
"""

import math
import re
from typing import Literal

__all__ = ["TimestampStyle", "format_elapsed", "format_timestamp", "parse_timestamp"]

TimestampStyle = Literal["srt", "vtt", "chapter"]

# Float noise guard for the whole-second floor: a sum that should be exactly 61 s but came
# out as 60.9999999 still floors to 61, as the exact value would.
_FLOOR_EPSILON = 1e-6

# Only ASCII digits: `\d` would also accept digits from other scripts.
_WHOLE = re.compile(r"[0-9]+")
_SECONDS = re.compile(r"([0-9]+)(?:[.,]([0-9]+))?")


def _checked(seconds: float) -> float:
    """Return ``seconds`` if it is a finite, non-negative number, otherwise refuse it."""
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError(f"expected a finite number of seconds >= 0, got {seconds!r}")
    return seconds


def format_elapsed(seconds: float) -> str:
    """Return a compact elapsed time: ``"45s"``, ``"12m"``, ``"1h 5m"``, ``"2d"``.

    Mirrors js-common ``formatElapsed``, but takes seconds. The value is floored to whole
    seconds. From an hour on, zero minutes are left out (``"2h"``), and days drop the
    leftover hours, so 2 days 5 hours reads ``"2d"``.
    """
    whole = int(_checked(seconds))
    if whole < 60:
        return f"{whole}s"
    minutes = whole // 60
    if minutes < 60:
        return f"{minutes}m"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours}h {minutes}m" if minutes else f"{hours}h"
    return f"{hours // 24}d"


def format_timestamp(seconds: float, style: TimestampStyle = "srt") -> str:
    """Return ``seconds`` as a timestamp in the given style.

    * ``"srt"``: ``"01:02:03,456"``, rounded to the nearest millisecond.
    * ``"vtt"``: ``"01:02:03.456"``, rounded to the nearest millisecond.
    * ``"chapter"``: ``"02:03"``, or ``"1:02:03"`` from an hour, floored to whole seconds
      as YouTube chapters expect.
    """
    value = _checked(seconds)
    if style == "chapter":
        whole = int(value + _FLOOR_EPSILON)
        hours, rest = divmod(whole, 3600)
        minutes, secs = divmod(rest, 60)
        return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"
    if style not in ("srt", "vtt"):
        raise ValueError(f"unknown style {style!r}: use 'srt', 'vtt' or 'chapter'")
    try:
        total_ms = int(value * 1000 + 0.5)
    except OverflowError:
        raise ValueError(f"too many seconds to format: {seconds!r}") from None
    hours, rest = divmod(total_ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, millis = divmod(rest, 1000)
    separator = "," if style == "srt" else "."
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{separator}{millis:03d}"


def parse_timestamp(text: str) -> float:
    """Return the seconds in ``text``.

    Accepts ``"HH:MM:SS,mmm"``, ``"HH:MM:SS.mmm"``, ``"MM:SS"``, ``"H:MM:SS"`` and
    ``"SS[.fff]"``. A fraction may use ``,`` or ``.``. With colons, every part after the
    first must be below 60. Anything else, including spaces and non-ASCII digits, raises
    ``ValueError``, as does a number too large for a float.
    """
    try:
        return _parse(text)
    except OverflowError:
        raise ValueError(f"timestamp too large: {text[:40]!r}") from None


def _parse(text: str) -> float:
    """Do the work of ``parse_timestamp``; may raise ``OverflowError`` on absurd input."""
    parts = text.split(":")
    if len(parts) > 3:
        raise ValueError(f"not a timestamp: {text!r}")
    *lead, last = parts
    match = _SECONDS.fullmatch(last)
    if match is None or not all(_WHOLE.fullmatch(part) for part in lead):
        raise ValueError(f"not a timestamp: {text!r}")
    whole, fraction = match.groups()
    seconds = int(whole)
    if lead and seconds >= 60:
        raise ValueError(f"seconds out of range in {text!r}")
    total = float(seconds)
    if fraction:
        total += int(fraction) / 10 ** len(fraction)
    scale = 60
    for index, part in enumerate(reversed(lead)):
        value = int(part)
        is_leading = index == len(lead) - 1
        if not is_leading and value >= 60:
            raise ValueError(f"minutes out of range in {text!r}")
        total += value * scale
        scale *= 60
    return total
