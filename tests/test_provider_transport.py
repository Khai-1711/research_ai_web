"""Kiểm thử tầng vận chuyển provider: API key không lọt vào URL/thông báo lỗi,
và câu trả lời sai định dạng từ upstream phải thành `BridgeCallError`.

Provider transport hardening: keys stay out of URLs and error text; malformed
upstream answers surface as BridgeCallError. Offline via httpx.MockTransport.
"""

from __future__ import annotations

import asyncio
import json
import traceback
from urllib.parse import quote, quote_plus

import httpx
import pytest

from app import providers
from app.bridge import AdapterResult, BridgeCallError

FAKE_KEY = "AIzaSyFAKE-KEY-0123456789_do-not-leak"
WEIRD_KEY = "sk-fake key+1/2=secret"

GEMINI_OK = {"candidates": [{"content": {"parts": [{"text": "  Hello Gemini  "}]}}]}
OPENAI_OK = {"model": "gpt-fake", "choices": [{"message": {"content": "Hello OpenAI"}}]}

# Captured once at import time: installing a second mock transport inside the same test
# must not wrap an already-patched factory (that would keep serving the first handler).
_REAL_ASYNC_CLIENT = httpx.AsyncClient


def _install_transport(monkeypatch: pytest.MonkeyPatch, handler) -> None:
    """Patch httpx.AsyncClient so every client built in app.providers uses MockTransport."""

    def factory(*args, **kwargs):
        kwargs.pop("transport", None)
        return _REAL_ASYNC_CLIENT(*args, transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(providers.httpx, "AsyncClient", factory)


def _gemini(monkeypatch, handler, *, api_key=FAKE_KEY, base_url="https://gemini.test/v1beta") -> AdapterResult:
    _install_transport(monkeypatch, handler)
    return asyncio.run(
        providers._call_gemini_official_api(
            base_url=base_url,
            api_key=api_key,
            model="gemini-fake",
            system_instruction="sys",
            user_prompt="hi",
            lane_label="Lane",
        )
    )


def _openai(monkeypatch, handler, *, api_key=FAKE_KEY, base_url="https://oai.test/v1") -> AdapterResult:
    _install_transport(monkeypatch, handler)
    return asyncio.run(
        providers._call_openai_compat_api(
            base_url=base_url,
            api_key=api_key,
            model="gpt-fake",
            system_instruction="sys",
            user_prompt="hi",
            lane_label="Lane",
        )
    )


def _call(monkeypatch, handler, kind: str, **kwargs):
    return (_gemini if kind == "gemini" else _openai)(monkeypatch, handler, **kwargs)


def _raise_message(monkeypatch, handler, kind: str, **kwargs) -> str:
    with pytest.raises(BridgeCallError) as info:
        _call(monkeypatch, handler, kind, **kwargs)
    return str(info.value)


# --------------------------------------------------------------------------- #
# 1. Key transport: header only, never a query parameter
# --------------------------------------------------------------------------- #


def test_gemini_sends_key_only_in_header(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["query"] = request.url.query
        seen["params"] = dict(request.url.params)
        seen["key_header"] = request.headers.get("x-goog-api-key")
        seen["auth_header"] = request.headers.get("authorization")
        return httpx.Response(200, json=GEMINI_OK)

    res = _gemini(monkeypatch, handler)

    assert seen["key_header"] == FAKE_KEY
    assert seen["auth_header"] is None
    assert "key" not in seen["params"]
    assert not seen["query"]
    assert FAKE_KEY not in seen["url"]
    assert seen["url"] == "https://gemini.test/v1beta/models/gemini-fake:generateContent"
    assert isinstance(res, AdapterResult)
    assert res.text == "Hello Gemini"
    assert res.model_used == "gemini-fake"
    assert res.lane_id == "api:Lane"
    assert res.lane_source == "api"


def test_openai_sends_key_only_in_authorization_header(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth_header"] = request.headers.get("authorization")
        return httpx.Response(200, json=OPENAI_OK)

    res = _openai(monkeypatch, handler)

    assert seen["auth_header"] == f"Bearer {FAKE_KEY}"
    assert FAKE_KEY not in seen["url"]
    assert seen["url"] == "https://oai.test/v1/chat/completions"
    assert res.text == "Hello OpenAI"
    assert res.model_used == "gpt-fake"


def test_valid_answers_are_unchanged(monkeypatch):
    def gemini_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "a"}, {"text": "b"}]}}]})

    def openai_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "model": "served-model",
                "choices": [{"message": {"content": [{"text": "x "}, {"text": "y"}]}}],
            },
        )

    gemini_res = _gemini(monkeypatch, gemini_handler)
    openai_res = _openai(monkeypatch, openai_handler)

    assert gemini_res.text == "ab"
    assert gemini_res.raw_prompt == "sys\n\nhi"
    assert openai_res.text == "x y"
    assert openai_res.model_used == "served-model"


# --------------------------------------------------------------------------- #
# 2. Connection errors: scrubbed text, no chained cause carrying the key
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("kind", ["gemini", "openai"])
def test_connection_error_scrubs_key_and_hides_cause(monkeypatch, kind):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"dial failed while requesting ?key={FAKE_KEY}", request=request)

    with pytest.raises(BridgeCallError) as info:
        _call(monkeypatch, handler, kind)

    message = str(info.value)
    assert FAKE_KEY not in message
    assert "key=***" in message
    assert info.value.__cause__ is None
    assert info.value.__suppress_context__ is True
    rendered = "".join(traceback.format_exception(type(info.value), info.value, info.value.__traceback__))
    assert FAKE_KEY not in rendered


