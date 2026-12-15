import pytest

from py_common.text import mask, plural, slugify, truncate


class TestSlugify:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("Hello World", "hello-world"),
            ("Héllo, Wörld!", "hello-world"),
            ("Café & Résumé", "cafe-resume"),
            ("  --a__b--  ", "a-b"),
            ("  Multiple   Spaces  ", "multiple-spaces"),
            ("already-a-slug", "already-a-slug"),
            ("v1.2.3", "v1-2-3"),
            ("ＦＵＬＬ　ｗｉｄｔｈ", "full-width"),  # NFKD folds full-width forms
            ("ﬁne", "fine"),  # ligature
            ("İstanbul", "istanbul"),  # dotted capital I
            ("", ""),
            ("   ", ""),
            ("!!!", ""),
        ],
    )
    def test_cases(self, text: str, expected: str) -> None:
        assert slugify(text) == expected

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("Straße", "stra-e"),
            ("Smørrebrød", "sm-rrebr-d"),
            ("ß", ""),
            ("Łódź", "odz"),
        ],
    )
    def test_letters_nfkd_cannot_split_act_as_separators(self, text: str, expected: str) -> None:
        assert slugify(text) == expected

    @pytest.mark.parametrize("text", ["日本語", "Привет", "مرحبا", "😀"])
    def test_other_scripts_are_dropped_entirely(self, text: str) -> None:
        assert slugify(text) == ""

    def test_cjk_between_ascii_words_is_a_separator(self) -> None:
        assert slugify("tokyo 東京 2026") == "tokyo-2026"

    @pytest.mark.parametrize(
        ("sep", "expected"), [("_", "a_b_c"), ("", "abc"), ("--", "a--b--c"), (".", "a.b.c")]
    )
    def test_custom_sep(self, sep: str, expected: str) -> None:
        assert slugify("A, b; C", sep=sep) == expected

    def test_sep_is_not_left_at_the_edges(self) -> None:
        assert slugify("  -- a --  ", sep="_") == "a"

    def test_idempotent(self) -> None:
        once = slugify("Héllo, Wörld! 123")
        assert slugify(once) == once


class TestTruncate:
    @pytest.mark.parametrize(
        ("text", "max_len", "expected"),
        [
            ("hello world", 8, "hello w…"),
            ("hello", 5, "hello"),  # exactly the length
            ("hello", 10, "hello"),
            ("hello world", 1, "…"),
            ("hello world", 0, ""),
            ("hello world", -3, ""),
            ("", 0, ""),
            ("", 5, ""),
            ("café au lait", 6, "café …"),
            ("éééééé", 4, "ééé…"),
        ],
    )
    def test_cases(self, text: str, max_len: int, expected: str) -> None:
        assert truncate(text, max_len) == expected

    def test_custom_ellipsis(self) -> None:
        assert truncate("hello world", 8, ellipsis="...") == "hello..."

    def test_empty_ellipsis_just_cuts(self) -> None:
        assert truncate("hello world", 5, ellipsis="") == "hello"

    @pytest.mark.parametrize(
        ("max_len", "expected"), [(1, "."), (2, ".."), (3, "..."), (4, "h...")]
    )
    def test_never_exceeds_max_len_when_ellipsis_is_longer(
        self, max_len: int, expected: str
    ) -> None:
        result = truncate("hello world", max_len, ellipsis="...")
        assert result == expected
        assert len(result) <= max_len

    @pytest.mark.parametrize("max_len", range(-1, 15))
    @pytest.mark.parametrize("ellipsis", ["", "…", "...", "[more text]"])
    def test_length_invariant(self, max_len: int, ellipsis: str) -> None:
        assert len(truncate("hello world", max_len, ellipsis=ellipsis)) <= max(max_len, 0)

    def test_counts_code_points_not_graphemes(self) -> None:
        # "e" + combining acute is two code points; the cut lands between them.
        assert truncate("ééé", 3) == "é…"


class TestMask:
    @pytest.mark.parametrize(
        ("text", "start", "end", "expected"),
        [
            ("4111111111111111", 0, 12, "************1111"),
            ("1234567890", 0, 4, "****567890"),
            ("1234567890", 6, 10, "123456****"),
            ("1234567890", -5, 4, "****567890"),  # negative start counts as 0
            ("1234567890", 6, 99, "123456****"),  # end past the length
            ("1234567890", -3, 99, "**********"),
            ("1234567890", 4, 4, "1234567890"),  # empty range
            ("1234567890", 6, 2, "1234567890"),  # start >= end
            ("1234567890", 20, 30, "1234567890"),  # range entirely past the end
            ("1234567890", 0, -1, "1234567890"),
            ("", 0, 5, ""),
            ("héllo", 1, 3, "h**lo"),
        ],
    )
    def test_cases(self, text: str, start: int, end: int, expected: str) -> None:
        assert mask(text, start, end) == expected

    def test_custom_char(self) -> None:
        assert mask("secret", 0, 3, "X") == "XXXret"

    def test_keeps_length(self) -> None:
        assert len(mask("1234567890", 2, 7)) == 10

    @pytest.mark.parametrize("char", ["", "**"])
    def test_char_must_be_one_character(self, char: str) -> None:
        with pytest.raises(ValueError, match="single character"):
            mask("secret", 0, 3, char)


class TestPlural:
    @pytest.mark.parametrize(
        ("count", "expected"),
        [(0, "items"), (1, "item"), (2, "items"), (-1, "items"), (100, "items")],
    )
    def test_default_plural(self, count: int, expected: str) -> None:
        assert plural("item", count) == expected

    @pytest.mark.parametrize(("count", "expected"), [(0, "boxes"), (1, "box"), (2, "boxes")])
    def test_explicit_plural(self, count: int, expected: str) -> None:
        assert plural("box", count, "boxes") == expected

    def test_explicit_empty_plural_is_used(self) -> None:
        assert plural("item", 2, "") == ""
