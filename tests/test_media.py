"""Tests for ``py_common.media``.

ffprobe's output is read from saved JSON in ``tests/data`` (captured from real files) and
from small hand-written cases, so nothing here needs ffmpeg. ``probe`` itself runs against a
fake ``ffprobe`` shell script that prints saved JSON and records how it was called.
"""

import json
import os
import stat
from pathlib import Path

import pytest

from py_common.media import MediaError, MediaInfo, parse_probe, probe

DATA = Path(__file__).resolve().parent / "data"


def saved(name: str) -> str:
    return (DATA / name).read_text(encoding="utf-8")


def video_stream(**fields: object) -> dict[str, object]:
    return {
        "codec_type": "video",
        "width": 1920,
        "height": 1080,
        "avg_frame_rate": "25/1",
        **fields,
    }


def audio_stream(**fields: object) -> dict[str, object]:
    return {"codec_type": "audio", "sample_rate": "48000", "channels": 2, **fields}


def parse(streams: list[object], fmt: object = None) -> MediaInfo:
    data: dict[str, object] = {"streams": streams}
    if fmt is not None:
        data["format"] = fmt
    return parse_probe(data)


# --- saved ffprobe output ----------------------------------------------------------------


def test_video_with_audio() -> None:
    info = parse_probe(saved("ffprobe_video.json"))
    assert info == MediaInfo(
        duration=1.001,
        has_video=True,
        has_audio=True,
        width=320,
        height=240,
        fps=pytest.approx(30000 / 1001),  # type: ignore[arg-type]
        sample_rate=44100,
        channels=2,
    )


def test_audio_only() -> None:
    info = parse_probe(saved("ffprobe_audio.json"))
    assert info == MediaInfo(
        duration=1.0,
        has_video=False,
        has_audio=True,
        width=None,
        height=None,
        fps=None,
        sample_rate=22050,
        channels=1,
    )


def test_cover_art_is_not_a_video_stream() -> None:
    info = parse_probe(saved("ffprobe_audio_cover_art.json"))
    assert info.has_video is False
    assert info.width is None
    assert info.fps is None
    assert info.has_audio is True
    assert info.duration == pytest.approx(1.023991)


def test_no_duration_anywhere() -> None:
    # A still image: ffprobe prints an empty "format" object and no stream duration.
    info = parse_probe(saved("ffprobe_image.json"))
    assert info.duration is None
    assert info.has_video is True
    assert (info.width, info.height, info.fps) == (64, 64, 25.0)
    assert (info.sample_rate, info.channels) == (None, None)


def test_accepts_bytes_and_an_already_parsed_object() -> None:
    text = saved("ffprobe_audio.json")
    assert parse_probe(text.encode()) == parse_probe(text) == parse_probe(json.loads(text))


def test_result_is_immutable() -> None:
    info = parse_probe(saved("ffprobe_audio.json"))
    with pytest.raises(AttributeError):
        info.duration = 2.0  # type: ignore[misc]


# --- odd ffprobe output ------------------------------------------------------------------


@pytest.mark.parametrize("duration", ["N/A", "", "abc", "nan", "inf", "-1.5", None, True, [], {}])
def test_unusable_durations_are_none(duration: object) -> None:
    info = parse([audio_stream()], {"duration": duration})
    assert info.duration is None


def test_missing_format_block_gives_none_duration() -> None:
    assert parse([audio_stream()]).duration is None


def test_format_that_is_not_an_object_is_ignored() -> None:
    assert parse([audio_stream()], "oops").duration is None


def test_duration_accepts_strings_and_numbers() -> None:
    assert parse([audio_stream()], {"duration": "12.5"}).duration == 12.5
    assert parse([audio_stream()], {"duration": 7}).duration == 7.0
    assert parse([audio_stream()], {"duration": "0.000000"}).duration == 0.0


def test_duration_falls_back_to_the_longest_stream() -> None:
    info = parse([video_stream(duration="3.0"), audio_stream(duration="4.5")], {"duration": "N/A"})
    assert info.duration == 4.5


def test_container_duration_wins_over_stream_duration() -> None:
    info = parse([audio_stream(duration="99")], {"duration": "5"})
    assert info.duration == 5.0


@pytest.mark.parametrize(
    "rate", ["0/0", "0/1", "30/0", "", "N/A", "a/b", "-25/1", "25/-1", "nan/1", None, 25]
)
def test_unusable_frame_rates_are_none(rate: object) -> None:
    info = parse([video_stream(avg_frame_rate=rate, r_frame_rate=rate)])
    assert info.fps is None


def test_zero_over_zero_average_falls_back_to_the_base_rate() -> None:
    info = parse([video_stream(avg_frame_rate="0/0", r_frame_rate="24000/1001")])
    assert info.fps == pytest.approx(23.976, abs=0.001)


def test_frame_rate_forms() -> None:
    assert parse([video_stream(avg_frame_rate="30000/1001")]).fps == pytest.approx(29.97, abs=0.001)
    assert parse([video_stream(avg_frame_rate="60")]).fps == 60.0
    assert parse([video_stream(avg_frame_rate="12.5/1")]).fps == 12.5


@pytest.mark.parametrize("value", ["N/A", "", "0", 0, -4, "-4", 12.5, "1.5", True, None, "١٢٣", []])
def test_unusable_sizes_and_counts_are_none(value: object) -> None:
    info = parse(
        [video_stream(width=value, height=value), audio_stream(sample_rate=value, channels=value)]
    )
    assert (info.width, info.height, info.sample_rate, info.channels) == (None, None, None, None)


