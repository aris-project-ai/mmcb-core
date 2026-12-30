"""服务契约：自动路径、绑定、幂等、覆盖、调用与审计。"""

from __future__ import annotations

import pytest

import mmcb_core
from mmcb_core import (
    AuditKind,
    BindingConflict,
    MemoryAuditSink,
    OverrideError,
    ServiceMissing,
    assembled,
    services,
    set_assembled,
)
from tests.contracts.sample import add, echo


def _echo_upper(value: str) -> str:
    return value.upper()


def _echo_lower(value: str) -> str:
    return value.lower()


def test_path_and_owner_derived_from_module_and_function() -> None:
    assert echo.path == "sample.echo"
    assert echo.owner == "sample"
    assert echo.__name__ == "echo"
    assert add.path == "sample.add"


def test_bind_and_call() -> None:
    assert not echo.bound
    echo.bind(_echo_upper)
    assert echo.bound
    assert echo("hi") == "HI"


def test_declared_default_arguments_flow_through() -> None:
    add.bind(lambda a, b=1: a + b)
    assert add(2) == 3
    assert add(2, 5) == 7


def test_rebind_same_function_is_idempotent() -> None:
    echo.bind(_echo_upper)
    echo.bind(_echo_upper)
    assert echo("a") == "A"


def test_rebind_same_bound_method_is_idempotent() -> None:
    class Receiver:
        def __init__(self) -> None:
            self.calls = 0

        def handle(self, value: str) -> str:
            self.calls += 1
            return value

    receiver = Receiver()
    echo.bind(receiver.handle)
    echo.bind(receiver.handle)
    assert echo("x") == "x"
    assert receiver.calls == 1


def test_bind_different_impl_raises_conflict_and_keeps_old() -> None:
    echo.bind(_echo_upper)
    with pytest.raises(BindingConflict) as exc:
        echo.bind(_echo_lower)
    assert exc.value.code == "bus.bind.conflict"
    assert "拒绝静默覆盖" in str(exc.value)
    assert echo("a") == "A"


def test_call_unbound_raises_service_missing() -> None:
    with pytest.raises(ServiceMissing) as exc:
        echo("x")
    err = exc.value
    assert err.path == "sample.echo"
    assert err.owner == "sample"
    assert err.state == "尚未装配"
    assert "sample.echo" in str(err)


def test_override_restores_binding() -> None:
    echo.bind(_echo_upper)
    with echo.override(_echo_lower):
        assert echo("Ab") == "ab"
    assert echo("Ab") == "AB"


def test_override_on_unbound_restores_unbound() -> None:
    assert not echo.bound
    with echo.override(_echo_upper):
        assert echo("a") == "A"
    assert not echo.bound
    with pytest.raises(ServiceMissing):
        echo("a")


def test_nested_override_restores_each_layer() -> None:
    echo.bind(_echo_upper)
    with echo.override(_echo_lower):
        with echo.override(lambda value: f"({value})"):
            assert echo("A") == "(A)"
        assert echo("A") == "a"
    assert echo("A") == "A"


def test_override_context_cannot_be_reentered() -> None:
    context = echo.override(_echo_upper)
    with context:
        with pytest.raises(OverrideError) as exc:
            with context:
                pass
    assert exc.value.code == "bus.override.invalid"


def test_override_exit_without_enter_raises() -> None:
    context = echo.override(_echo_upper)
    with pytest.raises(OverrideError):
        context.__exit__(None, None, None)


def test_business_exception_propagates_unchanged_and_audits_failure() -> None:
    sink = MemoryAuditSink()
    mmcb_core.configure("tests.contracts", audit_sink=sink)

    def boom(value: str) -> str:
        raise ValueError("boom")

    echo.bind(boom)
    with pytest.raises(ValueError, match="boom"):
        echo("x")
    entries = sink.recent()
    assert len(entries) == 1
    entry = entries[0]
    assert entry.kind == AuditKind.CALL
    assert entry.path == "sample.echo"
    assert entry.ok is False
    assert entry.subscribers is None
    assert entry.duration >= 0.0


