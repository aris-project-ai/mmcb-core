"""随仓一致性套件自检：用测试契约包运行 compliance/test_bus.py。"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType


def _load_compliance_suite() -> ModuleType:
    path = Path(__file__).resolve().parents[1] / "compliance" / "test_bus.py"
    spec = importlib.util.spec_from_file_location("compliance_suite_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.CONTRACTS_ROOT = "tests.contracts"
    return module


def test_repository_compliance_suite_passes_for_test_contracts() -> None:
    suite = _load_compliance_suite()
    test_names = sorted(
        name for name in dir(suite) if name.startswith("test_") and callable(getattr(suite, name))
    )
    assert test_names
    for name in test_names:
        getattr(suite, name)()
