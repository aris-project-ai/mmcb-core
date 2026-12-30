"""契约声明校验：根包、路径、重复与 configure 时序。"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable

import pytest

from mmcb_core import ContractPathError, DuplicateContract, configure, service


def _fn(name: str, module: str) -> Callable[[], None]:
    def impl() -> None:
        raise NotImplementedError

    impl.__name__ = name
    impl.__module__ = module
    return impl


def test_declaration_derives_path_from_relative_module_and_function_name() -> None:
    contract = service(_fn("run", "tests.contracts.zzderived_module"))
    assert contract.path == "zzderived_module.run"
    assert contract.owner == "zzderived_module"
    assert contract.__name__ == "run"
    assert contract.__module__ == "tests.contracts.zzderived_module"


def test_declaration_derives_nested_module_path() -> None:
    contract = service(_fn("run", "tests.contracts.deep.nested"))
    assert contract.path == "deep.nested.run"
    assert contract.owner == "deep"


def test_uppercase_module_or_function_segment_rejected() -> None:
    with pytest.raises(ContractPathError) as exc:
        service(_fn("run", "tests.contracts.BadModule"))
    assert exc.value.code == "bus.contract.path"
    with pytest.raises(ContractPathError):
        service(_fn("Run", "tests.contracts.goodmodule"))


def test_module_outside_contracts_root_rejected() -> None:
    with pytest.raises(ContractPathError):
        service(_fn("run", "other.root.mod"))


def test_declaration_in_root_package_itself_rejected() -> None:
    with pytest.raises(ContractPathError):
        service(_fn("run", "tests.contracts"))


def test_duplicate_path_rejected_across_services_and_events() -> None:
    with pytest.raises(DuplicateContract) as exc:
        service(_fn("echo", "tests.contracts.sample"))
    assert exc.value.code == "bus.contract.duplicate"
    with pytest.raises(DuplicateContract):
        service(_fn("ping", "tests.contracts.sample"))


def test_invalid_contracts_root_rejected() -> None:
    for bad in ("", "Bad.Root", "a..b", "a.b-c"):
        with pytest.raises(ContractPathError):
            configure(bad)
    configure("tests.contracts")


def test_declaration_without_configure_rejected_in_fresh_process() -> None:
    code = (
        "from mmcb_core import ContractPathError, service\n"
        "def probe() -> None:\n"
        "    raise NotImplementedError\n"
        "probe.__name__ = 'probe'\n"
        "probe.__module__ = 'demo.contracts.sample'\n"
        "try:\n"
        "    service(probe)\n"
        "except ContractPathError as exc:\n"
        "    assert exc.code == 'bus.contract.path'\n"
        "    assert 'configure' in str(exc)\n"
        "else:\n"
        "    raise SystemExit('expected ContractPathError')\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_configure_can_update_root_for_future_declarations() -> None:
    configure("alt.probe.root")
    try:
        contract = service(_fn("run", "alt.probe.root.mod"))
        assert contract.path == "mod.run"
        assert contract.owner == "mod"
    finally:
        configure("tests.contracts")
