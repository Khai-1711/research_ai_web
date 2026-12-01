"""Kiểm thử khớp văn bản: che danh tính @handle và gợi ý từ khóa học thuật.

Covers: `app.judge.mask_handles_in_text` (handle đứng cạnh ký tự không phải word char,
không cắt từ dài hơn kể cả khi có dấu thanh ghép, alias chứa "\\1" được chèn nguyên văn)
and `app.research.normalize_academic_query` (trigger chỉ khớp theo từ/cụm từ trọn vẹn).
"""

from __future__ import annotations

import unicodedata

from app.judge import mask_handles_in_text
from app.research import normalize_academic_query

# --- mask_handles_in_text --------------------------------------------------


def test_mask_handle_next_to_markdown_and_quote_marks():
    alias_map = {"Alpha": "Ứng viên A"}
    samples = [
        "** @Alpha**",
        "**@Alpha**",
        "> @Alpha nói",
        "- @Alpha",
        "`@Alpha`",
        "| @Alpha |",
        "“@Alpha”",
        "‘Alpha’",
        "@Alpha、@Alpha",
        "「Alpha」",
        "(@Alpha)",
        "[@Alpha]",
    ]
    for text in samples:
        masked = mask_handles_in_text(text, alias_map)
        assert "Alpha" not in masked, text
        assert "Ứng viên A" in masked, text


def test_mask_handle_without_at_sign_and_case_insensitive():
    alias_map = {"Alpha": "Ứng viên A"}
    assert mask_handles_in_text("Alpha dẫn [S1]", alias_map) == "Ứng viên A dẫn [S1]"
    assert mask_handles_in_text("ALPHA và alpha", alias_map) == "Ứng viên A và Ứng viên A"
    assert mask_handles_in_text("foo@Alpha", alias_map) == "foo@Ứng viên A"


def test_mask_never_touches_longer_words_or_handles():
    alias_map = {"Alpha": "Ứng viên A"}
    assert mask_handles_in_text("Alpha_2 và AlphaBeta", alias_map) == "Alpha_2 và AlphaBeta"

    both = {"Alpha": "Ứng viên A", "Alpha_2": "Ứng viên B"}
    assert mask_handles_in_text("Alpha_2 phản bác Alpha", both) == "Ứng viên B phản bác Ứng viên A"

    vi = {"Kỹ_thuật": "Ứng viên A"}
    assert mask_handles_in_text("Kỹ_thuật_2", vi) == "Kỹ_thuật_2"
    assert mask_handles_in_text("@Kỹ_thuật: ổn", vi) == "Ứng viên A: ổn"


def test_mask_skips_handle_followed_by_combining_mark():
    alias_map = {"Hoa": "Ứng viên A"}
    nfd_word = unicodedata.normalize("NFD", "Hoàng nói")  # "Hoa" + U+0300 + "ng nói"
    assert "\u0300" in nfd_word
    assert mask_handles_in_text(nfd_word, alias_map) == nfd_word
    assert mask_handles_in_text("Hoa nói", alias_map) == "Ứng viên A nói"


def test_mask_inserts_alias_literally():
    alias_map = {"Alpha": "C:\\1\\tmp \\g<0>"}
    masked = mask_handles_in_text("Theo @Alpha thì đúng", alias_map)
    assert masked == "Theo C:\\1\\tmp \\g<0> thì đúng"


# --- normalize_academic_query ---------------------------------------------


def test_no_ai_hint_inside_unrelated_words():
    for query in (
        "resistance training in older adults",
        "email marketing",
        "maintain brain health",
    ):
        normalized = normalize_academic_query(query).lower()
        assert "artificial" not in normalized, query
        assert "intelligence" not in normalized, query
        assert "large language model" not in normalized, query


def test_ai_hint_for_real_ai_queries():
    assert "artificial" in normalize_academic_query("trí tuệ nhân tạo trong y tế").lower()
    assert "clinical" in normalize_academic_query("trí tuệ nhân tạo trong y tế").lower()
    assert "artificial" in normalize_academic_query("AI in education").lower()
    assert "artificial" in normalize_academic_query("LLM agents").lower()


def test_ai_hint_matches_next_to_punctuation():
    assert "artificial" in normalize_academic_query("AI, tóm tắt giúp tôi").lower()
    assert "artificial" in normalize_academic_query("(LLM)").lower()


def test_multi_word_vietnamese_trigger_still_matches():
    normalized = normalize_academic_query("Hãy nghiên cứu về thị trường chứng khoán").lower()
    assert "stock" in normalized
    assert "finance" in normalized
