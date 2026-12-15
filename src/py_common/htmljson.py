"""Serialise JSON so it can sit inside an HTML ``<script>`` element.

Standalone on purpose: this file imports only the standard library and nothing else
from ``py_common``, so it can be copied into a skill on its own.
"""

import json

__all__ = ["script_json"]

# `<`, `>` and `&` keep the text from closing the tag early or opening a comment, a nested
# script or an entity. U+2028 and U+2029 are legal in JSON strings but were line terminators
# in JavaScript before ES2019, so they are escaped too. Each replacement is a plain ASCII
# `\uXXXX` escape, which JSON and JavaScript read back as the original character.
_ESCAPES = str.maketrans(
    {
        "<": "\\u003c",
        ">": "\\u003e",
        "&": "\\u0026",
        " ": "\\u2028",
        " ": "\\u2029",
    }
)


def script_json(value: object, *, indent: int | None = None) -> str:
    """Return ``value`` as JSON that is safe inside a ``<script>`` element.

    Works for plain ``<script>`` and for ``<script type="application/json">``.

    This is ``json.dumps(value, ensure_ascii=False)`` with ``<``, ``>`` and ``&`` written as
    ``\\u003c``, ``\\u003e`` and ``\\u0026``, and U+2028 and U+2029 as ``\\u2028`` and
    ``\\u2029``. The result is still valid JSON and valid JavaScript, and it parses back to the
    same value. Other characters, such as ``é``, stay literal.

    ``indent`` is passed to ``json.dumps``. Values ``json.dumps`` cannot serialise raise
    ``TypeError``.
    """
    return json.dumps(value, ensure_ascii=False, indent=indent).translate(_ESCAPES)
