"""测试公共夹具：先配置契约根包，再按用例重置总线。"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

import mmcb_core

mmcb_core.configure("tests.contracts")


@pytest.fixture(autouse=True)
def _fresh_bus() -> Iterator[None]:
    mmcb_core.configure("tests.contracts")
    mmcb_core.reset()
    yield
    mmcb_core.configure("tests.contracts")
    mmcb_core.reset()