def test_call_success_audited() -> None:
    sink = MemoryAuditSink()
    mmcb_core.configure("tests.contracts", audit_sink=sink)
    echo.bind(_echo_upper)
    echo("a")
    entry = sink.recent()[0]
    assert entry.kind == AuditKind.CALL
    assert entry.path == "sample.echo"
    assert entry.ok is True
    assert entry.subscribers is None


def test_audit_sink_failure_never_breaks_call() -> None:
    class BrokenSink:
        def record(self, entry: object) -> None:
            raise RuntimeError("sink down")

    mmcb_core.configure("tests.contracts", audit_sink=BrokenSink())
    echo.bind(_echo_upper)
    assert echo("a") == "A"


def test_services_lists_declared_services_sorted_with_owner_and_bound() -> None:
    paths = [info.path for info in services()]
    assert paths == sorted(paths)
    by_path = {info.path: info for info in services()}
    assert by_path["sample.echo"].owner == "sample"
    assert by_path["sample.echo"].bound is False
    echo.bind(_echo_upper)
    assert {info.path: info for info in services()}["sample.echo"].bound is True
    assert "sample.ping" not in by_path


def test_reset_clears_bindings_and_assembled_but_keeps_declarations() -> None:
    echo.bind(_echo_upper)
    set_assembled({"sample"})
    mmcb_core.reset()
    assert not echo.bound
    assert assembled() is None
    assert "sample.echo" in {info.path for info in services()}
    with pytest.raises(ServiceMissing):
        echo("a")


def test_set_assembled_roundtrip() -> None:
    set_assembled({"sample"})
    assert assembled() == frozenset({"sample"})
    set_assembled(None)
    assert assembled() is None


def test_configure_switches_audit_sink() -> None:
    first = MemoryAuditSink()
    second = MemoryAuditSink()
    echo.bind(_echo_upper)
    mmcb_core.configure("tests.contracts", audit_sink=first)
    echo("a")
    mmcb_core.configure("tests.contracts", audit_sink=second)
    echo("a")
    assert len(first.recent()) == 1
    assert len(second.recent()) == 1


def test_configure_without_audit_sink_reverts_to_default_sink() -> None:
    custom = MemoryAuditSink()
    echo.bind(_echo_upper)
    mmcb_core.configure("tests.contracts", audit_sink=custom)
    echo("a")
    assert len(custom.recent()) == 1
    mmcb_core.configure("tests.contracts")
    echo("b")
    assert len(custom.recent()) == 1


def test_configure_switch_root_keeps_existing_paths_and_bindings() -> None:
    echo.bind(_echo_upper)
    try:
        mmcb_core.configure("alt.probe.root")
        assert echo.path == "sample.echo"
        assert echo("a") == "A"
        assert "sample.echo" in {info.path for info in services()}
    finally:
        mmcb_core.configure("tests.contracts")


def test_override_restores_binding_when_body_raises() -> None:
    echo.bind(_echo_upper)
    with pytest.raises(RuntimeError, match="body"):
        with echo.override(_echo_lower):
            raise RuntimeError("body")
    assert echo("a") == "A"


class _Stop(BaseException):
    """用于验证非 Exception 的 BaseException 也会透传并记审计失败。"""


def test_base_exception_propagates_and_is_audited_as_failure() -> None:
    sink = MemoryAuditSink()
    mmcb_core.configure("tests.contracts", audit_sink=sink)
    error = _Stop("stop")

    def boom(value: str) -> str:
        raise error

    echo.bind(boom)
    with pytest.raises(_Stop) as exc:
        echo("x")
    assert exc.value is error
    entry = sink.recent()[0]
    assert entry.kind == AuditKind.CALL
    assert entry.ok is False


def test_unbound_call_is_not_audited() -> None:
    sink = MemoryAuditSink()
    mmcb_core.configure("tests.contracts", audit_sink=sink)
    with pytest.raises(ServiceMissing):
        echo("x")
    assert sink.recent() == []
