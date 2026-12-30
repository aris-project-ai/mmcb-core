"""最小示例的组装根：配置根包、加载契约并绑定实现。"""

from __future__ import annotations

import importlib

import mmcb_core


def _greet(name: str) -> str:
    """示例实现：返回问候语。"""
    return f"你好，{name}！"


def assemble() -> None:
    """配置契约根包、导入契约树并绑定示例实现。"""
    mmcb_core.configure("contracts")
    contracts_package = importlib.import_module("contracts")
    mmcb_core.load_contracts(contracts_package)
    from contracts import greeting

    mmcb_core.reset()
    mmcb_core.set_assembled(frozenset({"greeting"}))
    greeting.greet.bind(_greet)
