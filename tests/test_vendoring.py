"""Vendoring contract: the committed manifest and the consumer-side check script.

No test touches the network: the check script reads a local manifest, and the one fetch
test replaces ``urlopen``.
"""

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest
from test_stdlib_only import disallowed_imports

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIR = ROOT / "src" / "py_common"
MANIFEST_PATH = ROOT / "vendor-manifest.json"
CHECK_SCRIPT = ROOT / "scripts" / "check_vendored.py"
GEN_SCRIPT = ROOT / "scripts" / "gen_vendor_manifest.py"
REGENERATE = "uv run python scripts/gen_vendor_manifest.py"
TAG = "v1.2.3"


def load_script(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    return module


gen = load_script(GEN_SCRIPT)
check = load_script(CHECK_SCRIPT)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --- the committed manifest ------------------------------------------------------------


def test_committed_manifest_matches_the_source() -> None:
    expected = gen.render(gen.build_manifest(PACKAGE_DIR))
    actual = MANIFEST_PATH.read_text(encoding="utf-8")
    assert actual == expected, f"vendor-manifest.json is stale. Regenerate it with: {REGENERATE}"


def test_manifest_lists_every_module_but_not_init() -> None:
    files = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))["files"]
    on_disk = {
        p.relative_to(PACKAGE_DIR).as_posix()
        for p in PACKAGE_DIR.rglob("*.py")
        if p.name != "__init__.py"
    }
    assert set(files) == on_disk
    assert "htmljson.py" in files
    assert not any(name.endswith("__init__.py") for name in files)
    for name, digest in files.items():
        assert digest == sha((PACKAGE_DIR / name).read_bytes())


def test_generator_notices_a_changed_module(tmp_path: Path) -> None:
    (tmp_path / "mod.py").write_text("x = 1\n")
    before = gen.render(gen.build_manifest(tmp_path))
    (tmp_path / "mod.py").write_text("x = 2\n")
    assert gen.render(gen.build_manifest(tmp_path)) != before


def test_generator_notices_added_and_removed_modules(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("a = 1\n")
    before = gen.render(gen.build_manifest(tmp_path))
    (tmp_path / "b.py").write_text("b = 1\n")
    (tmp_path / "__init__.py").write_text("")
    with_b = gen.build_manifest(tmp_path)
    assert set(with_b["files"]) == {"a.py", "b.py"}
    assert gen.render(with_b) != before
    (tmp_path / "a.py").unlink()
    assert set(gen.build_manifest(tmp_path)["files"]) == {"b.py"}


def test_generator_check_flag_fails_on_a_stale_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stale = tmp_path / "vendor-manifest.json"
    stale.write_text("{}\n")
    monkeypatch.setattr(gen, "MANIFEST_PATH", stale)
    monkeypatch.setattr(gen, "ROOT", tmp_path)
    assert gen.main(["--check"]) == 1
    assert stale.read_text() == "{}\n"  # --check writes nothing
    assert gen.main([]) == 0  # regenerating fixes it
    assert gen.main(["--check"]) == 0


def test_scripts_are_stdlib_only() -> None:
    for script in (CHECK_SCRIPT, GEN_SCRIPT):
        found = disallowed_imports(script.read_text(encoding="utf-8"), allow_package=False)
        assert found == [], f"{script.name} imports non-stdlib modules: {found}"


# --- the check script, run as a consumer would -----------------------------------------


@pytest.fixture
def consumer(tmp_path: Path) -> Path:
    """A consumer repo with one vendored module that matches its manifest."""
    vendor = tmp_path / "vendor"
    vendor.mkdir()
    (vendor / "htmljson.py").write_bytes(b"VALUE = 1\n")
    manifest = {
        "format": 1,
        "algorithm": "sha256",
        "files": {"htmljson.py": sha(b"VALUE = 1\n"), "other.py": sha(b"OTHER = 1\n")},
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    return tmp_path


def run_check(consumer: Path, *files: str, tag: str = TAG) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-I",
            str(CHECK_SCRIPT),
            "--tag",
            tag,
            "--dir",
            str(consumer / "vendor"),
            "--manifest",
            str(consumer / "manifest.json"),
            *files,
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def test_passes_when_copies_match(consumer: Path) -> None:
    result = run_check(consumer, "htmljson.py")
    assert result.returncode == 0, result.stderr
    assert TAG in result.stdout


def test_fails_naming_a_changed_file(consumer: Path) -> None:
    (consumer / "vendor" / "htmljson.py").write_bytes(b"VALUE = 2\n")
    result = run_check(consumer, "htmljson.py")
    assert result.returncode == 1
    assert "CHANGED" in result.stderr
    assert "htmljson.py" in result.stderr


def test_fails_naming_a_missing_file(consumer: Path) -> None:
    result = run_check(consumer, "htmljson.py", "other.py")
    assert result.returncode == 1
    assert "MISSING" in result.stderr
    assert "other.py" in result.stderr
    assert "CHANGED" not in result.stderr


def test_fails_naming_a_file_the_manifest_does_not_list(consumer: Path) -> None:
    (consumer / "vendor" / "stray.py").write_text("x = 1\n")
    result = run_check(consumer, "htmljson.py")
    assert result.returncode == 1
    assert "UNLISTED" in result.stderr
    assert "stray.py" in result.stderr


def test_fails_when_a_declared_file_is_not_in_the_manifest(consumer: Path) -> None:
    result = run_check(consumer, "htmljson.py", "gone.py")
    assert result.returncode == 1
    assert "UNLISTED" in result.stderr
    assert "gone.py" in result.stderr


def test_a_vendored_init_is_unlisted(consumer: Path) -> None:
    (consumer / "vendor" / "__init__.py").write_text("")
    result = run_check(consumer, "htmljson.py")
    assert result.returncode == 1
    assert "__init__.py" in result.stderr


def test_checks_nested_files(consumer: Path) -> None:
    manifest = json.loads((consumer / "manifest.json").read_text())
    manifest["files"]["sub/deep.py"] = sha(b"D = 1\n")
    (consumer / "manifest.json").write_text(json.dumps(manifest))
    (consumer / "vendor" / "sub").mkdir()
    (consumer / "vendor" / "sub" / "deep.py").write_bytes(b"D = 2\n")
    result = run_check(consumer, "htmljson.py", "sub/deep.py")
    assert result.returncode == 1
    assert "sub/deep.py" in result.stderr


@pytest.mark.parametrize(
    "pin",
    [
        "main",
        "master",
        "develop",
        "HEAD",
        "feature/x",
        "v1",
        "v1.2",
        "1.2.3",
        "v1.2.3/x",
        "",
        "v\u0661.\u0662.\u0663",  # Arabic-Indic digits
        "v1.2.\uff13",  # fullwidth digit
    ],
)
def test_refuses_branches_and_other_non_tags(consumer: Path, pin: str) -> None:
    result = run_check(consumer, "htmljson.py", tag=pin)
    assert result.returncode == 2
    assert "refusing pin" in result.stderr


@pytest.mark.parametrize("pin", ["v0.1.0", "v1.2.3", "v10.20.30", "v1.0.0-rc.1", "v1.0.0-beta"])
def test_accepts_release_tags(pin: str) -> None:
    assert check.validate_tag(pin) == pin


@pytest.mark.parametrize(
    "name", ["../x.py", "/etc/passwd", "a/../../x.py", "a\\b.py", "./a.py", ""]
)
def test_rejects_paths_that_leave_the_directory(consumer: Path, name: str) -> None:
    result = run_check(consumer, name)
    assert result.returncode == 2
    assert "invalid file path" in result.stderr


def test_rejects_a_manifest_key_that_leaves_the_directory() -> None:
    bad = json.dumps({"algorithm": "sha256", "files": {"../x.py": "0" * 64}})
    with pytest.raises(check.CheckError):
        check.parse_manifest(bad)


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "[]",
        json.dumps({"algorithm": "md5", "files": {}}),
        json.dumps({"algorithm": "sha256"}),
        json.dumps({"algorithm": "sha256", "files": {"a.py": "xyz"}}),
        json.dumps({"algorithm": "sha256", "files": {"a.py": "A" * 64}}),
    ],
)
def test_rejects_a_malformed_manifest(text: str) -> None:
    with pytest.raises(check.CheckError):
        check.parse_manifest(text)


