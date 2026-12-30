"""审计流水：元数据条目、sink 协议与默认内存环形缓冲。"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, TypedDict


class AuditKind(StrEnum):
    """审计条目类型：服务调用 / 事件发布。"""

    CALL = "call"
    EVENT = "event"


@dataclass(frozen=True, slots=True)
class AuditEntry:
    """一条通讯审计（只存元数据，不含参数正文与返回值）。"""

    kind: AuditKind
    path: str
    duration: float
    ok: bool
    subscribers: int | None
    ts: float


class AuditSink(Protocol):
    """审计 sink 协议：宿主可注入自己的持久化 / 查询实现。"""

    def record(self, entry: AuditEntry) -> None:
        """记录一条审计条目。"""
        ...


class AuditBucket(TypedDict):
    """单个契约路径的聚合统计。"""

    count: int
    total_ms: float
    errors: int
    avg_ms: float


class AuditSummary(TypedDict):
    """审计聚合视图。"""

    calls: dict[str, AuditBucket]
    events: dict[str, AuditBucket]
    total: int


class MemoryAuditSink:
    """线程安全的内存环形缓冲审计 sink。"""

    def __init__(self, max_entries: int = 1000) -> None:
        if max_entries <= 0:
            raise ValueError("max_entries 必须大于 0")
        self._entries: deque[AuditEntry] = deque(maxlen=max_entries)
        self._lock = threading.Lock()

    def record(self, entry: AuditEntry) -> None:
        with self._lock:
            self._entries.append(entry)

    def recent(self, limit: int | None = None) -> list[AuditEntry]:
        """取最近的审计条目（新→旧）；limit 为 None 取全部，<=0 返回空列表。"""
        with self._lock:
            entries = list(self._entries)
        if limit is None:
            entries.reverse()
            return entries
        if limit <= 0:
            return []
        return entries[-limit:][::-1]

    def summary(self) -> AuditSummary:
        """按契约路径聚合调用与事件统计。"""
        calls: dict[str, AuditBucket] = {}
        events: dict[str, AuditBucket] = {}
        with self._lock:
            entries = list(self._entries)
        for entry in entries:
            buckets = calls if entry.kind == AuditKind.CALL else events
            bucket = buckets.get(entry.path)
            if bucket is None:
                bucket = {"count": 0, "total_ms": 0.0, "errors": 0, "avg_ms": 0.0}
                buckets[entry.path] = bucket
            bucket["count"] += 1
            bucket["total_ms"] += entry.duration * 1000.0
            if not entry.ok:
                bucket["errors"] += 1
        for bucket in (*calls.values(), *events.values()):
            if bucket["count"]:
                bucket["avg_ms"] = round(bucket["total_ms"] / bucket["count"], 3)
        return {"calls": calls, "events": events, "total": len(entries)}
