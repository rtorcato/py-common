import json
from html.parser import HTMLParser

import pytest

from py_common.htmljson import script_json

HOSTILE = "</script><!--<script>alert(1)</script>-->&amp;     >"
FORBIDDEN = ["<", ">", "&", "</script", "<!--", " ", " "]


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        0,
        -17,
        3.5,
        "",
        "plain",
        "é ü 日本語 🙂",
        [],
        {},
        [1, "two", [3, {"four": None}]],
        {"a": {"b": [1, 2, {"c": "d"}]}, "n": 1.25, "ok": False},
        {HOSTILE: HOSTILE},
        [HOSTILE, {"nested": [HOSTILE]}],
    ],
)
def test_round_trips(value: object) -> None:
    assert json.loads(script_json(value)) == value


def test_non_ascii_stays_literal() -> None:
    assert script_json("é") == '"é"'
    assert script_json({"é": "日本語"}) == '{"é": "日本語"}'


@pytest.mark.parametrize("char", ["<", ">", "&", " ", " "])
def test_each_special_character_is_escaped(char: str) -> None:
    out = script_json(f"a{char}b")
    assert char not in out
    assert json.loads(out) == f"a{char}b"


def test_expected_escape_sequences() -> None:
    assert script_json("<>&  ") == '"\\u003c\\u003e\\u0026\\u2028\\u2029"'


@pytest.mark.parametrize("forbidden", FORBIDDEN)
def test_output_never_contains_forbidden_text(forbidden: str) -> None:
    assert forbidden not in script_json({"key": HOSTILE, HOSTILE: [HOSTILE]})
    assert forbidden not in script_json({"key": HOSTILE, HOSTILE: [HOSTILE]}, indent=2)


def test_existing_backslash_escapes_are_not_confused() -> None:
    # A literal backslash followed by "u003c" must round-trip, not turn into "<".
    value = "\\u003c and \\\\"
    assert json.loads(script_json(value)) == value


def test_non_serialisable_raises_type_error() -> None:
    with pytest.raises(TypeError):
        script_json({"x": object()})
    with pytest.raises(TypeError):
        script_json({1, 2, 3})


def test_indent_is_passed_through() -> None:
    value = {"a": [1, 2], "b": "<x>"}
    assert "\n" not in script_json(value)
    assert script_json(value, indent=2).startswith('{\n  "a": [\n    1,')
    assert json.loads(script_json(value, indent=4)) == value
    expected = json.dumps(value, ensure_ascii=False, indent=2).replace("<", "\\u003c")
    assert script_json(value, indent=2) == expected.replace(">", "\\u003e")


def test_indent_is_keyword_only() -> None:
    with pytest.raises(TypeError):
        script_json({}, 2)  # type: ignore[call-arg]


class _ScriptCollector(HTMLParser):
    """Collects the text of every ``<script>`` element and counts the tags it sees."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.scripts: list[str] = []
        self.start_tags: list[str] = []
        self.comments = 0
        self._current: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.start_tags.append(tag)
        if tag == "script":
            self._current = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._current is not None:
            self.scripts.append("".join(self._current))
            self._current = None

    def handle_data(self, data: str) -> None:
        if self._current is not None:
            self._current.append(data)

    def handle_comment(self, data: str) -> None:
        self.comments += 1


@pytest.mark.parametrize("script_open", ["<script>", '<script type="application/json">'])
@pytest.mark.parametrize("indent", [None, 2])
def test_output_embeds_in_a_script_element(script_open: str, indent: int | None) -> None:
    value = {"title": HOSTILE, "items": [HOSTILE, 1, None], HOSTILE: "x"}
    out = script_json(value, indent=indent)
    page = f"<!doctype html><html><body>{script_open}{out}</script><p>after</p></body></html>"

    parser = _ScriptCollector()
    parser.feed(page)
    parser.close()

    assert parser.scripts == [out]
    assert parser.start_tags == ["html", "body", "script", "p"]
    assert parser.comments == 0
    assert json.loads(parser.scripts[0]) == value
