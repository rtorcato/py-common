import os
import re
import sys
from pathlib import Path

import pytest

from py_common import files
from py_common.files import atomic_path, atomic_write_bytes, atomic_write_text

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="POSIX file modes and symlinks")


def names(directory: Path) -> list[str]:
    return sorted(p.name for p in directory.iterdir())


class TestAtomicWrite:
    def test_text_writes_new_file(self, tmp_path: Path) -> None:
        target = tmp_path / "a.txt"
        assert atomic_write_text(target, "héllo") == target
        assert target.read_text(encoding="utf-8") == "héllo"
        assert names(tmp_path) == ["a.txt"]

    def test_text_replaces_existing_file(self, tmp_path: Path) -> None:
        target = tmp_path / "a.txt"
        target.write_text("old")
        atomic_write_text(target, "new")
        assert target.read_text() == "new"
        assert names(tmp_path) == ["a.txt"]

    def test_bytes_write_then_replace(self, tmp_path: Path) -> None:
        target = tmp_path / "a.bin"
        atomic_write_bytes(target, b"\x00\x01")
        assert target.read_bytes() == b"\x00\x01"
        atomic_write_bytes(target, b"\xff")
        assert target.read_bytes() == b"\xff"
        assert names(tmp_path) == ["a.bin"]

    def test_accepts_str_paths_and_returns_a_path(self, tmp_path: Path) -> None:
        result = atomic_write_bytes(str(tmp_path / "a.bin"), b"x")
        assert result == tmp_path / "a.bin"
        assert isinstance(result, Path)

    def test_text_encoding_and_no_newline_translation(self, tmp_path: Path) -> None:
        target = tmp_path / "a.txt"
        atomic_write_text(target, "a\nb\n", encoding="utf-16")
        assert target.read_bytes() == "a\nb\n".encode("utf-16")

    def test_encoding_error_leaves_nothing_behind(self, tmp_path: Path) -> None:
        target = tmp_path / "a.txt"
        target.write_text("keep")
        with pytest.raises(UnicodeEncodeError):
            atomic_write_text(target, "é", encoding="ascii")
        assert target.read_text() == "keep"
        assert names(tmp_path) == ["a.txt"]

    def test_missing_parent_raises(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            atomic_write_text(tmp_path / "nope" / "a.txt", "x")
        assert names(tmp_path) == []

    def test_directory_target_raises(self, tmp_path: Path) -> None:
        (tmp_path / "d").mkdir()
        with pytest.raises(IsADirectoryError):
            atomic_write_bytes(tmp_path / "d", b"x")
        assert names(tmp_path) == ["d"]

    def test_failed_replace_cleans_up_and_keeps_original(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        target = tmp_path / "a.txt"
        target.write_text("old")

        def boom(src: object, dst: object) -> None:
            raise OSError("disk on fire")

        monkeypatch.setattr(os, "replace", boom)
        with pytest.raises(OSError, match="disk on fire"):
            atomic_write_text(target, "new")
        assert target.read_text() == "old"
        assert names(tmp_path) == ["a.txt"]

    def test_data_is_fsynced_before_the_replace(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        events: list[str] = []
        real_fsync, real_replace = os.fsync, os.replace

        def spy_fsync(fd: int) -> None:
            events.append("fsync")
            real_fsync(fd)

        def spy_replace(src: Path, dst: Path) -> None:
            events.append("replace")
            real_replace(src, dst)

        monkeypatch.setattr(os, "fsync", spy_fsync)
        monkeypatch.setattr(os, "replace", spy_replace)
        atomic_write_bytes(tmp_path / "a.bin", b"x")
        assert "fsync" in events
        assert events.index("fsync") < events.index("replace")

    def test_long_name_still_fits(self, tmp_path: Path) -> None:
        target = tmp_path / (("é" * 100) + ".txt")
        atomic_write_text(target, "x")
        assert target.read_text() == "x"
        assert names(tmp_path) == [target.name]

    @posix_only
    def test_new_file_mode_follows_umask(self, tmp_path: Path) -> None:
        old = os.umask(0o027)
        try:
            atomic_write_text(tmp_path / "a.txt", "x")
        finally:
            os.umask(old)
        assert (tmp_path / "a.txt").stat().st_mode & 0o777 == 0o640

    @posix_only
    def test_replaced_file_keeps_its_mode(self, tmp_path: Path) -> None:
        target = tmp_path / "a.txt"
        target.write_text("old")
        target.chmod(0o640)
        atomic_write_text(target, "new")
        assert target.stat().st_mode & 0o777 == 0o640


class TestAtomicPath:
    def test_yields_unwritten_sibling_with_same_suffix(self, tmp_path: Path) -> None:
        target = tmp_path / "clip.mp4"
        with atomic_path(target) as tmp:
            assert tmp.parent == tmp_path
            assert tmp.suffix == ".mp4"
            assert tmp != target
            assert re.fullmatch(r"clip\.out\.[0-9a-f]{16}\.tmp\.mp4", tmp.name)
            assert not tmp.exists()  # ffmpeg asks before overwriting an existing file
            tmp.write_bytes(b"video")
        assert target.read_bytes() == b"video"
        assert names(tmp_path) == ["clip.mp4"]

    def test_keeps_a_compound_suffix_ending(self, tmp_path: Path) -> None:
        with atomic_path(tmp_path / "page.tmp.html") as tmp:
            assert tmp.suffix == ".html"
            assert tmp.parent == tmp_path
            tmp.write_text("<p>")
        assert (tmp_path / "page.tmp.html").read_text() == "<p>"

    def test_replaces_existing_file(self, tmp_path: Path) -> None:
        target = tmp_path / "a.txt"
        target.write_text("old")
        with atomic_path(target) as tmp:
            tmp.write_text("new")
        assert target.read_text() == "new"
        assert names(tmp_path) == ["a.txt"]

    def test_exception_leaves_original_and_no_temp(self, tmp_path: Path) -> None:
        target = tmp_path / "a.txt"
        target.write_text("old")
        with pytest.raises(RuntimeError, match="encode failed"), atomic_path(target) as tmp:
            tmp.write_text("half")
            raise RuntimeError("encode failed")
        assert target.read_text() == "old"
        assert names(tmp_path) == ["a.txt"]

    def test_keyboard_interrupt_also_cleans_up(self, tmp_path: Path) -> None:
        with pytest.raises(KeyboardInterrupt), atomic_path(tmp_path / "a.txt") as tmp:
            tmp.write_text("half")
            raise KeyboardInterrupt
        assert names(tmp_path) == []

    def test_exception_with_no_new_target_creates_nothing(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError), atomic_path(tmp_path / "a.txt"):
            raise ValueError
        assert names(tmp_path) == []

    def test_body_that_writes_nothing_raises_and_keeps_original(self, tmp_path: Path) -> None:
        target = tmp_path / "a.txt"
        target.write_text("old")
        with pytest.raises(FileNotFoundError), atomic_path(target):
            pass
        assert target.read_text() == "old"
        assert names(tmp_path) == ["a.txt"]

    def test_missing_parent_raises_before_the_body_runs(self, tmp_path: Path) -> None:
        ran = False
        with pytest.raises(FileNotFoundError), atomic_path(tmp_path / "nope" / "a.txt"):
            ran = True
        assert not ran

    def test_directory_target_raises_before_the_body_runs(self, tmp_path: Path) -> None:
        (tmp_path / "d").mkdir()
        with pytest.raises(IsADirectoryError), atomic_path(tmp_path / "d"):
            pytest.fail("body must not run")

    def test_two_contexts_on_one_target_get_different_paths(self, tmp_path: Path) -> None:
        target = tmp_path / "a.txt"
        with atomic_path(target) as first, atomic_path(target) as second:
            assert first != second
            first.write_text("first")
            second.write_text("second")
        assert target.read_text() == "first"  # the outer context exits last, so it wins
        assert names(tmp_path) == ["a.txt"]

    def test_accepts_str(self, tmp_path: Path) -> None:
        with atomic_path(str(tmp_path / "a.txt")) as tmp:
            tmp.write_text("x")
        assert (tmp_path / "a.txt").read_text() == "x"

    @posix_only
    def test_new_file_mode_follows_umask(self, tmp_path: Path) -> None:
        old = os.umask(0o027)
        try:
            with atomic_path(tmp_path / "a.txt") as tmp:
                tmp.write_text("x")
        finally:
            os.umask(old)
        assert (tmp_path / "a.txt").stat().st_mode & 0o777 == 0o640

    @posix_only
    def test_replaced_file_keeps_its_mode(self, tmp_path: Path) -> None:
        target = tmp_path / "a.txt"
        target.write_text("old")
        target.chmod(0o640)
        with atomic_path(target) as tmp:
            tmp.write_text("new")
        assert target.stat().st_mode & 0o777 == 0o640


@posix_only
class TestSymlinks:
    def test_write_goes_through_the_link(self, tmp_path: Path) -> None:
        real = tmp_path / "real.txt"
        real.write_text("old")
        link = tmp_path / "link.txt"
        link.symlink_to(real)
        atomic_write_text(link, "new")
        assert link.is_symlink()
        assert real.read_text() == "new"
        assert names(tmp_path) == ["link.txt", "real.txt"]

    def test_temp_sits_next_to_the_real_file(self, tmp_path: Path) -> None:
        (tmp_path / "data").mkdir()
        (tmp_path / "links").mkdir()
        real = tmp_path / "data" / "real.mp4"
        real.write_bytes(b"old")
        link = tmp_path / "links" / "link.mp4"
        link.symlink_to(real)
        with atomic_path(link) as tmp:
            assert tmp.parent == real.parent.resolve()
            tmp.write_bytes(b"new")
        assert link.is_symlink()
        assert real.read_bytes() == b"new"
        assert names(tmp_path / "links") == ["link.mp4"]
        assert names(tmp_path / "data") == ["real.mp4"]

    def test_chained_links_are_followed(self, tmp_path: Path) -> None:
        real = tmp_path / "real.txt"
        real.write_text("old")
        (tmp_path / "b").symlink_to(real)
        (tmp_path / "a").symlink_to(tmp_path / "b")
        atomic_write_text(tmp_path / "a", "new")
        assert real.read_text() == "new"
        assert (tmp_path / "a").is_symlink()
        assert (tmp_path / "b").is_symlink()

    def test_dangling_link_creates_its_target(self, tmp_path: Path) -> None:
        link = tmp_path / "link.txt"
        link.symlink_to(tmp_path / "real.txt")
        atomic_write_text(link, "new")
        assert link.is_symlink()
        assert (tmp_path / "real.txt").read_text() == "new"

    def test_replaced_target_keeps_its_mode_through_a_link(self, tmp_path: Path) -> None:
        real = tmp_path / "real.txt"
        real.write_text("old")
        real.chmod(0o640)
        link = tmp_path / "link.txt"
        link.symlink_to(real)
        atomic_write_text(link, "new")
        assert real.stat().st_mode & 0o777 == 0o640

    def test_link_to_a_directory_is_refused(self, tmp_path: Path) -> None:
        (tmp_path / "d").mkdir()
        (tmp_path / "link").symlink_to(tmp_path / "d")
        with pytest.raises(IsADirectoryError):
            atomic_write_text(tmp_path / "link", "x")


def test_module_has_a_public_surface() -> None:
    assert sorted(files.__all__) == [
        "StrPath",
        "atomic_path",
        "atomic_write_bytes",
        "atomic_write_text",
    ]