def test_openai_base_url_key_scrubbed_from_connection_error(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("dial failed", request=request)

    message = _raise_message(
        monkeypatch,
        handler,
        "openai",
        base_url=f"https://oai.test?api_key={FAKE_KEY}",
    )

    assert FAKE_KEY not in message
    assert "api_key=***" in message


# --------------------------------------------------------------------------- #
# 3. Non-200 bodies: scrub before truncating
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("kind", ["gemini", "openai"])
def test_non_200_body_scrubs_raw_and_query_key(monkeypatch, kind):
    body = json.dumps({"error": {"message": f"invalid {FAKE_KEY}, see ?key={FAKE_KEY}"}})

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text=body)

    message = _raise_message(monkeypatch, handler, kind)

    assert FAKE_KEY not in message
    assert "key=***" in message
    assert message.count("***") >= 2
    assert "401" in message


@pytest.mark.parametrize("kind", ["gemini", "openai"])
def test_key_straddling_truncation_edge_cannot_leak(monkeypatch, kind):
    cut = 240 - len(FAKE_KEY) // 2
    body = "x" * cut + FAKE_KEY + "y" * 80

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text=body)

    message = _raise_message(monkeypatch, handler, kind)

    assert FAKE_KEY not in message
    assert FAKE_KEY[:10] not in message
    assert FAKE_KEY[-10:] not in message
    assert "***" in message
    assert len(message) < 240 + 60


@pytest.mark.parametrize("kind", ["gemini", "openai"])
def test_key_beyond_truncation_window_is_scrubbed_not_cut(monkeypatch, kind):
    body = "x" * 400 + FAKE_KEY

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text=body)

    message = _raise_message(monkeypatch, handler, kind)

    assert FAKE_KEY not in message
    assert FAKE_KEY[:10] not in message


@pytest.mark.parametrize("kind", ["gemini", "openai"])
def test_url_encoded_key_is_scrubbed(monkeypatch, kind):
    encoded = quote(WEIRD_KEY, safe="")
    plus_encoded = quote_plus(WEIRD_KEY)
    body = f"denied for {encoded} / {plus_encoded} / raw {WEIRD_KEY}"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text=body)

    message = _raise_message(monkeypatch, handler, kind, api_key=WEIRD_KEY)

    assert WEIRD_KEY not in message
    assert encoded not in message
    assert plus_encoded not in message
    assert "***" in message


@pytest.mark.parametrize("kind", ["gemini", "openai"])
def test_empty_key_does_not_corrupt_message(monkeypatch, kind):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text="upstream said no")

    message = _raise_message(monkeypatch, handler, kind, api_key="")

    assert message.endswith("upstream said no")
    assert "***" not in message
    assert "400" in message


def test_scrub_secret_unit_behaviour():
    assert providers._scrub_secret("no secrets here", "") == "no secrets here"
    assert providers._scrub_secret("plain body", FAKE_KEY) == "plain body"
    assert providers._scrub_secret(f"leak {FAKE_KEY}", FAKE_KEY) == "leak ***"
    assert providers._scrub_secret("key=abc&other=1", "") == "key=***&other=1"
    assert providers._scrub_secret("monkey=1", "") == "monkey=1"
    assert providers._scrub_secret(None, FAKE_KEY) == ""


# --------------------------------------------------------------------------- #
# 4. Malformed 200 answers must raise BridgeCallError only
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("body", ["<html>gateway error</html>", "", "not json at all", "{broken"])
def test_non_json_200_body_raises_bridge_error(monkeypatch, body):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=body)

    for kind in ("gemini", "openai"):
        message = _raise_message(monkeypatch, handler, kind)
        assert message


GEMINI_BAD_JSON = [
    [],
    "just a string",
    None,
    42,
    {"candidates": {}},
    {"candidates": "nope"},
    {"candidates": 0},
    {"candidates": ["not-an-object"]},
    {"candidates": [None]},
    {"candidates": [{"content": "oops"}]},
    {"candidates": [{"content": []}]},
    {"candidates": [{"content": {"parts": "oops"}}]},
    {"candidates": [{"content": {"parts": {}}}]},
]

OPENAI_BAD_JSON = [
    [],
    "just a string",
    None,
    42,
    {"choices": {}},
    {"choices": "nope"},
    {"choices": 0},
    {"choices": ["not-an-object"]},
    {"choices": [None]},
    {"choices": [{"message": "oops"}]},
    {"choices": [{"message": []}]},
    {"choices": [{}]},
]


@pytest.mark.parametrize("payload", GEMINI_BAD_JSON)
def test_gemini_bad_shape_raises_bridge_error(monkeypatch, payload):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with pytest.raises(BridgeCallError):
        _gemini(monkeypatch, handler)


@pytest.mark.parametrize("payload", OPENAI_BAD_JSON)
def test_openai_bad_shape_raises_bridge_error(monkeypatch, payload):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with pytest.raises(BridgeCallError):
        _openai(monkeypatch, handler)


@pytest.mark.parametrize("kind", ["gemini", "openai"])
def test_empty_but_well_formed_answer_still_bridge_error(monkeypatch, kind):
    payload = (
        {"candidates": [{"content": {"parts": []}}]}
        if kind == "gemini"
        else {"choices": [{"message": {"content": "   "}}]}
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with pytest.raises(BridgeCallError):
        _call(monkeypatch, handler, kind)
