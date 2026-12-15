"""Read a media file's duration, size, frame rate and audio format with ffprobe.

Standalone on purpose: this file imports only the standard library and nothing else
from ``py_common``, so it can be copied into a skill on its own. That is why it runs
``ffprobe`` itself and raises its own :class:`MediaError` instead of reusing
``py_common.proc``; the few lines of duplication are the price of a single-file copy.

``probe(path)`` runs ffprobe. ``parse_probe(text)`` turns ffprobe's JSON into a
:class:`MediaInfo` without running anything, which is how the tests cover odd output with
saved JSON and no ffmpeg installed.

Every field of the result except the two flags is ``None`` when the file does not have it
or ffprobe reports it as unknown (``N/A``, ``0/0``, a missing key).
"""

import json
import math
import os
import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass

__all__ = ["MediaError", "MediaInfo", "parse_probe", "probe"]

_MAX_LINE_CHARS = 300

# Only what is read below, so the output stays small however many streams a file has.
_SHOW_ENTRIES = (
    "stream=codec_type,width,height,avg_frame_rate,r_frame_rate,sample_rate,channels,duration"
    ":stream_disposition=attached_pic"
    ":format=duration"
)


class MediaError(Exception):
    """ffprobe is missing, could not read the file, timed out, or printed something unusable."""


@dataclass(frozen=True, slots=True)
class MediaInfo:
    """What ffprobe found out about a media file.

    The video fields come from the first video stream, ignoring cover art (an
    ``attached_pic`` stream, as in an MP3 with an album picture). The audio fields come from
    the first audio stream.
    """

    duration: float | None
    """Length in seconds. The container's value, or else the longest stream's."""
    has_video: bool
    has_audio: bool
    width: int | None
    height: int | None
    fps: float | None
    """Frames per second: the average rate, or else the base rate. ``None`` for ``0/0``."""
    sample_rate: int | None
    """Samples per second of the audio stream, in Hz."""
    channels: int | None


def probe(path: str | os.PathLike[str], *, timeout: float | None = 60.0) -> MediaInfo:
    """Run ffprobe on the file at ``path`` and return what it found.

    Raises :class:`MediaError` when ffprobe is not on ``PATH``, ``path`` is not a regular
    file, ffprobe fails (the message ends with its last line of stderr) or runs past
    ``timeout`` seconds (``None`` waits forever), or its output cannot be understood.

    Only plain local files are read: ffprobe is limited to the ``file`` protocol, so a
    playlist or other media file cannot make it open URLs or other files, and the path is
    passed as ``file:<path>``, so a name such as ``-x.mp4`` or ``a:b.mp4`` is never taken for
    an option or a protocol.
    """
    target = os.fspath(path)
    if not os.path.isfile(target):
        raise MediaError(f"not a file: {target}")
    tool = shutil.which("ffprobe")
    if tool is None:
        raise MediaError("ffprobe not found on PATH")
    cmd = [
        tool,
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-show_entries",
        _SHOW_ENTRIES,
        "-print_format",
        "json",
        "-i",
        f"file:{target}",
    ]
    try:
        result = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise MediaError(f"ffprobe timed out after {timeout:g}s") from None
    except OSError as exc:
        raise MediaError(f"ffprobe could not be started: {exc.strerror or 'error'}") from None
    if result.returncode != 0:
        line = _last_line(result.stderr)
        raise MediaError(
            f"ffprobe failed: {line}" if line else f"ffprobe failed ({result.returncode})"
        )
    return parse_probe(result.stdout)


def parse_probe(data: str | bytes | Mapping[str, object]) -> MediaInfo:
    """Turn ffprobe's ``-print_format json`` output into a :class:`MediaInfo`.

    ``data`` is the JSON text or the already-parsed object. Anything ffprobe reports as
    unknown becomes ``None``; text that is not ffprobe output, or output with no audio and no
    video stream, raises :class:`MediaError`.
    """
    if isinstance(data, str | bytes):
        try:
            parsed: object = json.loads(data)
        except ValueError:
            raise MediaError("ffprobe printed invalid JSON") from None
    else:
        parsed = data
    if not isinstance(parsed, Mapping):
        raise MediaError("ffprobe printed unexpected JSON")

    raw_streams = parsed.get("streams")
    streams = (
        [s for s in raw_streams if isinstance(s, Mapping)] if isinstance(raw_streams, list) else []
    )
    video = next((s for s in streams if s.get("codec_type") == "video" and not _is_cover(s)), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None and audio is None:
        raise MediaError("no audio or video stream found")

    fmt = parsed.get("format")
    duration = _seconds(fmt.get("duration")) if isinstance(fmt, Mapping) else None
    if duration is None:
        known = [
            d
            for s in (video, audio)
            if s is not None and (d := _seconds(s.get("duration"))) is not None
        ]
        duration = max(known) if known else None

    width = height = fps = None
    if video is not None:
        width = _positive_int(video.get("width"))
        height = _positive_int(video.get("height"))
        fps = _frame_rate(video.get("avg_frame_rate"))
        if fps is None:
            fps = _frame_rate(video.get("r_frame_rate"))
    sample_rate = channels = None
    if audio is not None:
        sample_rate = _positive_int(audio.get("sample_rate"))
        channels = _positive_int(audio.get("channels"))

    return MediaInfo(
        duration=duration,
        has_video=video is not None,
        has_audio=audio is not None,
        width=width,
        height=height,
        fps=fps,
        sample_rate=sample_rate,
        channels=channels,
    )


def _is_cover(stream: Mapping[str, object]) -> bool:
    disposition = stream.get("disposition")
    return isinstance(disposition, Mapping) and disposition.get("attached_pic") == 1


def _seconds(value: object) -> float | None:
    """A finite, non-negative number of seconds, or ``None`` (missing, ``N/A``, junk)."""
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) and number >= 0 else None


def _positive_int(value: object) -> int | None:
    """A whole number above zero from a JSON number or ASCII digits, else ``None``."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and value.isascii() and value.isdigit():
        number = int(value)
        return number if number > 0 else None
    return None


def _frame_rate(value: object) -> float | None:
    """Frames per second from ``"30000/1001"`` or ``"25"``; ``None`` for ``0/0``, ``0/1``, junk."""
    if not isinstance(value, str):
        return None
    top, sep, bottom = value.partition("/")
    numerator = _seconds(top)
    denominator = _seconds(bottom) if sep else 1.0
    if numerator is None or denominator is None or numerator == 0 or denominator == 0:
        return None
    rate = numerator / denominator
    return rate if math.isfinite(rate) else None


def _last_line(text: str) -> str:
    """Return the last non-blank line of ``text``, trimmed, printable and length-limited."""
    for raw in reversed(text.splitlines()):
        line = "".join(ch if ch.isprintable() else " " for ch in raw).strip()
        if line:
            if len(line) > _MAX_LINE_CHARS:
                line = line[: _MAX_LINE_CHARS - 1] + "…"
            return line
    return ""
