import sys
from pathlib import Path

import pytest

from py_common.dirs import cache_dir


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A fake home folder, so no test reads the real one."""
    fake = tmp_path / "home"
    fake.mkdir()
    monkeypatch.setenv("HOME", str(fake))
    monkeypatch.setenv("USERPROFILE", str(fake))  # Path.home() on Windows
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    return fake


class TestCacheDir:
    def test_uses_xdg_cache_home_when_absolute(
        self, home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        xdg = tmp_path / "xdg"
        monkeypatch.setenv("XDG_CACHE_HOME", str(xdg))
        assert cache_dir("sound-ai") == xdg / "sound-ai"

    def test_unset_falls_back_to_home_cache(self, home: Path) -> None:
        assert cache_dir("sound-ai") == home / ".cache" / "sound-ai"

    def test_empty_falls_back_to_home_cache(
        self, home: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("XDG_CACHE_HOME", "")
        assert cache_dir("sound-ai") == home / ".cache" / "sound-ai"

    @pytest.mark.parametrize("value", ["relative/cache", ".cache", "~/cache", "."])
    def test_relative_is_ignored(
        self, home: Path, monkeypatch: pytest.MonkeyPatch, value: str
    ) -> None:
        monkeypatch.setenv("XDG_CACHE_HOME", value)
        result = cache_dir("sound-ai")
        assert result == home / ".cache" / "sound-ai"
        assert result.is_absolute()

    def test_does_not_create_the_folder(
        self, home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert cache_dir("sound-ai") == home / ".cache" / "sound-ai"
        assert not (home / ".cache").exists()
        xdg = tmp_path / "xdg"
        monkeypatch.setenv("XDG_CACHE_HOME", str(xdg))
        cache_dir("sound-ai")
        assert not xdg.exists()
        assert list(home.iterdir()) == []

    def test_returns_a_path(self, home: Path) -> None:
        assert isinstance(cache_dir("x"), Path)

    @pytest.mark.parametrize("app", ["sound-ai", "my app", "a.b", "...", ".hidden", "ünï"])
    def test_accepts_single_folder_names(self, home: Path, app: str) -> None:
        assert cache_dir(app) == home / ".cache" / app

    @pytest.mark.parametrize(
        "app",
        ["", ".", "..", "a/b", "/a", "a/", "../x", "a\\b", "\\a", "a\\", "..\\x", "a\0b"],
    )
    def test_rejects_bad_app_names(self, home: Path, app: str) -> None:
        with pytest.raises(ValueError, match="single folder name"):
            cache_dir(app)

    @pytest.mark.skipif(sys.platform == "win32", reason="POSIX-style paths")
    def test_backslash_rejected_even_where_it_is_a_legal_file_name_character(
        self, home: Path
    ) -> None:
        with pytest.raises(ValueError):
            cache_dir("a\\b")

    def test_app_checked_before_environment(
        self, monkeypatch: pytest.MonkeyPatch, home: Path
    ) -> None:
        monkeypatch.setenv("XDG_CACHE_HOME", "relative")
        with pytest.raises(ValueError):
            cache_dir("..")
