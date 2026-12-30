"""测试用契约声明。"""

from __future__ import annotations

from mmcb_core import event, service


@service
def echo(value: str) -> str:
    """原样返回输入。"""
    raise NotImplementedError


@service
def add(a: int, b: int = 1) -> int:
    """按声明提供默认参数。"""
    raise NotImplementedError


@event
def ping(value: str) -> None:
    """测试事件。"""
    raise NotImplementedError
