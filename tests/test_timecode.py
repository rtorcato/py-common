"""Tests for ``py_common.timecode``. No test touches the network or the clock."""

import ast
import math
import sys
from pathlib import Path

import pytest

from py_common import timecode
from py_common.timecode import TimestampStyle, format_elapsed, format_timestamp, parse_timestamp

# Golden tables. They hold what the existing hand-rolled ``stamp`` functions return, copied
# here as literals so py-common imports nothing from those repos:
#   SUBTITLES: sound-ai skills/transcribe/scripts/transcribe.py ``stamp(ms, sep)`` and
#              video-ai skills/video-basic/scripts/subs.py ``stamp(ms, sep)``
#              (input in milliseconds; ``,`` for SRT, ``.`` for VTT).
#   CHAPTERS:  video-ai skills/video-basic/scripts/publish.py ``stamp(seconds)``.
# Adopting py-common's helpers must not change a single subtitle or chapter line.
GOLDEN_SUBTITLES = [
    (0, "00:00:00,000", "00:00:00.000"),
    (1, "00:00:00,001", "00:00:00.001"),
    (999, "00:00:00,999", "00:00:00.999"),
    (1000, "00:00:01,000", "00:00:01.000"),
    (1500, "00:00:01,500", "00:00:01.500"),
    (59999, "00:00:59,999", "00:00:59.999"),
    (60000, "00:01:00,000", "00:01:00.000"),
    (61001, "00:01:01,001", "00:01:01.001"),
    (599999, "00:09:59,999", "00:09:59.999"),
    (3599999, "00:59:59,999", "00:59:59.999"),
    (3600000, "01:00:00,000", "01:00:00.000"),
    (3661500, "01:01:01,500", "01:01:01.500"),
    (36000000, "10:00:00,000", "10:00:00.000"),
    (86399999, "23:59:59,999", "23:59:59.999"),
    (90061001, "25:01:01,001", "25:01:01.001"),
    (360000000, "100:00:00,000", "100:00:00.000"),
]
GOLDEN_CHAPTERS = [
    (0, "00:00"),
    (0.4, "00:00"),
    (1, "00:01"),
    (59, "00:59"),
    (59.9, "00:59"),
    (60, "01:00"),
    (61.5, "01:01"),
    (599, "09:59"),
    (3599, "59:59"),
    (3599.99, "59:59"),
    (3600, "1:00:00"),
    (3661, "1:01:01"),
    (7325.7, "2:02:05"),
    (86399, "23:59:59"),
]


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [
        (0, "0s"),
        (45, "45s"),
        (59, "59s"),
        (59.9, "59s"),
        (60, "1m"),
        (719, "11m"),
        (720, "12m"),
        (3599, "59m"),
        (3600, "1h"),
        (3660, "1h 1m"),
        (3900, "1h 5m"),
        (7200, "2h"),
        (86399, "23h 59m"),
        (86400, "1d"),
        (90061, "1d"),
        (172800, "2d"),
        (2 * 86400 + 5 * 3600, "2d"),
    ],
)
def test_format_elapsed(seconds: float, expected: str) -> None:
    assert format_elapsed(seconds) == expected


@pytest.mark.parametrize(
    ("seconds", "style", "expected"),
    [
        (0, "srt", "00:00:00,000"),
        (3661.5, "srt", "01:01:01,500"),
        (3661.5, "vtt", "01:01:01.500"),
        (59.9, "chapter", "00:59"),
        (3600, "chapter", "1:00:00"),
        (1.0005, "srt", "00:00:01,001"),
        (1.0004, "srt", "00:00:01,000"),
        (59.9996, "srt", "00:01:00,000"),
        (59.9996, "vtt", "00:01:00.000"),
    ],
)
def test_format_timestamp_examples(seconds: float, style: TimestampStyle, expected: str) -> None:
    assert format_timestamp(seconds, style) == expected


def test_format_timestamp_defaults_to_srt() -> None:
    assert format_timestamp(1.5) == "00:00:01,500"


@pytest.mark.parametrize(("ms", "srt", "vtt"), GOLDEN_SUBTITLES)
def test_matches_the_existing_subtitle_stamps(ms: int, srt: str, vtt: str) -> None:
    assert format_timestamp(ms / 1000, "srt") == srt
    assert format_timestamp(ms / 1000, "vtt") == vtt


