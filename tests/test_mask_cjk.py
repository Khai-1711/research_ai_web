"""Kiểm thử che danh tính @handle cạnh chữ CJK và nhấn mạnh Markdown bằng "_".

Covers: `app.judge.mask_handles_in_text` — chữ Hangul/Han/Kana kề handle Latinh không
được chặn việc khớp; handle có mép CJK chỉ tách khỏi chữ CJK khi có "@" tường minh;
một hoặc nhiều "_" emphasis không chặn; alias đã chèn không bị handle khác quét lại.
"""

from __future__ import annotations

import unicodedata

from app.judge import mask_handles_in_text

# --- CJK neighbour next to a Latin handle ----------------------------------


def test_cjk_neighbour_does_not_block_latin_handle():
    alias_map = {"Alpha": "Ứng viên A"}
    samples = [
        (" @Alpha는", " Ứng viên A는"),
        ("Alpha가 말했다", "Ứng viên A가 말했다"),
        (" @Alpha认为", " Ứng viên A认为"),
        ("认为Alpha很好", "认为Ứng viên A很好"),
        ("アルファ @Alpha", "アルファ Ứng viên A"),
        ("アルファAlpha", "アルファỨng viên A"),
    ]
    for text, expected in samples:
        masked = mask_handles_in_text(text, alias_map)
        assert masked == expected, text
        assert "Alpha" not in masked, text


# --- CJK handle edge -------------------------------------------------------


def test_cjk_handle_needs_explicit_at_to_split_from_cjk_text():
    alias_map = {"비평가": "Ứng viên A"}
    masked = mask_handles_in_text(" @비평가는", alias_map)
    assert masked == " Ứng viên A는"
    assert "비평가" not in masked
    assert mask_handles_in_text("비평가들", alias_map) == "비평가들"


def test_longer_cjk_handle_wins_over_shorter_one():
    alias_map = {"비평": "Ứng viên A", "비평가": "Ứng viên B"}
    assert mask_handles_in_text(" @비평가는", alias_map) == " Ứng viên B는"


# --- Underscore emphasis ---------------------------------------------------


def test_underscore_emphasis_does_not_block_and_is_preserved():
    alias_map = {"Alpha": "Ứng viên A"}
    assert mask_handles_in_text("_ @Alpha_", alias_map) == "_ Ứng viên A_"
    assert mask_handles_in_text("__Alpha__", alias_map) == "__Ứng viên A__"
    assert mask_handles_in_text("_Alpha_,", alias_map) == "_Ứng viên A_,"


def test_underscore_followed_by_word_char_still_blocks():
    alias_map = {"Alpha": "Ứng viên A"}
    assert mask_handles_in_text("Alpha_2", alias_map) == "Alpha_2"
    assert mask_handles_in_text("x_Alpha", alias_map) == "x_Alpha"
    assert mask_handles_in_text("_Alpha_2", alias_map) == "_Alpha_2"


# --- Unchanged behaviour ---------------------------------------------------


def test_longer_words_and_combining_marks_stay_unmasked():
    alias_map = {"Alpha": "Ứng viên A"}
    assert mask_handles_in_text("AlphaBeta", alias_map) == "AlphaBeta"
    assert mask_handles_in_text("xAlpha", alias_map) == "xAlpha"
    assert mask_handles_in_text("Alphaế", alias_map) == "Alphaế"
    nfd = "Alpha" + unicodedata.lookup("COMBINING ACUTE ACCENT")
    assert mask_handles_in_text(nfd, alias_map) == nfd


def test_case_insensitive_and_literal_alias():
    assert mask_handles_in_text(" @ALPHA và _alpha_", {"Alpha": "Ứng viên A"}) == (
        " Ứng viên A và _Ứng viên A_"
    )
    assert mask_handles_in_text("_@Alpha_", {"Alpha": "C:\\1\\tmp \\g<0>"}) == "_C:\\1\\tmp \\g<0>_"


def test_alias_is_never_masked_again_by_another_handle():
    alias_map = {"Alpha": "Ứng viên A", "A": "Ứng viên B"}
    masked = mask_handles_in_text(" @Alpha và @A", alias_map)
    assert masked == " Ứng viên A và Ứng viên B"