def test_missing_manifest_file_is_a_usage_error(consumer: Path) -> None:
    (consumer / "manifest.json").unlink()
    result = run_check(consumer, "htmljson.py")
    assert result.returncode == 2
    assert "manifest" in result.stderr


def test_manifest_url_names_the_tag_ref_not_a_branch() -> None:
    url: str = check.MANIFEST_URL.format(tag=TAG)
    assert url.startswith("https://")
    assert f"/refs/tags/{TAG}/vendor-manifest.json" in url


class FakeResponse:
    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def read(self, limit: int) -> bytes:
        return b'{"algorithm": "sha256", "files": {}}'


def test_fetch_uses_the_tag_url(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def fake_urlopen(url: str, timeout: float) -> FakeResponse:
        seen.append(url)
        return FakeResponse()

    monkeypatch.setattr(check.urllib.request, "urlopen", fake_urlopen)
    assert check.parse_manifest(check.fetch_manifest(TAG)) == {}
    assert seen == [check.MANIFEST_URL.format(tag=TAG)]


def test_fetch_failure_is_a_check_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing_urlopen(url: str, timeout: float) -> FakeResponse:
        raise check.urllib.error.URLError("offline")

    monkeypatch.setattr(check.urllib.request, "urlopen", failing_urlopen)
    with pytest.raises(check.CheckError):
        check.fetch_manifest(TAG)


def test_non_ascii_digit_pin_is_refused_with_exit_2(consumer: Path) -> None:
    (consumer / "manifest.json").unlink()
    result = run_check(consumer, "htmljson.py", tag="v\u0661.\u0662.\u0663")
    assert result.returncode == 2
    assert "refusing pin" in result.stderr


@pytest.mark.parametrize(
    "error", [UnicodeEncodeError("ascii", "x", 0, 1, "bad"), ValueError("bad")]
)
def test_encoding_error_around_the_fetch_is_a_check_error(
    monkeypatch: pytest.MonkeyPatch, error: ValueError
) -> None:
    def failing_urlopen(url: str, timeout: float) -> FakeResponse:
        raise error

    monkeypatch.setattr(check.urllib.request, "urlopen", failing_urlopen)
    with pytest.raises(check.CheckError):
        check.fetch_manifest(TAG)


def test_run_exits_2_when_the_fetch_hits_an_encoding_error(
    consumer: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_urlopen(url: str, timeout: float) -> FakeResponse:
        raise UnicodeEncodeError("ascii", "x", 0, 1, "bad")

    monkeypatch.setattr(check.urllib.request, "urlopen", failing_urlopen)
    argv = ["--tag", TAG, "--dir", str(consumer), "htmljson.py"]
    assert check.run(argv) == 2
