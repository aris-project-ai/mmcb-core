"""总线异常体系：统一基类与稳定错误码。"""

from __future__ import annotations


class BusError(RuntimeError):
    """总线契约与绑定错误的统一基类。"""

    code: str = "bus.error"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        if code is not None:
            self.code = code


class ContractPathError(BusError):
    """契约声明路径非法或不在契约根包内。"""

    code = "bus.contract.path"


class DuplicateContract(BusError):
    """同一契约路径重复声明。"""

    code = "bus.contract.duplicate"


class BindingConflict(BusError):
    """契约已绑定其他实现，拒绝覆盖。"""

    code = "bus.bind.conflict"


class OverrideError(BusError):
    """测试覆盖上下文使用非法。"""

    code = "bus.override.invalid"


class ServiceMissing(BusError):
    """服务契约未绑定（直接调用未绑定契约时抛出）。"""

    code = "bus.service.missing"

    def __init__(self, path: str, owner: str, state: str) -> None:
        self.path = path
        self.owner = owner
        self.state = state
        hint = "检查组装根是否装配并绑定了该契约；可选能力先判断 .bound"
        super().__init__(f"服务契约 {path} 未绑定（提供模块 {owner}；{state}）；{hint}")
