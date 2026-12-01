r"""Kiểm thử tính đúng đắn của Room API: chống trùng phòng, giữ `composerMode`, và không mất
event Flow khi viewer kết nối (subscribe TRƯỚC khi đọc lịch sử + khử trùng lặp theo `seq`).

Offline: không gọi Bridge, không mở stream vô hạn (điều khiển generator bằng
`request.is_disconnected` giả).
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.bridge import BridgeClient
from app.config import Settings
from app.main import create_app

EVENTS_PATH = "/api/rooms/{room_id}/events"

INVALID_IDS = ["lab.1", "lab-.1", "room 1", "phòng-1", "../etc", "id:1", "a/b", "a" * 65]
VALID_IDS = ["a", "A1", "room_1", "x" * 64, "-_", "123"]


def _make_app(tmp_path: Path):
    bridge = BridgeClient(
        "http://bridge.test",
        max_retries=0,
        transport=httpx.MockTransport(lambda request: httpx.Response(500, json={})),
    )
    cfg = Settings(data_dir=tmp_path / "rooms", dist_dir=tmp_path / "dist")
    return create_app(cfg, bridge_client=bridge)


def _room_dirs(tmp_path: Path) -> list[str]:
    root = tmp_path / "rooms"
    return sorted(p.name for p in root.iterdir() if p.is_dir())


def _iter_routes(routes):
    """Flatten the route table.

    FastAPI's `include_router` appends an `_IncludedRouter` wrapper (attribute
    `original_router`) instead of the flattened `APIRoute` objects, so a plain scan of
    `app.routes` sees no `/api/...` paths. Older versions store `APIRoute` directly and
    have no `original_router`, so they fall through unchanged.
    """
    for route in routes or []:
        included = getattr(route, "original_router", None)
        if included is not None:
            yield from _iter_routes(getattr(included, "routes", []))
        else:
            yield route


def _events_endpoint(app):
    seen: list[str] = []
    for route in _iter_routes(app.routes):
        endpoint = getattr(route, "endpoint", None)
        path = str(getattr(route, "path", "") or getattr(route, "path_format", "") or "")
        seen.append(path or type(route).__name__)
        if getattr(endpoint, "__name__", "") == "stream_room_events":
            return endpoint
        if path == EVENTS_PATH or path.endswith("/rooms/{room_id}/events"):
            return endpoint
    raise AssertionError(f"SSE events route not found; routes seen: {seen}")


class FakeRequest:
    """Scripted `is_disconnected`: mỗi phần tử là bool hoặc callable trả về bool.

    Hết kịch bản thì trả về True để generator kết thúc (không bao giờ treo).
    """

    def __init__(self, script):
        self._script = list(script)
        self.calls = 0

    async def is_disconnected(self) -> bool:
        self.calls += 1
        if not self._script:
            return True
        step = self._script.pop(0)
        return bool(step() if callable(step) else step)


async def _drain(app, room_id: str, script) -> list[str]:
    response = await _events_endpoint(app)(room_id=room_id, request=FakeRequest(script))
    return [frame async for frame in response.body_iterator]


def _run(app, room_id: str, script) -> list[str]:
    return asyncio.run(_drain(app, room_id, script))


def _parse(frames: list[str]) -> list[tuple[str, object]]:
    out: list[tuple[str, object]] = []
    for frame in frames:
        if frame.startswith(":"):
            continue
        lines = frame.strip().split("\n")
        out.append((lines[0].split(":", 1)[1].strip(), json.loads(lines[1].split("data:", 1)[1])))
    return out


def _publish(store, room_id: str, event: dict) -> None:
    """Fan-out giống `append_flow_event` nhưng giữ nguyên event (không gắn `seq`)."""
    for queue in list(store._subscribers.get(room_id, ())):
        queue.put_nowait(event)


# --- POST /api/rooms: id validation ---------------------------------------


@pytest.mark.parametrize("bad_id", INVALID_IDS)
def test_create_room_rejects_unsafe_id_and_writes_nothing(tmp_path: Path, bad_id: str):
    app = _make_app(tmp_path)
    client = TestClient(app)
    res = client.post("/api/rooms", json={"id": bad_id, "title": "X"})
    assert res.status_code == 400
    assert res.json()["error"]
    assert _room_dirs(tmp_path) == ["room-default"]


def test_colliding_ids_cannot_share_one_folder(tmp_path: Path):
    client = TestClient(_make_app(tmp_path))
    # safe_room_id("lab.1") == "lab1": without validation the dotted id silently
    # overwrites the room stored in folder "lab1".
    assert client.post("/api/rooms", json={"id": "lab1", "title": "Kept"}).status_code == 201
    assert client.post("/api/rooms", json={"id": "lab.1", "title": "Clash"}).status_code == 400
    assert client.get("/api/rooms/lab1").json()["room"]["title"] == "Kept"
    assert _room_dirs(tmp_path) == ["lab1", "room-default"]


@pytest.mark.parametrize("good_id", VALID_IDS)
def test_create_room_accepts_valid_id(tmp_path: Path, good_id: str):
    client = TestClient(_make_app(tmp_path))
    res = client.post("/api/rooms", json={"id": good_id, "title": "T"})
    assert res.status_code == 201
    assert res.json()["room"]["id"] == good_id


@pytest.mark.parametrize("body", [{}, {"id": ""}, {"id": None}, {"id": 0}])
def test_create_room_generates_id_when_absent(tmp_path: Path, body: dict):
    client = TestClient(_make_app(tmp_path))
    res = client.post("/api/rooms", json=body)
    assert res.status_code == 201
    rid = res.json()["room"]["id"]
    assert rid.startswith("room-") and rid[5:].isdigit()
    assert rid in _room_dirs(tmp_path)


def test_create_room_existing_valid_id_is_idempotent_overwrite(tmp_path: Path):
    client = TestClient(_make_app(tmp_path))
    first = client.post("/api/rooms", json={"id": "retry-1", "title": "A"})
    second = client.post("/api/rooms", json={"id": "retry-1", "title": "B"})
    assert (first.status_code, second.status_code) == (201, 201)
    assert second.json()["room"]["title"] == "B"
    assert client.get("/api/rooms/retry-1").json()["room"]["title"] == "B"


# --- POST/PATCH: body shape ------------------------------------------------


@pytest.mark.parametrize("raw", [b"[1, 2]", b'"just a string"', b"42", b"{not json"])
def test_create_room_rejects_non_object_or_invalid_json(tmp_path: Path, raw: bytes):
    client = TestClient(_make_app(tmp_path))
    res = client.post("/api/rooms", content=raw, headers={"Content-Type": "application/json"})
    assert res.status_code == 400
    assert res.json()["error"]
    assert _room_dirs(tmp_path) == ["room-default"]


@pytest.mark.parametrize("raw", [b"[1, 2]", b'"str"', b"{broken"])
def test_patch_room_rejects_non_object_or_invalid_json(tmp_path: Path, raw: bytes):
    client = TestClient(_make_app(tmp_path))
    assert client.post("/api/rooms", json={"id": "room-p"}).status_code == 201
    res = client.patch("/api/rooms/room-p", content=raw, headers={"Content-Type": "application/json"})
    assert res.status_code == 400
    assert res.json()["error"]
    assert client.get("/api/rooms/room-p").json()["room"]["title"] == "Phòng nghiên cứu mới"


def test_patch_room_merges_and_keeps_id(tmp_path: Path):
    client = TestClient(_make_app(tmp_path))
    client.post("/api/rooms", json={"id": "room-m", "title": "Old"})
    res = client.patch("/api/rooms/room-m", json={"title": "New", "id": "hijack"})
    assert res.status_code == 200
    assert res.json()["room"]["title"] == "New"
    assert res.json()["room"]["id"] == "room-m"
    assert client.patch("/api/rooms/nope", json={"title": "x"}).status_code == 404


# --- composerMode ----------------------------------------------------------


@pytest.mark.parametrize("mode", ["chat", "research"])
def test_composer_mode_is_persisted(tmp_path: Path, mode: str):
    client = TestClient(_make_app(tmp_path))
    room = client.post("/api/rooms", json={"id": f"room-{mode}", "composerMode": mode}).json()["room"]
    assert room["composerMode"] == mode
    assert client.get(f"/api/rooms/room-{mode}").json()["room"]["composerMode"] == mode


@pytest.mark.parametrize("mode", [None, "", "study", "CHAT", 123, ["chat"], {"a": 1}])
def test_unknown_composer_mode_is_omitted(tmp_path: Path, mode):
    client = TestClient(_make_app(tmp_path))
    room = client.post("/api/rooms", json={"id": "room-x", "composerMode": mode}).json()["room"]
    assert "composerMode" not in room
    assert client.post("/api/rooms", json={"id": "room-y"}).status_code == 201
    assert "composerMode" not in client.get("/api/rooms/room-y").json()["room"]


# --- GET /rooms/{id}/events (SSE) ------------------------------------------


def test_snapshot_first_then_live_events(tmp_path: Path):
    app = _make_app(tmp_path)
    store = app.state.storage
    store.write_flow_events("room-s", [{"seq": 1, "t": "a"}, {"seq": 2, "t": "b"}])

    def publish_then_stay_connected():
        _publish(store, "room-s", {"seq": 3, "t": "c"})
        return False

    frames = _run(app, "room-s", [publish_then_stay_connected, True])
    parsed = _parse(frames)
    assert parsed[0][0] == "snapshot"
    assert [e["seq"] for e in parsed[0][1]] == [1, 2]
    assert parsed[1:] == [("flow", {"seq": 3, "t": "c"})]
    assert store._subscribers == {}


def test_event_appended_between_subscribe_and_history_read_sent_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    app = _make_app(tmp_path)
    store = app.state.storage
    store.write_flow_events("room-r", [{"seq": 1, "t": "a"}])
    real_get = store.get_flow_events
    state = {"done": False}

    def spy(room_id: str):
        if not state["done"]:
            state["done"] = True
            store.append_flow_event(room_id, {"event_type": "race", "payload": {"n": 1}})
        return real_get(room_id)

    monkeypatch.setattr(store, "get_flow_events", spy)
    frames = _run(app, "room-r", [True])
    parsed = _parse(frames)
    assert [name for name, _ in parsed] == ["snapshot"]
    snapshot = parsed[0][1]
    assert [e["seq"] for e in snapshot] == [1, 2]
    assert sum(1 for e in snapshot if e.get("event_type") == "race") == 1
    assert store._subscribers == {}


def test_duplicate_seq_is_skipped_and_seqless_events_are_forwarded(tmp_path: Path):
    app = _make_app(tmp_path)
    store = app.state.storage
    store.write_flow_events("room-d", [{"seq": 1, "t": "a"}, {"legacy": True}])
    queued = [
        {"seq": 1, "t": "dup"},
        {"t": "no-seq"},
        {"seq": True, "t": "bool"},
        {"seq": "2", "t": "string"},
        {"seq": 2, "t": "next"},
    ]

    def publish_all():
        for event in queued:
            _publish(store, "room-d", event)
        return False

    frames = _run(app, "room-d", [publish_all, False, False, False, False, True])
    parsed = _parse(frames)
    assert parsed[0][0] == "snapshot"
    assert parsed[1:] == [("flow", event) for event in queued[1:]]
    assert store._subscribers == {}


def test_unsubscribe_when_client_leaves_right_after_snapshot(tmp_path: Path):
    app = _make_app(tmp_path)
    store = app.state.storage
    store.write_flow_events("room-l", [{"seq": 1}])
    _publish(store, "room-l", {"seq": 2})  # chưa có subscriber: không ai nhận
    frames = _run(app, "room-l", [True])
    assert [name for name, _ in _parse(frames)] == ["snapshot"]
    assert store._subscribers == {}


def test_unsubscribe_runs_when_history_read_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    app = _make_app(tmp_path)
    store = app.state.storage

    def boom(room_id: str):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(store, "get_flow_events", boom)
    with pytest.raises(RuntimeError):
        _run(app, "room-e", [True])
    assert store._subscribers == {}
