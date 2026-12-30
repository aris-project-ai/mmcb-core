"""异常体系与稳定错误码。"""

from __future__ import annotations

from mmcb_core import (
    BindingConflict,
    BusError,
    ContractPathError,
    DuplicateContract,
    OverrideError,
    ServiceMissing,
)


def test_error_codes_and_hierarchy() -> None:
    assert issubclass(BusError, RuntimeError)
    assert BusError("x").code == "bus.error"
    assert ContractPathError.code == "bus.contract.path"
    assert DuplicateContract.code == "bus.contract.duplicate"
    assert BindingConflict.code == "bus.bind.conflict"
    assert OverrideError.code == "bus.override.invalid"
    assert ServiceMissing.code == "bus.service.missing"
    for error_cls in (ContractPathError, DuplicateContract, BindingConflict, OverrideError):
        err = error_cls("x")
        assert isinstance(err, BusError)
        assert err.code == error_cls.code
    assert BusError("x", code="bus.custom").code == "bus.custom"
