"""一致性测试套件：宿主复制后改一行 CONTRACTS_ROOT 即可运行。

覆盖：契约路径自动派生与唯一、服务诊断清单、契约模块运行期 import 边界、
契约签名禁裸 Any / 无参数容器、旧字符串总线 API 零引用。语义细节见 STANDARD.md。
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

from mmcb_core import configure, load_contracts, services

# 宿主只改这一行：自己的契约根包 dotted 名称。
CONTRACTS_ROOT = "app.contracts"

_LEGACY_CALLS = frozenset({"provide", "call", "has_service", "emit", "subscribe"})
_BARE_CONTAINERS = frozenset({"list", "dict", "set", "tuple", "frozenset"})
_SKIP_DIRS = frozenset({"tests", "test", "__pycache__", ".venv", ".git", "build", "dist"})


def _contract_package() -> ModuleType:
    configure(CONTRACTS_ROOT)
    package = importlib.import_module(CONTRACTS_ROOT)
    load_contracts(package)
    return package


def _package_dir(package: ModuleType) -> Path:
    return Path(next(iter(package.__path__))).resolve()


def _source_root(package: ModuleType) -> Path:
    root = _package_dir(package)
    for _ in CONTRACTS_ROOT.split("."):
        root = root.parent
    return root


def test_declared_service_paths_are_sorted_lowercase_and_unique() -> None:
    _contract_package()
    infos = services()
    paths = [info.path for info in infos]
    assert paths == sorted(paths)
    assert len(paths) == len(set(paths))
    for info in infos:
        assert info.path == info.path.lower()
        assert info.owner == info.path.split(".", 1)[0]


def test_contract_modules_only_import_stdlib_kernel_or_contract_tree_at_runtime() -> None:
    package = _contract_package()
    package_dir = _package_dir(package)
    violations: list[str] = []
    for path in sorted(package_dir.rglob("*.py")):
        relative = path.relative_to(package_dir)
        if relative.name == "__init__.py":
            suffix = ".".join(relative.parent.parts)
            module_name = CONTRACTS_ROOT if not suffix else f"{CONTRACTS_ROOT}.{suffix}"
            package_name = module_name
        else:
            module_name = f"{CONTRACTS_ROOT}.{'.'.join(relative.with_suffix('').parts)}"
            package_name = module_name.rsplit(".", 1)[0]
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in _runtime_imports(tree):
            for target in _imported_targets(node, package_name):
                if not _allowed_import(target):
                    violations.append(f"{path}: {target}")
    assert not violations, "契约模块运行期只允许依赖标准库、mmcb_core 与契约树自身：\n" + "\n".join(
        violations
    )


def test_contract_signatures_have_no_bare_any_or_bare_containers() -> None:
    package = _contract_package()
    package_dir = _package_dir(package)
    violations: list[str] = []
    for path in sorted(package_dir.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                bad = [
                    name
                    for annotation in _signature_annotations(node)
                    for name in _annotation_violations(annotation)
                ]
                if bad:
                    violations.append(f"{path}:{node.lineno}:{node.name}:{bad}")
    assert not violations, "契约签名不得出现裸 Any 或无参数容器名：\n" + "\n".join(violations)


def _signature_annotations(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[ast.expr]:
    args = fn.args
    annotations: list[ast.expr] = [
        arg.annotation
        for arg in [*args.posonlyargs, *args.args, *args.kwonlyargs]
        if arg.annotation is not None
    ]
    if args.vararg is not None and args.vararg.annotation is not None:
        annotations.append(args.vararg.annotation)
    if args.kwarg is not None and args.kwarg.annotation is not None:
        annotations.append(args.kwarg.annotation)
    if fn.returns is not None:
        annotations.append(fn.returns)
    return annotations


def _annotation_violations(annotation: ast.expr) -> list[str]:
    """返回注解中裸 Any 与无参数容器名的出现列表。"""
    bad: list[str] = []

    def visit(node: ast.expr | None) -> None:
        if node is None:
            return
        if isinstance(node, ast.Name):
            if node.id == "Any" or node.id in _BARE_CONTAINERS:
                bad.append(node.id)
            return
        if isinstance(node, ast.Attribute):
            if node.attr == "Any":
                bad.append("Any")
            return
        if isinstance(node, ast.Subscript):
            visit(node.slice)
            return
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.expr):
                visit(child)

    visit(annotation)
    return bad


def _is_type_checking_test(node: ast.expr) -> bool:
    if isinstance(node, ast.Name):
        return node.id == "TYPE_CHECKING"
    if isinstance(node, ast.Attribute):
        return node.attr == "TYPE_CHECKING"
    return False


def _runtime_imports(tree: ast.Module) -> list[ast.Import | ast.ImportFrom]:
    found: list[ast.Import | ast.ImportFrom] = []

    def visit(node: ast.AST) -> None:
        if isinstance(node, ast.If) and _is_type_checking_test(node.test):
            for child in node.orelse:
                visit(child)
            return
        if isinstance(node, ast.Import | ast.ImportFrom):
            found.append(node)
            return
        for child in ast.iter_child_nodes(node):
            visit(child)

    visit(tree)
    return found


def _imported_targets(node: ast.Import | ast.ImportFrom, package_name: str) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if node.level == 0:
        base = [node.module] if node.module else []
    else:
        relative = "." * node.level + (node.module or "")
        resolved = importlib.util.resolve_name(relative, package_name)
        base = [resolved] if resolved else []
    targets = list(base)
    for alias in node.names:
        if alias.name == "*":
            continue
        targets.extend(f"{item}.{alias.name}" for item in base)
    return targets


def _allowed_import(target: str) -> bool:
    top = target.split(".", 1)[0]
    if top in sys.stdlib_module_names or top == "mmcb_core":
        return True
    return target == CONTRACTS_ROOT or target.startswith(CONTRACTS_ROOT + ".")


def test_legacy_string_bus_api_has_no_references_in_source() -> None:
    package = _contract_package()
    root = _source_root(package)
    violations: list[str] = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if any(part in _SKIP_DIRS for part in relative.parts[:-1]):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        aliases = {"mmcb_core"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "mmcb_core" and alias.asname:
                        aliases.add(alias.asname)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name) and func.id in _LEGACY_CALLS:
                    violations.append(f"{path}:{node.lineno}: {func.id}()")
            elif isinstance(node, ast.ImportFrom) and node.module == "mmcb_core":
                for alias in node.names:
                    if alias.name in _LEGACY_CALLS:
                        violations.append(
                            f"{path}:{node.lineno}: from mmcb_core import {alias.name}"
                        )
            elif (
                isinstance(node, ast.Attribute)
                and node.attr in _LEGACY_CALLS
                and isinstance(node.value, ast.Name)
                and node.value.id in aliases
            ):
                violations.append(f"{path}:{node.lineno}: {node.value.id}.{node.attr}")
    assert not violations, "源码中不得出现旧字符串总线 API：\n" + "\n".join(violations)
