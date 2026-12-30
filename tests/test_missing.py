"""ServiceMissing 与装配状态分类。"""

from __future__ import annotations

import pytest

from mmcb_core import ServiceMissing, set_assembled
from tests.contracts.sample import echo


def _missing() -> ServiceMissing:
    with pytest.raises(ServiceMissing) as exc:
        echo("x")
    return exc.value


def test_state_when_not_assembled() -> None:
    set_assembled(None)
    err = _missing()
    assert err.state == "尚未装配"
    assert "尚未装配" in str(err)
    assert ".bound" in str(err)


def test_state_when_module_closed() -> None:
    set_assembled(frozenset())
    assert _missing().state == "模块已关闭"


def test_state_when_module_assembled_but_unbound() -> None:
    set_assembled(frozenset({"sample"}))
    assert _missing().state == "已装配但未绑定"


def test_bound_service_ignores_assembled_set() -> None:
    echo.bind(lambda value: value)
    set_assembled(frozenset())
    assert echo("x") == "x"
