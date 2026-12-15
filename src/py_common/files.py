"""Crash-safe file writes: a reader sees the old file or the new one, never half of it.

Standalone on purpose: this file imports only the standard library and nothing else
from ``py_common``, so it can be copied into a skill on its own.

Every write goes to a temporary file in the target's own directory (``os.replace`` cannot
cross filesystems), then ``os.replace`` swaps it over the target in one step. If the
process dies or the body raises, the target keeps its previous content and the temporary
file is removed. A hard kill (``SIGKILL``, power loss) can leave a ``*.tmp*`` file behind;
the target itself is still intact.

Behaviour shared by all three helpers:

* **Parent directory.** It must already exist. A missing one raises ``FileNotFoundError``;
  nothing is created silently.
* **Mode.** A new file gets the normal ``open()`` mode (``0o666`` minus the umask), not
  ``mkstemp``'s ``0o600``. A file that is replaced keeps its existing mode. Ownership is
  not preserved.
* **Symlinks.** If the target is a symlink, the helpers write *through* it: the file the
  link points at is replaced and the link itself stays a link, as ``open(path, "w")``
  would do. The temporary file goes next to the real file, not next to the link. A dangling
  link creates its target. (A plain ``os.replace`` onto a link would swap the link for a
  regular file.)
"""

import contextlib
import errno
import os
import secrets
import stat
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

__all__ = ["StrPath", "atomic_path", "atomic_write_bytes", "atomic_write_text"]

type StrPath = str | os.PathLike[str]

# Keeps "<stem>.out.<token>.tmp<suffix>" under the usual 255-byte file name limit even for
# a long, non-ASCII target name (48 characters is at most 192 bytes).
_MAX_STEM_CHARS = 48


def _resolve(path: StrPath) -> Path:
    """Return ``path`` with every symlink followed, whether or not the end exists."""
    return Path(os.path.realpath(path))


def _prepare(path: StrPath) -> Path:
    """Resolve ``path`` and refuse early when the write could never succeed."""
    target = _resolve(path)
    if not target.parent.is_dir():
        raise FileNotFoundError(
            errno.ENOENT, "directory does not exist or is not a directory", str(target.parent)
        )
    if target.is_dir():
        raise IsADirectoryError(errno.EISDIR, "target is a directory", str(target))
    return target


def _temp_path(target: Path) -> Path:
    """Return a unique, not yet created sibling of ``target`` with the same suffix."""
    stem = target.stem[:_MAX_STEM_CHARS]
    return target.with_name(f"{stem}.out.{secrets.token_hex(8)}.tmp{target.suffix}")


def _fsync_dir(directory: Path) -> None:
    """Flush a rename to disk where the platform allows it (POSIX only, best effort)."""
    if sys.platform == "win32":
        return
    try:
        fd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _fsync_file(path: Path) -> None:
    """Best-effort flush of a file someone else wrote (ffmpeg, a subprocess)."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0))
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _commit(tmp: Path, target: Path) -> None:
    """Move the finished ``tmp`` over ``target``, keeping the target's mode if it has one."""
    if not tmp.is_file():
        raise FileNotFoundError(errno.ENOENT, "temporary file was not written", str(tmp))
    try:
        mode = stat.S_IMODE(target.stat().st_mode)
    except FileNotFoundError:
        mode = None
    if mode is not None:
        os.chmod(tmp, mode)
    _fsync_file(tmp)
    os.replace(tmp, target)
    _fsync_dir(target.parent)


def _discard(tmp: Path) -> None:
    """Remove the temporary file, never masking the error that got us here."""
    with contextlib.suppress(OSError):
        tmp.unlink(missing_ok=True)


@contextmanager
def atomic_path(path: StrPath) -> Iterator[Path]:
    """Yield a temporary path for a tool to write, then swap it over ``path``.

    The yielded path is unique, sits in the same directory as ``path`` (after following
    symlinks) and keeps its suffix, so tools that pick a format from the extension, such as
    ffmpeg, work: ``out.mp4`` gives ``out.out.<random>.tmp.mp4``. The file is **not**
    created first, because ffmpeg stops to ask before overwriting a file that exists; the
    body must create it.

    On a clean exit the temporary file is flushed (best effort) and ``os.replace``d over
    ``path``, and the target keeps its existing mode if it had one. If the body raises,
    including ``KeyboardInterrupt``, the temporary file is deleted and the error propagates;
    ``path`` is never left half-written. If the body finishes without creating the file,
    ``FileNotFoundError`` is raised and the target is untouched.

    Raises ``FileNotFoundError`` before the body runs when the parent directory is missing,
    and ``IsADirectoryError`` when ``path`` is a directory. See the module docstring for
    mode and symlink behaviour.
    """
    target = _prepare(path)
    tmp = _temp_path(target)
    try:
        yield tmp
        _commit(tmp, target)
    except BaseException:
        _discard(tmp)
        raise


def atomic_write_bytes(path: StrPath, data: bytes) -> Path:
    """Write ``data`` to ``path`` so that readers see the old file or the new, never a mix.

    The data is flushed to disk before the swap. Returns ``path`` as a ``Path`` (as given,
    symlinks not followed). See the module docstring for the parent directory, mode and
    symlink rules.
    """
    target = _prepare(path)
    tmp = _temp_path(target)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    # O_EXCL with 0o666 gives a new file the normal open() mode (umask applied). If this
    # fails nothing was created, so there is nothing to discard.
    fd = os.open(tmp, flags, 0o666)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        _commit(tmp, target)
    except BaseException:
        _discard(tmp)
        raise
    return Path(path)


def atomic_write_text(path: StrPath, data: str, *, encoding: str = "utf-8") -> Path:
    """Write ``data`` to ``path`` atomically; see :func:`atomic_write_bytes`.

    The text is encoded first, so an encoding error leaves no temporary file behind.
    Unlike ``Path.write_text`` there is no newline translation: ``"\\n"`` is written as is on
    every platform.
    """
    return atomic_write_bytes(path, data.encode(encoding))
