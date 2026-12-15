"""Small text helpers: ``slugify``, ``truncate``, ``mask`` and ``plural``.

Standalone on purpose: this file imports only the standard library and nothing else
from ``py_common``, so it can be copied into a skill on its own.

Ported from the string helpers in js-common. Length and position are counted in code
points (``len(text)``), not graphemes: the standard library has no grapheme segmentation,
so a combining mark or an emoji sequence can be cut in half.
"""

import re
import unicodedata

__all__ = ["mask", "plural", "slugify", "truncate"]

_SLUG_RUN = re.compile(r"[a-z0-9]+")


def slugify(text: str, *, sep: str = "-") -> str:
    """Return ``text`` as a lower-case ASCII slug: runs of ``[a-z0-9]`` joined by ``sep``.

    The text is NFKD-normalised, combining marks are dropped (``é`` becomes ``e``) and
    the rest is lower-cased. Every other character is a separator, however many in a row,
    so leading and trailing ones leave no ``sep`` behind::

        slugify("Héllo, Wörld!")    # "hello-world"
        slugify("  --a__b--  ")     # "a-b"
        slugify("a b", sep="_")     # "a_b"

    Non-ASCII letters are **dropped**, not transliterated, and act as separators. That
    covers letters NFKD cannot split into a base letter plus a mark, such as ``ß`` and
    ``ø`` (``"Straße"`` becomes ``"stra-e"``), and whole scripts such as CJK, Cyrillic or
    Arabic: input with no ASCII letters or digits gives ``""``. Callers that keep such
    letters in file names (video-ai's ``slug`` does) will get different names from this
    function, so switch to it deliberately.

    ``sep`` may be any string, including ``""`` to join the runs directly.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    base = "".join(char for char in decomposed if not unicodedata.combining(char))
    return sep.join(_SLUG_RUN.findall(base.lower()))


def truncate(text: str, max_len: int, *, ellipsis: str = "…") -> str:
    """Return ``text`` cut to at most ``max_len`` code points, ending in ``ellipsis`` if cut.

    ``text`` that already fits is returned unchanged. The ellipsis counts towards
    ``max_len``, so the result never exceeds it::

        truncate("hello world", 8)               # "hello w…"
        truncate("hello", 5)                     # "hello"
        truncate("hello world", 8, ellipsis="...")  # "hello..."

    When the ellipsis alone is longer than ``max_len``, the result is the start of the
    ellipsis cut to ``max_len`` (``truncate("hello", 2, ellipsis="...")`` gives ``".."``).
    ``max_len <= 0`` gives ``""``.

    Counts code points, not graphemes: a combining mark or an emoji sequence at the cut
    can be split.
    """
    if max_len <= 0:
        return ""
    if len(text) <= max_len:
        return text
    if len(ellipsis) >= max_len:
        return ellipsis[:max_len]
    return text[: max_len - len(ellipsis)] + ellipsis


def mask(text: str, start: int, end: int, char: str = "*") -> str:
    """Replace ``text[start:end]`` with ``char``, one per code point, and return the result.

    The range is clamped: a negative ``start`` counts as 0 (it does not count from the
    end) and ``end`` past the length counts as the length. An empty range
    (``start >= end`` after clamping) returns ``text`` unchanged::

        mask("4111111111111111", 0, 12)   # "************1111"
        mask("secret", 0, 3, "X")         # "XXXret"

    ``char`` must be exactly one code point, so the result is as long as ``text``;
    anything else raises ``ValueError``.
    """
    if len(char) != 1:
        raise ValueError(f"char must be a single character, got {char!r}")
    start = max(start, 0)
    end = min(end, len(text))
    if start >= end:
        return text
    return text[:start] + char * (end - start) + text[end:]


def plural(word: str, count: int, plural: str | None = None) -> str:
    """Return ``word`` when ``count`` is 1, else ``plural``, or ``word + "s"`` if none is given.

    Only a count of exactly 1 is singular, so 0 and negative counts get the plural::

        plural("item", 1)             # "item"
        plural("item", 0)             # "items"
        plural("box", 2, "boxes")     # "boxes"

    This adds an ``s`` and nothing smarter: irregular words need an explicit ``plural``.
    """
    if count == 1:
        return word
    return word + "s" if plural is None else plural
