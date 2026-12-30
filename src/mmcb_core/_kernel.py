"""类型化进程内契约总线内核：服务 / 事件声明、绑定、分发、审计与生命周期。"""

from __future__ import annotations

import threading
import warnings
from collections.abc import Callable, Iterable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from time import monotonic
from types import TracebackType
from typing import Any, cast

from ._audit import AuditEntry, AuditKind, AuditSink, MemoryAuditSink
from ._errors import (
    BindingConflict,
    ContractPathError,
    DuplicateContract,
    OverrideError,
    ServiceMissing,
)

_SENTINEL = object()
_lock = threading.RLock()
_bindings: dict[str, object] = {}
_subscribers: dict[str, list[Callable[..., None]]] = {}
_assembled: frozenset[str] | None = None
_declared: dict[str, Service[Any, Any] | Event[Any]] = {}
_contracts_root: str | None = None
_default_audit_sink = MemoryAuditSink()
_audit_sink: AuditSink = _default_audit_sink


def _default_log_sink(message: str, error: BaseException) -> None:
    """默认日志 hook：把订阅者异常交给标准库 warnings。"""
    warnings.warn(f"{message}: {error}", stacklevel=2)


_log_sink: Callable[[str, BaseException], None] = _default_log_sink


def _validate_root(root: str) -> None:
    """校验契约根包为全小写 dotted 包名。"""
    if not root:
        raise ContractPathError("契约根包不能为空")
    if any(not part or not part.isidentifier() or part != part.lower() for part in root.split(".")):
        raise ContractPathError(f"契约根包必须是全小写 dotted 包名：{root!r}")


def _contract_path(fn: Callable[..., Any]) -> tuple[str, str]:
    """由声明模块相对契约根包的路径与函数名派生契约路径；返回 (路径, 提供模块)。"""
    module = getattr(fn, "__module__", "") or ""
    name = getattr(fn, "__name__", repr(fn))
    with _lock:
        root = _contracts_root
    if root is None:
        raise ContractPathError(f"契约 {name} 声明前必须先调用 configure(contracts_root)")
    if not module.startswith(root + "."):
        raise ContractPathError(
            f"契约 {name} 必须声明在契约根包 {root} 的子模块中（当前模块 {module}）"
        )
    path = f"{module[len(root) + 1 :]}.{name}"
    if path != path.lower():
        raise ContractPathError(f"契约路径必须全小写：{path}")
    owner = path.split(".", 1)[0]
    return path, owner


def _same_target(old: object, new: object) -> bool:
    """两个可调用对象是否指向同一实现（绑定方法每次访问都是新对象）。"""
    if old is new:
        return True
    old_func = getattr(old, "__func__", _SENTINEL)
    new_func = getattr(new, "__func__", _SENTINEL)
    return (
        old_func is not _SENTINEL
        and old_func is new_func
        and getattr(old, "__self__", _SENTINEL) is getattr(new, "__self__", _SENTINEL)
    )


def _missing_state(owner: str, assembled: frozenset[str] | None) -> str:
    """按装配集给出缺项状态说明。"""
    if assembled is None:
        return "尚未装配"
    if owner in assembled:
        return "已装配但未绑定"
    return "模块已关闭"


def _record_audit(
    kind: AuditKind,
    path: str,
    duration: float,
    *,
    ok: bool,
    subscribers: int | None = None,
) -> None:
    """记录一条审计；sink 抛出的任何异常一律忽略，绝不影响业务调用。"""
    with _lock:
        sink = _audit_sink
    entry = AuditEntry(
        kind=kind,
        path=path,
        duration=duration,
        ok=ok,
        subscribers=subscribers,
        ts=monotonic(),
    )
    try:
        sink.record(entry)
    except BaseException:
        pass  # 审计失败不影响业务


def _log_handler_error(path: str, handler: object, exc: BaseException) -> None:
    """把订阅者异常交给日志 hook；hook 抛出的任何异常一律忽略。"""
    with _lock:
        sink = _log_sink
    try:
        sink(f"事件 {path} 的处理器 {handler!r} 处理异常", exc)
    except BaseException:
        pass  # 日志失败不影响事件分发


@dataclass(frozen=True, slots=True)
class ServiceInfo:
    """已声明服务契约的诊断项。"""

    path: str
    owner: str
    bound: bool


class _Override(AbstractContextManager[None]):
    """`Service.override` 的上下文管理器：进入替换，退出恢复原绑定。"""

    def __init__(self, path: str, impl: object) -> None:
        self._path = path
        self._impl = impl
        self._had_previous = False
        self._previous: object = _SENTINEL
        self._entered = False

    def __enter__(self) -> None:
        with _lock:
            if self._entered:
                raise OverrideError("override 上下文不可重复进入")
            self._had_previous = self._path in _bindings
            self._previous = _bindings.get(self._path, _SENTINEL)
            _bindings[self._path] = self._impl
            self._entered = True

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        with _lock:
            if not self._entered:
                raise OverrideError("override 上下文尚未进入")
            self._entered = False
            if self._had_previous:
                _bindings[self._path] = self._previous
            else:
                _bindings.pop(self._path, None)


