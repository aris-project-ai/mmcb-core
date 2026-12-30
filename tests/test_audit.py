"""审计条目与默认内存 sink。"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from mmcb_core import AuditEntry, AuditKind, AuditSummary, MemoryAuditSink


def _entry(
    path: str = "demo.call",
    *,
    kind: AuditKind = AuditKind.CALL,
    ok: bool = True,
    subscribers: int | None = None,
    duration: float = 0.01,
    ts: float = 1.0,
) -> AuditEntry:
    return AuditEntry(
        kind=kind,
        path=path,
        duration=duration,
        ok=ok,
        subscribers=subscribers,
        ts=ts,
    )


def test_audit_kind_values() -> None:
    assert AuditKind.CALL == "call"
    assert AuditKind.EVENT == "event"


def test_audit_entry_is_frozen() -> None:
    entry = _entry()
    with pytest.raises(FrozenInstanceError):
        entry.ok = False  # type: ignore[misc]


def test_memory_sink_ring_buffer_recent_order_and_limit() -> None:
    sink = MemoryAuditSink(max_entries=3)
    for index in range(4):
        sink.record(_entry(path=f"p{index}"))
    recent = sink.recent()
    assert [entry.path for entry in recent] == ["p3", "p2", "p1"]
    assert [entry.path for entry in sink.recent(limit=2)] == ["p3", "p2"]
    assert sink.recent(limit=0) == []
    assert sink.recent(limit=-1) == []


def test_memory_sink_summary_aggregates() -> None:
    sink = MemoryAuditSink()
    sink.record(_entry(path="a", duration=0.01, ok=True))
    sink.record(_entry(path="a", duration=0.02, ok=False))
    sink.record(_entry(path="e", kind=AuditKind.EVENT, subscribers=2, duration=0.005))
    summary: AuditSummary = sink.summary()
    assert summary["total"] == 3
    call_bucket = summary["calls"]["a"]
    assert call_bucket["count"] == 2
    assert call_bucket["errors"] == 1
    assert call_bucket["total_ms"] == pytest.approx(30.0)
    assert call_bucket["avg_ms"] == pytest.approx(15.0)
    event_bucket = summary["events"]["e"]
    assert event_bucket["count"] == 1
    assert event_bucket["errors"] == 0
    assert event_bucket["avg_ms"] == pytest.approx(5.0)


def test_memory_sink_rejects_non_positive_capacity() -> None:
    with pytest.raises(ValueError, match="max_entries"):
        MemoryAuditSink(0)