def test_sizes_and_counts_accept_numbers_and_digit_strings() -> None:
    info = parse(
        [video_stream(width="640", height=360), audio_stream(sample_rate=44100, channels="6")]
    )
    assert (info.width, info.height, info.sample_rate, info.channels) == (640, 360, 44100, 6)


def test_first_stream_of_each_kind_is_used() -> None:
    info = parse(
        [
            audio_stream(sample_rate="8000"),
            video_stream(width=100, height=50),
            video_stream(width=999, height=999),
            audio_stream(sample_rate="48000"),
        ]
    )
    assert (info.width, info.height, info.sample_rate) == (100, 50, 8000)


def test_other_stream_kinds_and_junk_entries_are_skipped() -> None:
    info = parse([{"codec_type": "subtitle"}, "junk", 3, None, audio_stream()])
    assert info.has_audio is True
    assert info.has_video is False


def test_a_cover_only_file_has_no_video_but_does_not_error_with_audio() -> None:
    cover = video_stream(disposition={"attached_pic": 1})
    assert parse([audio_stream(), cover]).has_video is False


# --- bad ffprobe output ------------------------------------------------------------------


@pytest.mark.parametrize("text", ["", "not json", "{", b"\xff\xfe"])
def test_invalid_json_raises(text: str | bytes) -> None:
    with pytest.raises(MediaError, match="invalid JSON"):
        parse_probe(text)


@pytest.mark.parametrize("text", ["[]", "3", "null", '"x"'])
def test_json_that_is_not_an_object_raises(text: str) -> None:
    with pytest.raises(MediaError, match="unexpected JSON"):
        parse_probe(text)


@pytest.mark.parametrize(
    "data",
    [{}, {"streams": []}, {"streams": "x"}, {"streams": [{"codec_type": "subtitle"}]}],
)
def test_no_audio_or_video_stream_raises(data: dict[str, object]) -> None:
    with pytest.raises(MediaError, match="no audio or video stream"):
        parse_probe(data)


# --- probe, against a fake ffprobe -------------------------------------------------------


@pytest.fixture
def fake_ffprobe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Put a fake ``ffprobe`` first on PATH. It logs its arguments and prints $FAKE_STDOUT."""
    if os.name != "posix":
        pytest.skip("needs a POSIX shell")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "args.log"
    script = bin_dir / "ffprobe"
    script.write_text(
        "#!/bin/sh\n"
        f'for a in "$@"; do printf "%s\\n" "$a" >> "{log}"; done\n'
        'if [ -n "$FAKE_STDERR" ]; then printf "%s\\n" "$FAKE_STDERR" >&2; fi\n'
        'if [ -n "$FAKE_SLEEP" ]; then sleep "$FAKE_SLEEP"; fi\n'
        'printf "%s" "$FAKE_STDOUT"\n'
        'exit "${FAKE_EXIT:-0}"\n'
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return log


def media_file(tmp_path: Path, name: str = "clip.mp4") -> Path:
    path = tmp_path / name
    path.write_bytes(b"not really media")
    return path


def test_probe_parses_what_ffprobe_prints(
    fake_ffprobe: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_STDOUT", saved("ffprobe_video.json"))
    info = probe(media_file(tmp_path))
    assert info.has_video and info.has_audio
    assert (info.width, info.height, info.channels) == (320, 240, 2)


def test_probe_accepts_a_str_path(
    fake_ffprobe: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_STDOUT", saved("ffprobe_audio.json"))
    assert probe(str(media_file(tmp_path))).sample_rate == 22050


def test_probe_limits_ffprobe_to_plain_files_and_marks_the_path(
    fake_ffprobe: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_STDOUT", saved("ffprobe_audio.json"))
    target = media_file(tmp_path, "-weird:name.mp4")
    probe(target)
    args = fake_ffprobe.read_text().splitlines()
    assert args[args.index("-protocol_whitelist") + 1] == "file"
    assert args[args.index("-i") + 1] == f"file:{target}"
    assert args[args.index("-print_format") + 1] == "json"
    assert "-v" in args


def test_probe_reports_ffprobe_failing(
    fake_ffprobe: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_EXIT", "1")
    monkeypatch.setenv("FAKE_STDERR", "clip.mp4: Invalid data found when processing input")
    with pytest.raises(MediaError, match="^ffprobe failed: clip.mp4: Invalid data found"):
        probe(media_file(tmp_path))


def test_probe_reports_ffprobe_failing_without_stderr(
    fake_ffprobe: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_EXIT", "4")
    with pytest.raises(MediaError) as info:
        probe(media_file(tmp_path))
    assert str(info.value) == "ffprobe failed (4)"


def test_probe_reports_unusable_output(
    fake_ffprobe: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_STDOUT", "hello")
    with pytest.raises(MediaError, match="invalid JSON"):
        probe(media_file(tmp_path))


def test_probe_times_out(
    fake_ffprobe: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_SLEEP", "30")
    with pytest.raises(MediaError, match="^ffprobe timed out after 0.5s$"):
        probe(media_file(tmp_path), timeout=0.5)


def test_probe_reports_a_missing_ffprobe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    with pytest.raises(MediaError, match="^ffprobe not found on PATH$"):
        probe(media_file(tmp_path))


def test_probe_rejects_a_missing_file_without_running_ffprobe(
    fake_ffprobe: Path, tmp_path: Path
) -> None:
    with pytest.raises(MediaError, match="^not a file: "):
        probe(tmp_path / "nope.mp4")
    assert not fake_ffprobe.exists()


def test_probe_rejects_a_directory(fake_ffprobe: Path, tmp_path: Path) -> None:
    with pytest.raises(MediaError, match="^not a file: "):
        probe(tmp_path)
    assert not fake_ffprobe.exists()
