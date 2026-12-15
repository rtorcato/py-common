"""Tests for ``py_common.proc``. Every command is the running Python itself, so nothing here
needs ffmpeg or any other tool installed."""

import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from py_common.proc import ProcError, need, run

PY = sys.executable


def py(code: str) -> list[str]:
    return [PY, "-c", code]


# --- need -------------------------------------------------------------------------------


def test_need_returns_the_path_of_a_tool_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = tmp_path / "mytool"
    tool.write_text("#!/bin/sh\n")
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert need("mytool") == str(tool)


def test_need_raises_for_a_missing_tool(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ProcError, match="^no-such-tool-xyz not found on PATH$"):
        need("no-such-tool-xyz")


# --- run: success -----------------------------------------------------------------------


def test_run_returns_captured_text_output() -> None:
    result = run(py("import sys; print('out'); print('err', file=sys.stderr)"))
    assert result.returncode == 0
    assert result.stdout == "out\n"
    assert result.stderr == "err\n"


def test_run_accepts_a_tuple_and_path_arguments(tmp_path: Path) -> None:
    script = tmp_path / "echo.py"
    script.write_text("import sys; print(sys.argv[1])\n")
    result = run((PY, script, "a b; echo hi"))
    assert result.stdout == "a b; echo hi\n"


def test_run_passes_input_to_stdin() -> None:
    result = run(py("import sys; print(sys.stdin.read().upper())"), input="héllo\nworld")
    assert result.stdout == "HÉLLO\nWORLD\n"


def test_run_closes_stdin_when_there_is_no_input() -> None:
    # A tool that reads stdin gets end-of-file at once instead of waiting.
    result = run(py("import sys; print(repr(sys.stdin.read()))"), timeout=20)
    assert result.stdout == "''\n"


def test_run_replaces_undecodable_output() -> None:
    code = "import sys; sys.stdout.buffer.write(b'a\\xffb')"
    assert run(py(code)).stdout == "a�b"


def test_run_never_uses_a_shell(tmp_path: Path) -> None:
    marker = tmp_path / "marker"
    result = run(py("import sys; print(sys.argv[1])") + [f"; touch {marker}"])
    assert not marker.exists()
    assert result.stdout == f"; touch {marker}\n"


# --- run: bad calls ----------------------------------------------------------------------


def test_run_refuses_a_shell_string() -> None:
    with pytest.raises(TypeError, match="not a string"):
        run("echo hi")


def test_run_refuses_an_empty_command() -> None:
    with pytest.raises(ValueError, match="empty"):
        run([])


# --- run: failures -----------------------------------------------------------------------


def test_missing_tool_raises_proc_error() -> None:
    with pytest.raises(ProcError, match="^no-such-tool-xyz not found$") as info:
        run(["no-such-tool-xyz", "--flag"])
    assert info.value.returncode is None
    assert info.value.__cause__ is None


def test_missing_tool_by_path_names_the_file_not_the_directory(tmp_path: Path) -> None:
    with pytest.raises(ProcError) as info:
        run([str(tmp_path / "private-dir" / "gone")])
    assert str(info.value) == "gone not found"


def test_a_file_that_is_not_executable_raises_proc_error(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.write_text("x")
    plain.chmod(0o644)
    with pytest.raises(ProcError, match="^plain could not be started: .+"):
        run([str(plain)])


def test_non_zero_exit_carries_the_last_line_of_stderr() -> None:
    code = (
        "import sys; print('warning: first', file=sys.stderr); "
        "print('boom: bad input', file=sys.stderr); sys.exit(3)"
    )
    with pytest.raises(ProcError) as info:
        run(py(code))
    assert str(info.value) == f"{Path(PY).name} failed: boom: bad input"
    assert info.value.returncode == 3
    assert "warning: first" in info.value.stderr


def test_non_zero_exit_skips_trailing_blank_lines() -> None:
    code = "import sys; sys.stderr.write('real error\\n\\n  \\n'); sys.exit(1)"
    with pytest.raises(ProcError, match=": real error$"):
        run(py(code))


def test_non_zero_exit_without_stderr_reads_well() -> None:
    with pytest.raises(ProcError) as info:
        run(py("import sys; sys.exit(7)"))
    assert str(info.value) == f"{Path(PY).name} failed with exit code 7"
    assert info.value.returncode == 7
    assert info.value.stderr == ""


def test_non_zero_exit_with_only_whitespace_stderr_reads_well() -> None:
    with pytest.raises(ProcError, match="failed with exit code 2$"):
        run(py("import sys; sys.stderr.write(' \\n\\t\\n'); sys.exit(2)"))


def test_error_message_never_contains_the_arguments() -> None:
    with pytest.raises(ProcError) as info:
        run(py("import sys; sys.exit(1)") + ["--api-key=hunter2"])
    assert "hunter2" not in str(info.value)


def test_control_characters_in_stderr_are_not_passed_into_the_message() -> None:
    code = "import sys; sys.stderr.write('bad \\x1b[31mred\\x1b[0m\\x07 text'); sys.exit(1)"
    with pytest.raises(ProcError) as info:
        run(py(code))
    assert "\x1b" not in str(info.value)
    assert "\x07" not in str(info.value)
    assert "red" in str(info.value)


def test_a_very_long_stderr_line_is_cut_short() -> None:
    code = "import sys; sys.stderr.write('x' * 5000); sys.exit(1)"
    with pytest.raises(ProcError) as info:
        run(py(code))
    assert len(str(info.value)) < 400
    assert str(info.value).endswith("…")


@pytest.mark.skipif(os.name != "posix", reason="signals")
def test_a_tool_killed_by_a_signal_says_so() -> None:
    with pytest.raises(ProcError) as info:
        run(py("import os, signal; os.kill(os.getpid(), signal.SIGTERM)"))
    assert str(info.value) == f"{Path(PY).name} was killed by SIGTERM"
    assert info.value.returncode == -15


def test_timeout_raises_proc_error_and_kills_the_tool(tmp_path: Path) -> None:
    pidfile = tmp_path / "pid"
    code = f"import os, time; open({str(pidfile)!r}, 'w').write(str(os.getpid())); time.sleep(60)"
    with pytest.raises(ProcError) as info:
        run(py(code), timeout=1.5)
    assert str(info.value) == f"{Path(PY).name} timed out after 1.5s"
    assert info.value.returncode is None
    assert info.value.__cause__ is None
    if os.name == "posix":
        pid = int(pidfile.read_text())
        with pytest.raises(ProcessLookupError):
            os.kill(pid, 0)


def test_a_command_inside_the_timeout_is_not_cut_off() -> None:
    assert run(py("print('ok')"), timeout=30).stdout == "ok\n"


def test_proc_error_is_not_a_called_process_error() -> None:
    assert not issubclass(ProcError, subprocess.CalledProcessError)