class Service[**P, R]:
    """一个类型化服务契约：可调用、可绑定实现、可临时覆盖。"""

    path: str
    owner: str

    def __init__(self, fn: Callable[P, R]) -> None:
        self.path, self.owner = _contract_path(fn)
        self.__name__ = fn.__name__
        self.__doc__ = fn.__doc__
        self.__module__ = fn.__module__
        with _lock:
            if self.path in _declared:
                raise DuplicateContract(f"契约路径重复声明：{self.path}")
            _declared[self.path] = self

    @property
    def bound(self) -> bool:
        """该契约当前是否已绑定实现（可选能力判断用）。"""
        with _lock:
            return self.path in _bindings

    def bind(self, impl: Callable[P, R]) -> None:
        """绑定实现；同一实现重复绑定幂等，不同实现抛 BindingConflict。"""
        with _lock:
            existing = _bindings.get(self.path, _SENTINEL)
            if existing is not _SENTINEL:
                if existing is impl or _same_target(existing, impl):
                    return
                raise BindingConflict(
                    f"服务契约 {self.path} 已绑定其他实现，拒绝静默覆盖；测试请使用 .override"
                )
            _bindings[self.path] = impl

    def override(self, impl: Callable[P, R]) -> AbstractContextManager[None]:
        """仅测试使用的上下文管理器：临时替换实现，退出时恢复原绑定。"""
        return _Override(self.path, impl)

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        with _lock:
            impl = _bindings.get(self.path)
            current = _assembled
        if impl is None:
            raise ServiceMissing(self.path, self.owner, _missing_state(self.owner, current))
        start = monotonic()
        try:
            result = cast(Callable[P, R], impl)(*args, **kwargs)
        except BaseException:
            _record_audit(AuditKind.CALL, self.path, monotonic() - start, ok=False)
            raise
        _record_audit(AuditKind.CALL, self.path, monotonic() - start, ok=True)
        return result


class Event[**P]:
    """一个类型化事件契约：同步发布、订阅去重、异常隔离。"""

    path: str
    owner: str

    def __init__(self, fn: Callable[P, None]) -> None:
        self.path, self.owner = _contract_path(fn)
        self.__name__ = fn.__name__
        self.__doc__ = fn.__doc__
        self.__module__ = fn.__module__
        with _lock:
            if self.path in _declared:
                raise DuplicateContract(f"契约路径重复声明：{self.path}")
            _declared[self.path] = self

    def subscribe(self, handler: Callable[P, None]) -> None:
        """订阅事件；同一个 handler 对同一事件只订阅一次。"""
        with _lock:
            handlers = _subscribers.setdefault(self.path, [])
            if any(_same_target(existing, handler) for existing in handlers):
                return
            handlers.append(cast(Callable[..., None], handler))

    def emit(self, *args: P.args, **kwargs: P.kwargs) -> None:
        """同步发布事件；订阅者异常逐个隔离并交日志 hook，不影响其他订阅者与发布方。"""
        with _lock:
            handlers = list(_subscribers.get(self.path, ()))
        start = monotonic()
        ok = True
        for handler in handlers:
            try:
                handler(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 —— 单个订阅者异常不影响其他订阅者
                ok = False
                _log_handler_error(self.path, handler, exc)
        _record_audit(
            AuditKind.EVENT,
            self.path,
            monotonic() - start,
            ok=ok,
            subscribers=len(handlers),
        )


def service[**P, R](fn: Callable[P, R]) -> Service[P, R]:
    """把一个类型化函数声明为服务契约。"""
    return Service(fn)


def event[**P](fn: Callable[P, None]) -> Event[P]:
    """把一个类型化函数声明为事件契约。"""
    return Event(fn)


def configure(
    contracts_root: str,
    audit_sink: AuditSink | None = None,
    log_sink: Callable[[str, BaseException], None] | None = None,
) -> None:
    """配置契约根包、审计 sink 与日志 hook（须在契约模块被 import 前调用）。"""
    global _contracts_root, _audit_sink, _log_sink
    _validate_root(contracts_root)
    with _lock:
        _contracts_root = contracts_root
        _audit_sink = _default_audit_sink if audit_sink is None else audit_sink
        _log_sink = _default_log_sink if log_sink is None else log_sink


def reset() -> None:
    """清空全部绑定、订阅与装配集（不动静态契约声明与配置）。"""
    global _assembled
    with _lock:
        _bindings.clear()
        _subscribers.clear()
        _assembled = None


def set_assembled(modules: Iterable[str] | None) -> None:
    """注入本次实际装配的模块集合（None 表示尚未装配）。"""
    global _assembled
    with _lock:
        _assembled = None if modules is None else frozenset(modules)


def assembled() -> frozenset[str] | None:
    """本次实际装配的模块集合（None 表示尚未装配）。"""
    with _lock:
        return _assembled


def services() -> list[ServiceInfo]:
    """列出全部已声明的服务契约（按路径升序）及其提供模块与绑定状态。"""
    with _lock:
        items = sorted(
            (item.path, item.owner) for item in _declared.values() if isinstance(item, Service)
        )
        return [
            ServiceInfo(path=path, owner=owner, bound=path in _bindings) for path, owner in items
        ]
