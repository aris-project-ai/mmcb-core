"""契约树加载器：显式导入契约包下全部契约模块并汇总导入失败。"""

from __future__ import annotations

import importlib
import pkgutil
import sys
from types import ModuleType


def load_contracts(package: ModuleType) -> None:
    """扫描并导入包下全部契约模块（跳过 _ 前缀与 types）；坏契约汇总抛出。"""
    path = getattr(package, "__path__", None)
    if path is None:
        raise TypeError("load_contracts 需要带 __path__ 的常规包对象")
    name = package.__name__
    errors: list[str] = []

    def _onerror(module_name: str) -> None:
        exc = sys.exc_info()[1]
        errors.append(f"扫描契约模块 {module_name} 失败：{exc!r}")

    for info in pkgutil.walk_packages(path, prefix=f"{name}.", onerror=_onerror):
        relative_parts = info.name[len(name) + 1 :].split(".")
        if any(part.startswith("_") or part == "types" for part in relative_parts):
            continue
        try:
            importlib.import_module(info.name)
        except Exception as exc:  # noqa: BLE001 —— 汇总全部坏契约后统一抛出
            errors.append(f"导入契约模块 {info.name} 失败：{exc!r}")
    if errors:
        raise ImportError("契约声明加载失败：\n" + "\n".join(errors))
