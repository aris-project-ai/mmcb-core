# MMCB Core

[![check](https://github.com/aris-project-ai/mmcb-core/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/aris-project-ai/mmcb-core/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.14%2B-blue)

MMCB Core 是 Aris Project AI 组织面向 Python 软件的**进程内、类型化、契约先行的跨模块通讯内核**。

模块之间通过声明成契约的服务与事件协作：`@service` / `@event` 的签名就是接口契约，契约路径由模块路径与函数名自动派生；服务通过显式绑定接入实现，未绑定调用直接抛出带装配状态的 `ServiceMissing`，事件在发布方线程同步分发并保留轻量调用审计。

当前状态：契约 + 内核实现（Python ≥ 3.14、运行期零依赖、MIT）。主线仍是 Aris Lyra；本仓作为组织内可复用的通用底座，不承载 Lyra 的模块开关、装配编排与项目配置。

## 特性

- **契约即接口**：`@service` / `@event` 声明即契约，路径自动派生并校验唯一，不手写服务名字符串。
- **显式绑定**：`bind()` / `bound` / `override()`；同一实现重复绑定幂等，冲突显式报错，`override` 仅供测试临时替换。
- **缺失可定位**：未绑定调用抛 `ServiceMissing`，说明路径、提供模块、装配状态与修复提示。
- **同步事件**：订阅去重、按订阅顺序同步分发、逐个隔离订阅者异常（经 `log_sink`，默认 `warnings.warn`）。
- **轻量审计**：每次调用 / 事件发布记录元数据 `AuditEntry`，默认 `MemoryAuditSink` 提供环形缓冲与聚合视图，可注入自定义 `AuditSink`。
- **纯标准库**：运行期零依赖，单一全局内核，不提供多实例总线或依赖注入容器。

## 安装

尚未发布到 PyPI。可通过 Git URL 或本地构建 wheel / sdist 接入：

```sh
uv add "git+https://github.com/aris-project-ai/mmcb-core.git"
# 或
pip install "git+https://github.com/aris-project-ai/mmcb-core.git"
```

也可以克隆仓库后本地构建：

```sh
git clone https://github.com/aris-project-ai/mmcb-core.git
cd mmcb-core
uv build
```

## 快速开始

最小示例见 [`examples/minimal/`](examples/minimal/)。下面是一个最小接入流程。

声明契约：

```python
# myapp/contracts/greeting.py
from mmcb_core import event, service


@service
def greet(name: str) -> str:
    """向 name 打招呼。"""
    raise NotImplementedError


@event
def greeted(name: str) -> None:
    """问候完成后广播。"""
    raise NotImplementedError
```

在组装根中配置根包并绑定实现：

```python
# myapp/assembly.py
import importlib

import mmcb_core


def assemble() -> None:
    mmcb_core.configure("myapp.contracts")  # 必须在导入契约模块前配置契约根包
    contracts = importlib.import_module("myapp.contracts")
    mmcb_core.load_contracts(contracts)
    from myapp.contracts import greeting

    mmcb_core.reset()
    mmcb_core.set_assembled(frozenset({"greeting"}))
    greeting.greet.bind(lambda name: f"你好，{name}！")
```

调用服务并发布事件：

```python
# 使用
from myapp.assembly import assemble


def main() -> None:
    assemble()
    from myapp.contracts import greeting

    greeting.greeted.subscribe(lambda name: print(f"已问候 {name}"))
    print(greeting.greet("Aris"))
    greeting.greeted.emit("Aris")


if __name__ == "__main__":
    main()
```

要点：

- 契约根包须是带 `__init__.py` 的常规包；`configure()` 必须在契约模块被 import 前调用。
- `load_contracts()` 可选，用于显式扫描并导入契约包下全部契约模块（跳过 `_` 前缀与 `types`）。
- 可选能力在调用点先判断 `service.<路径>.bound`；必需依赖直接调用，让装配缺陷原地暴露。

## 核心语义

- 服务调用直接调用契约对象：`greeting.greet(...)`；绑定实现用 `.bind(impl)`，测试替换用 `with service.override(impl):`。
- 事件发布用 `.emit(...)`，订阅用 `.subscribe(handler)`；无订阅者时是合法空操作。
- `reset()` 清空全部绑定、订阅与装配集（不动契约声明与配置）；`configure(contracts_root, audit_sink=None, log_sink=None)` 配置根包与 sink / hook。
- 明确不做：依赖注入容器、插件系统、服务发现、异步事件总线、重试 / 死信、跨进程通讯、内部 HTTP 化、分布式追踪、持久化审计。

完整契约与边界见 [`STANDARD.md`](STANDARD.md)。

## 文档

- [标准正文](STANDARD.md)：定位、契约规则、接口形态与守门要求
- [变更记录](CHANGELOG.md)
- [最小示例](examples/minimal/)
- [一致性测试套件](compliance/test_bus.py)：复制到宿主后改 `CONTRACTS_ROOT` 即可运行
- [内部设计决策](design/DECISIONS.md)

## 开发

需要 Python ≥3.14 与 [uv](https://docs.astral.sh/uv/)：

```sh
uv sync
bash scripts/check.sh          # ruff check / format + mypy + pytest
uv run pytest -q examples/minimal
uv build                       # 本地构建 wheel / sdist
```

`scripts/check.sh` 是本地权威检查入口；CI 仅作为可选镜像调用同一入口。

## 与 Aris Lyra 的关系

各自维护一套运行期实现，共享语义规范与一致性测试，不共享运行期包依赖。MMCB Core 是通用底座，不承载 Lyra 的模块开关、装配编排与项目配置；主线仍是 Aris Lyra，本仓时不时推进即可。

## 许可证

[MIT](LICENSE)
