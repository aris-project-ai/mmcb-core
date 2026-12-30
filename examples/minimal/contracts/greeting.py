"""最小示例契约：声明一个服务与一个事件。"""

from __future__ import annotations

from mmcb_core import event, service


@service
def greet(name: str) -> str:
    """返回对同名的问候语。"""
    raise NotImplementedError


@event
def greeted(name: str) -> None:
    """问候完成后发布。"""
    raise NotImplementedError
