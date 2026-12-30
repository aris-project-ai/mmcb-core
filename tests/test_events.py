"""事件契约：同步分发、订阅去重、异常隔离与审计。"""

from __future__ import annotations

import pytest

import mmcb_core
from mmcb_core import AuditKind, Event, MemoryAuditSink
from tests.contracts.sample import ping


def test_emit_calls_subscribers_in_subscription_order() -> None:
    calls: list[str] = []
    ping.subscribe(lambda value: calls.append(f"a:{value}"))
    ping.subscribe(lambda value: calls.append(f"b:{value}"))
    ping.emit("x")
    assert calls == ["a:x", "b:x"]


def test_same_handler_subscribed_once() -> None:
    calls: list[str] = []

    def handler(value: str) -> None:
        calls.append(value)

    class Receiver:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def on_ping(self, value: str) -> None:
            self.calls.append(value)

    receiver = Receiver()
    ping.subscribe(handler)
    ping.subscribe(handler)
    ping.subscribe(receiver.on_ping)
    ping.subscribe(receiver.on_ping)
    ping.emit("x")
    assert calls == ["x"]
    assert receiver.calls == ["x"]


def test_handler_return_value_ignored() -> None:
    def handler(value: str) -> object:
        return value

    ping.subscribe(handler)
    assert ping.emit("x") is None


def test_handler_exception_isolated_and_passed_to_log_sink() -> None:
    seen: list[str] = []
    logged: list[tuple[str, BaseException]] = []
    mmcb_core.configure(
        "tests.contracts",
        log_sink=lambda message, error: logged.append((message, error)),
    )

    def bad(value: str) -> None:
        seen.append("bad")
        raise RuntimeError("boom")

    def good(value: str) -> None:
        seen.append("good")

    ping.subscribe(bad)
    ping.subscribe(good)
    ping.emit("x")
    assert seen == ["bad", "good"]
    assert len(logged) == 1
    message, error = logged[0]
    assert "sample.ping" in message
    assert isinstance(error, RuntimeError)
    assert "boom" in str(error)


def test_log_sink_failure_does_not_break_emit() -> None:
    def broken_log(message: str, error: BaseException) -> None:
        raise RuntimeError("log down")

    mmcb_core.configure("tests.contracts", log_sink=broken_log)
    seen: list[str] = []

    def bad(value: str) -> None:
        raise RuntimeError("boom")

    def good(value: str) -> None:
        seen.append("good")

    ping.subscribe(bad)
    ping.subscribe(good)
    ping.emit("x")
    assert seen == ["good"]


def test_default_log_sink_warns() -> None:
    mmcb_core.configure("tests.contracts")

    def bad(value: str) -> None:
        raise RuntimeError("boom")

    ping.subscribe(bad)
    with pytest.warns(UserWarning, match="处理异常"):
        ping.emit("x")


def test_configure_without_log_sink_restores_default_warning() -> None:
    logged: list[tuple[str, BaseException]] = []
    mmcb_core.configure(
        "tests.contracts",
        log_sink=lambda message, error: logged.append((message, error)),
    )

    def bad(value: str) -> None:
        raise RuntimeError("boom")

    ping.subscribe(bad)
    ping.emit("x")
    assert len(logged) == 1
    mmcb_core.configure("tests.contracts")
    with pytest.warns(UserWarning, match="处理异常"):
        ping.emit("x")
    assert len(logged) == 1


def test_event_audit_records_subscriber_count_and_ok() -> None:
    sink = MemoryAuditSink()
    mmcb_core.configure("tests.contracts", audit_sink=sink)
    ping.subscribe(lambda value: None)
    ping.emit("x")
    entry = sink.recent()[0]
    assert entry.kind == AuditKind.EVENT
    assert entry.path == "sample.ping"
    assert entry.ok is True
    assert entry.subscribers == 1


def test_event_audit_marks_failure_when_handler_fails() -> None:
    sink = MemoryAuditSink()
    mmcb_core.configure(
        "tests.contracts",
        audit_sink=sink,
        log_sink=lambda message, error: None,
    )

    def bad(value: str) -> None:
        raise ValueError("x")

    ping.subscribe(bad)
    ping.emit("x")
    entry = sink.recent()[0]
    assert entry.ok is False
    assert entry.subscribers == 1


def test_emit_without_subscribers_is_audited_noop() -> None:
    sink = MemoryAuditSink()
    mmcb_core.configure("tests.contracts", audit_sink=sink)
    ping.emit("x")
    entry = sink.recent()[0]
    assert entry.ok is True
    assert entry.subscribers == 0


def test_reset_clears_subscriptions() -> None:
    calls: list[str] = []
    ping.subscribe(calls.append)
    mmcb_core.reset()
    ping.emit("x")
    assert calls == []


def test_event_audit_sink_failure_never_breaks_emit() -> None:
    class BrokenSink:
        def record(self, entry: object) -> None:
            raise RuntimeError("sink down")

    assert isinstance(ping, Event)
    mmcb_core.configure("tests.contracts", audit_sink=BrokenSink())
    ping.subscribe(lambda value: None)
    ping.emit("x")
