"""内核依赖与打包元数据守门：运行期仅标准库、零第三方依赖。"""

from __future__ import annotations

import ast
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KERNEL_DIR = ROOT / "src" / "mmcb_core"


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


def test_kernel_runtime_imports_are_stdlib_or_relative() -> None:
    violations: list[str] = []
    for path in sorted(KERNEL_DIR.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in _runtime_imports(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif node.level > 0:
                continue
            else:
                names = [node.module or ""]
            for name in names:
                top = name.split(".", 1)[0]
                if top and top != "__future__" and top not in sys.stdlib_module_names:
                    violations.append(f"{path.relative_to(ROOT)}: {name}")
    assert not violations, "内核运行期只能导入标准库或相对模块：\n" + "\n".join(violations)


def test_project_declares_no_runtime_dependencies() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = data["project"]
    assert project["dependencies"] == []
    assert project["dynamic"] == ["version"]
    assert data["tool"]["hatch"]["version"]["path"] == "src/mmcb_core/__init__.py"
    match = re.fullmatch(r">=(\d+)\.(\d+)", project["requires-python"])
    assert match is not None
    assert (int(match.group(1)), int(match.group(2))) >= (3, 14)
