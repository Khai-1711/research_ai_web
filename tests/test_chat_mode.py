"""Kiểm thử chế độ Trò chuyện (mode="chat"): prompt nhẹ, không ảnh hưởng chế độ Nghiên cứu,
và tin nhắn chat bị loại khỏi Trọng tài / kiểm chứng mức câu."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.bridge import BridgeClient
from app.config import Settings
from app.main import create_app
from app.prompts import build_perspective_prompts, normalize_composer_mode
from app.verifier import collect_cited_claims

PERSPECTIVE = {
    "id": "p1",
    "handle": "Nghiên_cứu",
    "name": "Nghiên cứu",
    "rolePrompt": "VAI_TRO_DAC_BIET_TIM_TAI_LIEU",
    "tags": ["research"],
}
SOURCES = [{"id": "S1", "origin": "arXiv", "title": "Paper 1", "excerpt": "RAG giảm ảo giác 30%."}]
HISTORY = [
    {"senderType": "user", "content": "Chào mọi người", "round": 0},
    {"senderType": "ai", "handle": "Phản_biện", "content": "Chào bạn, mình là Phản biện!", "round": 0},
]


def _build(**overrides):
    kwargs = dict(
        perspective=PERSPECTIVE,
        prompt="chào 2 bạn",
        sources=SOURCES,
        round_num=0,
        conversation_history=HISTORY,
        peer_messages=[],
        detail_mode="deep",
    )
    kwargs.update(overrides)
    return build_perspective_prompts(**kwargs)


def test_normalize_composer_mode_defaults_to_research():
    assert normalize_composer_mode("chat") == "chat"
    assert normalize_composer_mode(" CHAT ") == "chat"
    for val in (None, "", "research", "deep", "xyz"):
        assert normalize_composer_mode(val) == "research"


def test_chat_prompt_is_light_keeps_persona_language_and_history():
    system, user, use_deep = _build(mode="chat")
    assert use_deep is False
    # Giữ persona
    assert "@Nghiên_cứu" in system and "(Nghiên cứu)" in system
    assert "VAI_TRO_DAC_BIET_TIM_TAI_LIEU" in system
    # Giữ quy tắc ngôn ngữ
    assert "NGÔN NGỮ TRẢ LỜI BẮT BUỘC" in system
    # Không ép "Kết luận:" / tiêu đề / độ dài hồ sơ chuyên sâu
    assert "PHẢI bắt đầu bằng" not in system
    assert "KHÔNG cần mở đầu bằng dòng \"Kết luận:\"" in system
    assert "500–1500" not in system and "130–230" not in system
    assert "##/###" not in system
    # Không bịa [S#]
    assert "không bịa mã [S#]" in system
    # Có lịch sử hội thoại và nguồn đính kèm
    assert "Chào bạn, mình là Phản biện!" in user
    assert "[S1]" in user
    assert user.rstrip().endswith("chào 2 bạn")


def test_chat_prompt_without_sources_omits_source_block():
    _system, user, _ = _build(mode="chat", sources=[], conversation_history=[])
    assert "NGUỒN ĐÍNH KÈM" not in user
    assert "chào 2 bạn" in user


def test_research_prompt_unchanged_when_mode_omitted_or_research():
    baseline = _build()
    assert _build(mode="research") == baseline
    assert _build(mode="") == baseline
    assert _build(mode="unknown") == baseline
    system, _user, use_deep = baseline
    assert use_deep is True
    assert "PHẢI bắt đầu bằng tiền tố tóm tắt kết luận" in system
    std = _build(detail_mode="standard")
    assert "130–230 từ" in std[0]


def _fake_bridge(captured: list[str], reply: str) -> BridgeClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/chat/completions":
            payload = json.loads(request.content.decode("utf-8"))
            captured.append(str(payload["messages"][0]["content"]))
            return httpx.Response(200, json={"choices": [{"message": {"content": reply}}]})
        return httpx.Response(404)

    return BridgeClient("http://bridge.test", transport=httpx.MockTransport(handler))


def test_perspective_endpoint_accepts_chat_mode(tmp_path: Path):
    captured: list[str] = []
    bridge = _fake_bridge(captured, "Chào bạn! Hôm nay bạn muốn bàn chuyện gì?")
    cfg = Settings(data_dir=tmp_path / "rooms", dist_dir=tmp_path / "dist")
    client = TestClient(create_app(cfg, bridge_client=bridge))

    body = {
        "perspective": PERSPECTIVE,
        "prompt": "chào 2 bạn",
        "sources": [],
        "round": 0,
        "detailMode": "deep",
    }
    res = client.post("/api/ai/perspective", json={**body, "mode": "chat"})
    assert res.status_code == 200
    data = res.json()
    assert data["content"].startswith("Chào bạn!")
    assert data["provenance"]["mode"] == "chat"
    assert data["provenance"]["detailMode"] is None
    sent_chat = captured[-1]
    assert "QUY TẮC TRÒ CHUYỆN" in sent_chat
    assert "PHẢI bắt đầu bằng tiền tố tóm tắt kết luận" not in sent_chat

    # Không gửi mode → vẫn là chế độ Nghiên cứu như cũ
    res2 = client.post("/api/ai/perspective", json=body)
    assert res2.status_code == 200
    assert res2.json()["provenance"]["mode"] == "research"
    sent_research = captured[-1]
    assert "PHẢI bắt đầu bằng tiền tố tóm tắt kết luận" in sent_research
    assert "QUY TẮC TRÒ CHUYỆN" not in sent_research


def test_collect_cited_claims_ignores_chat_messages():
    messages = [
        {"senderType": "ai", "handle": "A", "content": "RAG giảm ảo giác 30% [S1].", "round": 0},
        {"senderType": "ai", "handle": "B", "content": "Đúng vậy, RAG giúp ích nhiều [S1].", "round": 1, "mode": "chat"},
    ]
    claims = collect_cited_claims(messages, SOURCES)
    assert [c["handle"] for c in claims] == ["A"]
    assert collect_cited_claims([messages[1]], SOURCES) == []


def _judge_reply() -> str:
    return json.dumps(
        {
            "executiveSummary": "Tổng kết.",
            "consensus": [],
            "contradictions": [],
            "gaps": [],
            "openDebates": [],
            "scores": [
                {"label": "Ứng viên A", "evidence": 8, "logic": 8, "rebuttal": 8, "summary": "Tốt", "citations": ["S1"]},
            ],
        },
        ensure_ascii=False,
    )


def test_judge_ignores_chat_mode_messages(tmp_path: Path):
    captured: list[str] = []
    bridge = _fake_bridge(captured, _judge_reply())
    cfg = Settings(data_dir=tmp_path / "rooms", dist_dir=tmp_path / "dist")
    client = TestClient(create_app(cfg, bridge_client=bridge))

    res = client.post(
        "/api/ai/synthesize",
        json={
            "roomTitle": "Phòng thử",
            "judgeRuns": 1,
            "claimCheck": False,
            "perspectives": [
                {"id": "p1", "handle": "Nghiên_cứu", "colorIndex": 0},
                {"id": "p2", "handle": "Phản_biện", "colorIndex": 1},
            ],
            "messages": [
                {"senderType": "user", "content": "CAU_HOI_NGHIEN_CUU", "round": 0},
                {"senderType": "ai", "handle": "Nghiên_cứu", "content": "Kết luận: RAG tốt [S1].", "round": 0},
                {"senderType": "user", "content": "LOI_CHAO_TRO_CHUYEN", "round": 1, "mode": "chat"},
                {"senderType": "ai", "handle": "Phản_biện", "content": "TRA_LOI_TRO_CHUYEN", "round": 1, "mode": "chat"},
            ],
            "sources": SOURCES,
        },
    )
    assert res.status_code == 200
    sent = captured[0]
    assert "CAU_HOI_NGHIEN_CUU" in sent
    assert "LOI_CHAO_TRO_CHUYEN" not in sent
    assert "TRA_LOI_TRO_CHUYEN" not in sent
    handles = [r["handle"] for r in res.json()["report"]["rubric"]]
    assert handles == ["Nghiên_cứu"]


def test_judge_rejects_when_only_chat_messages(tmp_path: Path):
    captured: list[str] = []
    bridge = _fake_bridge(captured, _judge_reply())
    cfg = Settings(data_dir=tmp_path / "rooms", dist_dir=tmp_path / "dist")
    client = TestClient(create_app(cfg, bridge_client=bridge))
    res = client.post(
        "/api/ai/synthesize",
        json={
            "messages": [
                {"senderType": "user", "content": "chào", "round": 0, "mode": "chat"},
                {"senderType": "ai", "handle": "Phản_biện", "content": "chào bạn", "round": 0, "mode": "chat"},
            ],
            "perspectives": [{"id": "p2", "handle": "Phản_biện"}],
            "sources": [],
        },
    )
    assert res.status_code == 400
    assert captured == []
