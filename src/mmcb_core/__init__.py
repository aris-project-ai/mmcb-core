"""进程内类型化契约总线内核（代码使用中性命名）。"""

from __future__ import annotations

from ._audit import (
    AuditBucket,
    AuditEntry,
    AuditKind,
    AuditSink,
    AuditSummary,
    MemoryAuditSink,
)
from ._errors import (
    BindingConflict,
    BusError,
    ContractPathError,
    DuplicateContract,
    OverrideError,
    ServiceMissing,
)
from ._kernel import (
    Event,
    Service,
    ServiceInfo,
    assembled,
    configure,
    event,
    reset,
    service,
    services,
    set_assembled,
)
from ._loader import load_contracts

__version__ = "0.1.0"

__all__ = [
    "AuditBucket",
    "AuditEntry",
    "AuditKind",
    "AuditSink",
    "AuditSummary",
    "BindingConflict",
    "BusError",
    "ContractPathError",
    "DuplicateContract",
    "Event",
    "MemoryAuditSink",
    "OverrideError",
    "Service",
    "ServiceInfo",
    "ServiceMissing",
    "assembled",
    "configure",
    "event",
    "load_contracts",
    "reset",
    "service",
    "services",
    "set_assembled",
]
