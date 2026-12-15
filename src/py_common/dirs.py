"""Per-user directories for scripts that cannot install ``platformdirs``.

Standalone on purpose: this file imports only the standard library and nothing else
from ``py_common``, so it can be copied into a skill on its own.

Only the cache folder is covered. Config and data folders wait until a project needs them.
"""

import os
from pathlib import Path

__all__ = ["cache_dir"]


def cache_dir(app: str) -> Path:
    """Return the per-user cache folder for ``app``. The folder is not created.

    The result is ``$XDG_CACHE_HOME/<app>``, or ``~/.cache/<app>`` when ``XDG_CACHE_HOME``
    is unset, empty or not an absolute path. That is what the XDG Base Directory spec says:
    an empty value means the default, and a relative one must be ignored (so the cache never
    lands in whatever folder a script was run from).

    This differs from ``platformdirs``: macOS and Windows use ``~/.cache`` as well, not
    ``~/Library/Caches`` or ``%LOCALAPPDATA%``. That keeps files a script has already
    downloaded where they are. ``~`` comes from ``Path.home()``, which raises
    ``RuntimeError`` when the home folder cannot be found.

    ``app`` must be a single folder name. It raises ``ValueError`` for an empty name, ``.``,
    ``..`` or a name containing ``/`` or ``\\`` (rejected on every platform, so the result
    never depends on where the code runs) or a NUL character.
    """
    if app in ("", ".", "..") or any(char in app for char in "/\\\0"):
        raise ValueError(f"app must be a single folder name, got {app!r}")
    xdg = os.environ.get("XDG_CACHE_HOME", "")
    if xdg and os.path.isabs(xdg):
        return Path(xdg) / app
    return Path.home() / ".cache" / app
