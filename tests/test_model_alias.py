"""Phòng cũ lưu tên model "Tự động" theo tiếng Việt vẫn phải gửi đúng tên chuẩn cho Bridge."""
import json

import httpx
import pytest

from app.bridge import BridgeClient, canonical_bridge_model


def test_canonical_bridge_model():
    assert canonical_bridge_model("gemini-tự-động") == "gemini-auto"
    assert canonical_bridge_model("gemini-auto") == "gemini-auto"
    assert canonical_bridge_model("gemini-neon") == "gemini-neon"
    assert canonical_bridge_model("") == ""


@pytest.mark.asyncio
async def test_legacy_auto_name_is_sent_canonical_and_not_flagged_as_fallback():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen["model"] = body["model"]
        return httpx.Response(
            200,
            json={
                "model": "gemini-auto",
                "choices": [{"message": {"role": "assistant", "content": "OK"}}],
            },
            headers={"X-Gateway-Lane": "acc2"},
        )

    client = BridgeClient("http://127.0.0.1:11000", transport=httpx.MockTransport(handler), max_retries=0)
    res = await client.chat_stateless(
        system_instruction="sys", user_prompt="hi", model="gemini-tự-động"
    )
    assert seen["model"] == "gemini-auto"
    assert res.model_used == "gemini-auto"
    assert res.fallback_from is None