@pytest.mark.parametrize(("seconds", "expected"), GOLDEN_CHAPTERS)
def test_matches_the_existing_chapter_stamp(seconds: float, expected: str) -> None:
    assert format_timestamp(seconds, "chapter") == expected


def test_chapter_floor_survives_float_noise() -> None:
    assert format_timestamp(0.1 + 0.2 + 60.7 - 0.7 - 0.3, "chapter") == "01:00"
    assert format_timestamp(61 - 1e-9, "chapter") == "01:01"


@pytest.mark.parametrize(
    "text",
    ["01:01:01,500", "01:01:01.500", "02:03", "1:02:03", "45", "45.5", "0", "00:00:00,000"],
)
def test_parse_accepts_every_documented_form(text: str) -> None:
    assert parse_timestamp(text) >= 0


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("01:01:01,500", 3661.5),
        ("01:01:01.500", 3661.5),
        ("02:03", 123.0),
        ("1:02:03", 3723.0),
        ("45", 45.0),
        ("45.25", 45.25),
        ("45,25", 45.25),
        ("0:00:00.001", 0.001),
        ("100:00:00,000", 360000.0),
        ("90", 90.0),
    ],
)
def test_parse_values(text: str, expected: float) -> None:
    assert parse_timestamp(text) == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize("style", ["srt", "vtt"])
def test_round_trip_is_within_a_millisecond(style: TimestampStyle) -> None:
    values = [i * 0.0137 for i in range(0, 4000)] + [3599.9996, 3600, 86399.999, 123456.789]
    for value in values:
        assert abs(parse_timestamp(format_timestamp(value, style)) - value) <= 0.001


def test_round_trip_for_chapters_is_within_a_second() -> None:
    for value in [0, 0.5, 59.9, 60, 3599.5, 3600, 7325.7]:
        assert 0 <= value - parse_timestamp(format_timestamp(value, "chapter")) < 1


@pytest.mark.parametrize("function", [format_elapsed, format_timestamp])
@pytest.mark.parametrize("bad", [-1, -0.001, -1e-9, math.inf, -math.inf, math.nan])
def test_bad_numbers_raise(function: object, bad: float) -> None:
    assert callable(function)
    with pytest.raises(ValueError, match="seconds"):
        function(bad)


def test_unknown_style_raises() -> None:
    with pytest.raises(ValueError, match="style"):
        format_timestamp(1, "ass")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "text",
    [
        "",
        " ",
        "1:2:3:4",
        "aa:bb",
        "1:",
        ":5",
        "::",
        "1::2",
        "-5",
        "-0:05",
        "+5",
        "1e3",
        "1.2.3",
        "1,2,3",
        ".5",
        "5.",
        " 1:02",
        "1:02 ",
        "1:02\n",
        "0:75",
        "1:60:00",
        "1:00:60",
        "١٢",  # Arabic-Indic digits
        "1:０５",  # fullwidth digits
        "nan",
        "inf",
    ],
)
def test_parse_rejects_malformed_text(text: str) -> None:
    with pytest.raises(ValueError, match="timestamp|out of range"):
        parse_timestamp(text)


def test_timecode_imports_only_the_standard_library() -> None:
    source = Path(timecode.__file__).read_text(encoding="utf-8")
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports would break vendoring"
            imported.add((node.module or "").split(".")[0])
    assert imported
    assert imported <= set(sys.stdlib_module_names)
    assert "py_common" not in imported


@pytest.mark.parametrize(
    "text",
    [
        "1" * 400,
        "1" * 400 + ".5",
        "1" * 400 + ":00",
        "9" * 309,
        "9" * 309 + ":00:00",
    ],
)
def test_parse_rejects_numbers_too_large_for_a_float(text: str) -> None:
    with pytest.raises(ValueError, match="too large"):
        parse_timestamp(text)


def test_parse_keeps_the_largest_ordinary_values() -> None:
    assert parse_timestamp("9" * 15) == 999_999_999_999_999.0
    assert parse_timestamp("0." + "1" * 400) == pytest.approx(0.1111111111111111)


@pytest.mark.parametrize("style", ["srt", "vtt"])
def test_format_rejects_seconds_too_large_for_a_float_of_milliseconds(
    style: TimestampStyle,
) -> None:
    with pytest.raises(ValueError, match="too many seconds"):
        format_timestamp(1e308, style)
