"""并发访问、分发快照与 handler 内重入边界。"""

from __future__ import annotations

import threading
from collections.abc import Callable

import mmcb_core
from mmcb_core import BindingConflict, MemoryAuditSink
from tests.contracts.sample import echo, ping

_COUNT = 8


def _run_threads(worker: Callable[[int], None], count: int = _COUNT) -> None:
    barrier = threading.Barrier(count)
    errors: list[BaseException] = []
    errors_lock = threading.Lock()

    def target(index: int) -> None:
        try:
            barrier.wait()
            worker(index)
        except BaseException as exc:  # noqa: BLE001 —— 线程内收集后统一断言
            with errors_lock:
                errors.append(exc)

    threads = [threading.Thread(target=target, args=(index,)) for index in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not errors, errors


def _bound_echo(value: str) -> str:
    return f"bound:{value}"


def test_concurrent_bind_same_impl_is_idempotent() -> None:
    def impl(value: str) -> str:
        return value.upper()

    _run_threads(lambda _: echo.bind(impl))
    assert echo.bound
    assert echo("a") == "A"


def test_concurrent_bind_different_impls_yields_single_winner() -> None:
    conflicts: list[BindingConflict] = []
    conflicts_lock = threading.Lock()

    def bind_impl(index: int) -> None:
        def impl(value: str, index: int = index) -> str:
            return f"{index}:{value}"

        try:
            echo.bind(impl)
        except BindingConflict as exc:
            with conflicts_lock:
                conflicts.append(exc)

    _run_threads(bind_impl)
    assert len(conflicts) == _COUNT - 1
    assert echo.bound
    result = echo("x")
    assert result in {f"{index}:x" for index in range(_COUNT)}


def test_concurrent_calls_and_events_record_every_audit_entry() -> None:
    sink = MemoryAuditSink()
    mmcb_core.configure("tests.contracts", audit_sink=sink)
    echo.bind(lambda value: value.upper())
    ping.subscribe(lambda value: None)

    def worker(index: int) -> None:
        for step in range(25):
            value = f"{index}-{step}"
            assert echo(value) == value.upper()
            ping.emit(value)

    _run_threads(worker, count=4)
    assert len(sink.recent()) == 200
    summary = sink.summary()
    assert summary["calls"]["sample.echo"]["count"] == 100
    assert summary["events"]["sample.ping"]["count"] == 100


def test_concurrent_subscribe_same_handler_is_deduped() -> None:
    calls: list[str] = []
    calls_lock = threading.Lock()

    def handler(value: str) -> None:
        with calls_lock:
            calls.append(value)

    _run_threads(lambda _: ping.subscribe(handler))
    ping.emit("x")
    assert calls == ["x"]


def test_subscribe_and_bind_inside_handler_affect_next_emit() -> None:
    seen: list[str] = []

    def second(value: str) -> None:
        seen.append(f"second:{value}")

    def first(value: str) -> None:
        seen.append(f"first:{value}")
        if value == "one":
            ping.subscribe(second)
            echo.bind(_bound_echo)

    ping.subscribe(first)
    ping.emit("one")
    assert seen == ["first:one"]
    assert echo("x") == "bound:x"
    ping.emit("two")
    assert seen == ["first:one", "first:two", "second:two"]
