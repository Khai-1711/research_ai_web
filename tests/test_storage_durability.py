"""Kiểm thử độ bền của event log sơ đồ Flow: dòng hỏng không được xoá lịch sử hay reset `seq`.

Covers: tolerant line-by-line parsing (invalid JSON, non-object JSON, invalid UTF-8),
max-valid-int seq numbering, newline repair after a killed append, and truthful delete_room.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app import storage as storage_module
from app.storage import RoomStorage


def _storage(tmp_path: Path) -> RoomStorage:
    return RoomStorage(tmp_path / "rooms")


def _events_path(tmp_path: Path, room_id: str = "room-a") -> Path:
    return tmp_path / "rooms" / room_id / "events.jsonl"


def _write_raw(tmp_path: Path, payload: bytes, room_id: str = "room-a") -> Path:
    path = _events_path(tmp_path, room_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path


def _line(**fields) -> bytes:
    return (json.dumps(fields, ensure_ascii=False) + "\n").encode("utf-8")


# --- get_flow_events -------------------------------------------------------


def test_get_flow_events_skips_bad_lines_and_keeps_order(tmp_path: Path):
    store = _storage(tmp_path)
    _write_raw(
        tmp_path,
        _line(seq=1, text="a")
        + b'{"seq": 2, "text": "cat'  # truncated JSON
        + b"\n"
        + _line(seq=3, text="b")
        + b"[1, 2, 3]\n"  # valid JSON, not an object
        + b'"just a string"\n'
        + b"not json at all\n"
        + b"\n"  # blank line
        + _line(seq=4, text="c"),
    )
    events = store.get_flow_events("room-a")
    assert [e["seq"] for e in events] == [1, 3, 4]
    assert [e["text"] for e in events] == ["a", "b", "c"]


def test_get_flow_events_survives_invalid_utf8_in_one_line(tmp_path: Path):
    store = _storage(tmp_path)
    _write_raw(
        tmp_path,
        _line(seq=1, text="ok-1")
        + b'{"seq": 2, "text": "\xff\xfe\x00 bad bytes"}\n'
        + _line(seq=3, text="ok-2"),
    )
    events = store.get_flow_events("room-a")
    assert [e["seq"] for e in events] == [1, 3]
    assert [e["text"] for e in events] == ["ok-1", "ok-2"]


def test_get_flow_events_returns_empty_for_missing_file(tmp_path: Path):
    store = _storage(tmp_path)
    assert store.get_flow_events("room-missing") == []
    (tmp_path / "rooms" / "room-empty").mkdir(parents=True, exist_ok=True)
    assert store.get_flow_events("room-empty") == []


def test_get_flow_events_returns_empty_for_unreadable_file(tmp_path: Path):
    store = _storage(tmp_path)
    # A directory where events.jsonl should be: exists() is True, reading raises OSError.
    _events_path(tmp_path, "room-dir").mkdir(parents=True, exist_ok=True)
    assert store.get_flow_events("room-dir") == []


def test_get_flow_events_rejects_invalid_room_id(tmp_path: Path):
    assert _storage(tmp_path).get_flow_events("!!!") == []


# --- append_flow_event -----------------------------------------------------


def test_append_flow_event_starts_seq_at_one(tmp_path: Path):
    store = _storage(tmp_path)
    assert store.append_flow_event("room-a", {"text": "first"})["seq"] == 1
    assert store.append_flow_event("room-a", {"text": "second"})["seq"] == 2
    assert [e["seq"] for e in store.get_flow_events("room-a")] == [1, 2]


def test_append_flow_event_starts_at_one_when_only_damaged_lines_exist(tmp_path: Path):
    store = _storage(tmp_path)
    _write_raw(tmp_path, b"{ broken\n" + b'"not an object"\n')
    event = store.append_flow_event("room-a", {"text": "fresh"})
    assert event["seq"] == 1
    assert store.get_flow_events("room-a") == [event]


def test_append_flow_event_uses_max_valid_int_seq(tmp_path: Path):
    store = _storage(tmp_path)
    _write_raw(
        tmp_path,
        _line(seq=3, text="a")
        + _line(text="no seq")  # missing -> ignored
        + _line(seq="7", text="string seq")  # non-numeric -> ignored
        + _line(seq=None, text="null seq")
        + _line(seq=True, text="bool seq")  # bool -> ignored
        + _line(seq=11, text="max"),
    )
    event = store.append_flow_event("room-a", {"text": "next"})
    assert event["seq"] == 12


def test_append_flow_event_repairs_unterminated_valid_last_line(tmp_path: Path):
    store = _storage(tmp_path)
    path = _write_raw(tmp_path, _line(seq=1, text="a").rstrip(b"\n"))
    assert not path.read_bytes().endswith(b"\n")

    event = store.append_flow_event("room-a", {"text": "b"})

    assert event["seq"] == 2
    raw = path.read_bytes()
    assert raw.endswith(b"\n")
    assert raw.count(b"\n") == 2  # the repaired separator + the new event line
    events = store.get_flow_events("room-a")
    assert [(e["seq"], e["text"]) for e in events] == [(1, "a"), (2, "b")]


def test_append_flow_event_repairs_truncated_tail_without_losing_history(tmp_path: Path):
    store = _storage(tmp_path)
    path = _write_raw(
        tmp_path,
        _line(seq=1, text="a") + _line(seq=2, text="b") + b'{"seq": 3, "text": "kil',
    )
    event = store.append_flow_event("room-a", {"text": "c"})

    assert event["seq"] == 3  # max valid seq (2) + 1, the truncated tail is skipped
    events = store.get_flow_events("room-a")
    assert [(e["seq"], e["text"]) for e in events] == [(1, "a"), (2, "b"), (3, "c")]
    lines = path.read_text(encoding="utf-8").splitlines()
    # the truncated tail is preserved as its own (unreadable) line, the new event follows it
    assert len(lines) == 4
    assert lines[2].startswith('{"seq": 3, "text": "kil')
    assert json.loads(lines[3])["text"] == "c"


def test_append_flow_event_does_not_add_blank_line_after_terminated_file(tmp_path: Path):
    store = _storage(tmp_path)
    path = _write_raw(tmp_path, _line(seq=1, text="a"))
    store.append_flow_event("room-a", {"text": "b"})
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert all(line.strip() for line in lines)


# --- delete_room -----------------------------------------------------------


def test_delete_room_true_when_directory_is_gone(tmp_path: Path):
    store = _storage(tmp_path)
    store.append_flow_event("room-a", {"text": "x"})
    room_dir = tmp_path / "rooms" / "room-a"
    assert room_dir.exists()

    assert store.delete_room("room-a") is True
    assert not room_dir.exists()


def test_delete_room_false_when_room_never_existed(tmp_path: Path):
    store = _storage(tmp_path)
    assert store.delete_room("room-nope") is False


def test_delete_room_false_when_directory_survives_removal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    store = _storage(tmp_path)
    store.append_flow_event("room-a", {"text": "x"})
    monkeypatch.setattr(storage_module.shutil, "rmtree", lambda *a, **k: None)

    assert store.delete_room("room-a") is False
    assert (tmp_path / "rooms" / "room-a").exists()


def test_delete_room_never_raises_when_removal_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    store = _storage(tmp_path)
    store.append_flow_event("room-a", {"text": "x"})

    def _boom(*args, **kwargs):
        raise OSError("locked by another process")

    monkeypatch.setattr(storage_module.shutil, "rmtree", _boom)
    assert store.delete_room("room-a") is False


def test_delete_room_invalid_room_id_is_false(tmp_path: Path):
    assert _storage(tmp_path).delete_room("!!!") is False
