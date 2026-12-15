"""Run command-line tools and fail with one clear error.

Standalone on purpose: this file imports only the standard library and nothing else
from ``py_common``, so it can be copied into a skill on its own.

The standard library's ``subprocess.run(check=True)`` leaves the tool's stderr out of its
error text, and a missing tool escapes as a bare ``FileNotFoundError``. ``run`` and ``need``
raise a single :class:`ProcError` instead, for all of these:

* the tool is not installed (or cannot be started),
* the tool exits non-zero (the message carries the last line of its stderr),
* the tool runs past ``timeout`` (it is killed first).

Rules that hold for every call:

* **Commands are lists, never shell strings.** Nothing is ever run through a shell, so a
  path or title with spaces, quotes or ``;`` in it is one argument and nothing more.
* **stdin is closed** (``/dev/null``) unless ``input`` is given, so a tool that would wait
  for a keypress or a pipe, ffmpeg included, reads end-of-file at once and cannot hang.
* **Error messages never include the arguments.** They can hold keys and tokens. The message
  names the tool by its file name, and the tool's own last stderr line when there is one.
"""

import os
import shutil
import signal
import subprocess
from collections.abc import Sequence
from pathlib import Path

__all__ = ["ProcError", "need", "run"]

# One stderr line is shown at most this long, so a tool that prints a huge line cannot flood a
# log or a terminal.
_MAX_LINE_CHARS = 300


class ProcError(Exception):
    """A command-line tool could not be found, failed, or timed out.

    ``str(error)`` is a short, human-readable message. ``returncode`` is the tool's exit
    status (negative for a signal on POSIX), or ``None`` when it never ran to completion.
    ``stderr`` is everything the tool wrote to stderr, empty when there is none. Neither
    the command line nor its arguments are kept.
    """

    def __init__(self, message: str, *, returncode: int | None = None, stderr: str = "") -> None:
        super().__init__(message)
        self.returncode = returncode
        self.stderr = stderr


def need(tool: str) -> str:
    """Return the full path of ``tool`` on ``PATH``, or raise :class:`ProcError`.

    ``tool`` can also be a path, which must point at an executable file.
    """
    path = shutil.which(tool)
    if path is None:
        raise ProcError(f"{tool} not found on PATH")
    return path


def run(
    cmd: Sequence[str | os.PathLike[str]],
    *,
    input: str | None = None,  # noqa: A002 - matches subprocess.run
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run ``cmd`` and return the finished process; raise :class:`ProcError` on any failure.

    ``cmd`` is a list or tuple: the program, then its arguments. A string is refused with
    ``TypeError`` because it would invite shell-style splitting; an empty list raises
    ``ValueError``. Output is captured as text (UTF-8, undecodable bytes replaced) and is on
    the result as ``stdout`` and ``stderr``.

    stdin is closed unless ``input`` is given, in which case that text is written to it.
    ``timeout`` is in seconds; ``None`` waits forever. On a timeout the tool is killed. A
    tool that started child processes of its own may leave them running.

    A non-zero exit raises ``ProcError`` whose message is ``"<tool> failed: <last line of
    stderr>"``, or ``"<tool> failed with exit code <n>"`` when stderr is empty.
    """
    if isinstance(cmd, str | bytes):
        raise TypeError("cmd must be a list of arguments, not a string; nothing runs in a shell")
    args = [os.fspath(part) for part in cmd]
    if not args:
        raise ValueError("cmd is empty")
    name = _tool_name(args[0])

    try:
        result = subprocess.run(
            args,
            input=input,
            stdin=subprocess.DEVNULL if input is None else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise ProcError(f"{name} timed out after {timeout:g}s") from None
    except FileNotFoundError:
        raise ProcError(f"{name} not found") from None
    except OSError as exc:
        reason = exc.strerror or type(exc).__name__
        raise ProcError(f"{name} could not be started: {reason}") from None

    if result.returncode != 0:
        raise _failure(name, result.returncode, result.stderr)
    return result


def _tool_name(program: str) -> str:
    """Return the file name of ``program`` for messages, never its directory."""
    return Path(program).name or repr(program)


def _failure(name: str, returncode: int, stderr: str) -> ProcError:
    line = _last_line(stderr)
    if returncode < 0:
        try:
            what = f"was killed by {signal.Signals(-returncode).name}"
        except ValueError:
            what = f"was killed by signal {-returncode}"
    else:
        what = "failed"
    if line:
        message = f"{name} {what}: {line}"
    elif returncode < 0:
        message = f"{name} {what}"
    else:
        message = f"{name} failed with exit code {returncode}"
    return ProcError(message, returncode=returncode, stderr=stderr)


def _last_line(text: str) -> str:
    """Return the last non-blank line of ``text``, trimmed, printable and length-limited."""
    for raw in reversed(text.splitlines()):
        line = "".join(ch if ch.isprintable() else " " for ch in raw).strip()
        if line:
            if len(line) > _MAX_LINE_CHARS:
                line = line[: _MAX_LINE_CHARS - 1] + "…"
            return line
    return ""
