"""契约树加载器：跳过规则、错误汇总与真实包导入。"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from mmcb_core import configure, load_contracts, services


def _package(name: str) -> ModuleType:
    package = ModuleType(name)
    package.__path__ = []  # type: ignore[attr-defined]
    return package


def test_load_contracts_skips_private_and_types_modules(monkeypatch: pytest.MonkeyPatch) -> None:
    imported: list[str] = []
    modules = [
        SimpleNamespace(name="fakec.pub"),
        SimpleNamespace(name="fakec._private"),
        SimpleNamespace(name="fakec._private.mod"),
        SimpleNamespace(name="fakec.types"),
        SimpleNamespace(name="fakec.types.sub"),
        SimpleNamespace(name="fakec.sub.mod"),
    ]

    def fake_walk(path: object, prefix: str, onerror: object) -> object:
        assert list(path) == []
        assert prefix == "fakec."
        assert callable(onerror)
        return iter(modules)

    def fake_import(name: str) -> ModuleType:
        imported.append(name)
        return ModuleType(name)

    monkeypatch.setattr("mmcb_core._loader.pkgutil.walk_packages", fake_walk)
    monkeypatch.setattr("mmcb_core._loader.importlib.import_module", fake_import)
    load_contracts(_package("fakec"))
    assert imported == ["fakec.pub", "fakec.sub.mod"]


def test_load_contracts_collects_and_raises_import_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    modules = [
        SimpleNamespace(name="badc.broken_a"),
        SimpleNamespace(name="badc.broken_b"),
        SimpleNamespace(name="badc.good"),
    ]

    def fake_walk(path: object, prefix: str, onerror: object) -> object:
        return iter(modules)

    def fake_import(name: str) -> ModuleType:
        if name.endswith(("broken_a", "broken_b")):
            raise ImportError(f"boom-{name.rsplit('.', 1)[1]}")
        return ModuleType(name)

    monkeypatch.setattr("mmcb_core._loader.pkgutil.walk_packages", fake_walk)
    monkeypatch.setattr("mmcb_core._loader.importlib.import_module", fake_import)
    with pytest.raises(ImportError, match="契约声明加载失败") as exc:
        load_contracts(_package("badc"))
    text = str(exc.value)
    assert "badc.broken_a" in text
    assert "boom-broken_a" in text
    assert "badc.broken_b" in text
    assert "boom-broken_b" in text


def test_load_contracts_collects_walk_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def fake_walk(path: object, prefix: str, onerror: object) -> object:
        try:
            raise ImportError("scan-failed")
        except ImportError:
            onerror("fakec.broken_pkg")  # type: ignore[operator]
        seen.append("walked")
        return iter(())

    monkeypatch.setattr("mmcb_core._loader.pkgutil.walk_packages", fake_walk)
    with pytest.raises(ImportError) as exc:
        load_contracts(_package("fakec"))
    text = str(exc.value)
    assert "fakec.broken_pkg" in text
    assert "scan-failed" in text
    assert seen == ["walked"]


def test_load_contracts_requires_regular_package() -> None:
    with pytest.raises(TypeError, match="__path__"):
        load_contracts(ModuleType("not_a_package"))


def test_load_contracts_imports_real_contract_package(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package_dir = tmp_path / "loader_probe_pkg"
    package_dir.mkdir()
    (package_dir / "__init__.py").write_text("", encoding="utf-8")
    (package_dir / "items.py").write_text(
        "from mmcb_core import service\n"
        "\n"
        "@service\n"
        "def run(value: str) -> str:\n"
        "    raise NotImplementedError\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()
    configure("loader_probe_pkg")
    try:
        package = importlib.import_module("loader_probe_pkg")
        load_contracts(package)
        assert "items.run" in {info.path for info in services()}
        load_contracts(package)
        assert "items.run" in {info.path for info in services()}
    finally:
        configure("tests.contracts")
        for name in list(sys.modules):
            if name == "loader_probe_pkg" or name.startswith("loader_probe_pkg."):
                sys.modules.pop(name, None)


def test_legacy_string_api_not_exposed() -> None:
    import mmcb_core

    for name in ("provide", "call", "has_service", "emit", "subscribe"):
        assert not hasattr(mmcb_core, name)
