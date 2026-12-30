# MMCB Core 标准

> 状态：契约（内部决策见 `design/DECISIONS.md`）
> 许可证：MIT · 最低 Python：3.14

MMCB Core 是 Aris Project AI 组织面向 Python 软件的**进程内、类型化、契约先行的跨模块通讯内核**。
代码使用中性命名（`bus` / `Service` / `Event`），不出现 MMCB 字样。
本文只写标准本身；组织内部的设计讨论与过程文档放 `design/`。

## 1. 已定事项

- **名称与归属**：MMCB Core，组织仓库 `aris-project-ai/mmcb-core`，许可证 MIT。
- **最低 Python**：3.14。版本跟进策略：发一个跟一个，或出现重大语法 / 功能更新时再跟。
- **分发**：本地构建 wheel / sdist 或 Git URL 引用；不设 PyPI 自动发布。
- **与 Aris Lyra 的关系**：各自维护一套运行期实现，共享语义规范与一致性测试；
  不共享运行期包依赖。Core 是通用底座，不承载 Lyra 的模块开关、装配编排与项目配置。
- **语义基线**：服务 / 事件契约、绑定、缺失、事件分发与审计语义继承 M²CB 契约，下文为通用化表述。

## 2. 定位与边界

- **单进程**：所有模块在同一进程内，跨模块服务调用与事件通知都经总线；模块之间禁止直接 import。
- **只承载通讯**：总线是服务契约、绑定、调用与事件分发的唯一入口，同时保留轻量调用审计。
- **不走总线**：对象构造 / 依赖注入、同模块内部调用、纯类型引用、应用组装根。
- **明确不做**：依赖注入容器、插件系统、服务发现、版本协商、异步事件总线、消息队列、
  重试 / 死信、跨进程通讯、内部 HTTP 化、分布式追踪、持久化审计（宿主可自行持久化）。

## 3. 契约命名空间与路径规则

- 契约声明位于应用自己的契约包下的模块树中；**相对该契约根包的模块路径 + 函数名自动等于服务路径**，
  不手写服务名字符串。路径校验唯一，不允许两处声明同一路径。
- 路径全部小写、点分、模块优先；第一段是归属模块或基础域。
- 函数与子模块同名冲突（同一路径既想当服务又想当命名空间）收进子模块解决。
- 契约模块在运行期只允许依赖标准库与内核；业务类型只能经 `TYPE_CHECKING` 引用，不得 import 业务模块。
- 声明文件只定义契约与纯类型；不产生任何注册、连接、文件或配置副作用。

## 4. 服务契约与绑定

- 一个服务是被 `@service` 装饰的类型化函数声明，签名即契约，声明成为 `Service[**P, R]` 对象：
  - `service.<路径>(...)`：直接调用已绑定实现；参数与返回值类型由声明推导；
  - `service.<路径>.bind(impl)`：绑定实现；`impl` 必须与声明签名一致（由静态类型检查保证）；
  - `service.<路径>.bound`：该服务当前是否已绑定，用于显式可选能力判断；
  - `service.<路径>.override(impl)`：仅测试使用的上下文管理器，临时替换实现并在退出时恢复。
- 幂等与冲突：同一实现对象重复 `bind` 幂等；已绑定不同实现再次 `bind` 直接抛错，不静默覆盖；
  只有 `override` 允许测试临时替换，进入与退出都必须恢复原绑定。
- **契约声明与内核自身**的签名必须完整标注参数与返回值；`Any`、无参数泛型、隐式可选都不允许出现在契约签名中。
  结构化数据优先用 `TypedDict`（JSON 形态）或 dataclass（行为 / 领域对象）；枚举用 `StrEnum` / `Literal`。
  第三方或动态 JSON 边界先归一为明确的类型 / 类型别名再进入契约；`**kwargs` 不得以裸 `Any` 出现。
  宿主业务代码的检查严格度由宿主自定，不强制全仓零错误或全局禁 `Any`。
- 进程内每个契约只有一份实现（单槽）；需要多实例时由调用方显式传参，不建多实例注册表或作用域。

## 5. 注册与生命周期

- **绑定入口由应用定义，推荐组装根**：构造器、普通 import、路由、命令不自行绑定服务，不依赖 import 副作用；
  Core 不强制唯一的 `assemble` 流程。
- 组装开始时重置总线（服务绑定、事件订阅与装配状态），再注入本次实际装配的模块集合；
  重复装配不累积订阅，也不残留已关闭模块的服务。
- `reset()` 与 `services()` 是生命周期 / 诊断入口，不用于业务调用；`services()` 返回已声明的契约路径、
  提供方与绑定状态。测试通过 `reset()` 与 `override()` 隔离，不直接修改总线内部字典或订阅表。
- 装配集 `set_assembled` 可选：应用注入模块集合后启用 `ServiceMissing` 的状态分类；
  未注入时状态按「尚未装配」处理，不强制更细的状态诊断。

## 6. 缺失、调用与报错

- 对未绑定契约的直接调用一律抛 `ServiceMissing`，不返回 `None`、不回退到宽松模式。
- `ServiceMissing` 必须说明：服务路径、提供模块、当前状态与修复提示。状态按装配集判定：
  未注入装配集（`assembled()` 为 `None`）→「尚未装配」；已注入且提供模块（路径首段）在集合内 →
  「已装配但未绑定」；已注入且提供模块不在集合内 →「模块已关闭」。Core 不含模块清单，不做
  「归属模块未知」分类；不做拼写纠错或模糊匹配。
- 不提供预探测或未绑定回落；可选能力在调用点显式写 `if service.<路径>.bound:`，必需依赖直接调用。
- 绑定实现内部抛出的异常原样透传；调用审计记为失败，不吞异常、不改变业务异常类型。

## 7. 事件

- 事件也是类型化契约：以 `@event` 声明函数签名，成为 `Event[**P]` 对象；路径同样自动派生。
- 发布：`service.<路径>.emit(...)`；订阅：`service.<路径>.subscribe(handler)`，handler 签名受类型检查。
- 事件在发布方线程**同步**分发；订阅者异常逐个隔离并经可选 `log_sink` 记录（默认 `warnings.warn`），
  不影响其他订阅者与发布方。handler 返回值忽略，按订阅顺序调用，不提供优先级、返回值收集、
  异步队列 / 重试 / 死信。慢任务由订阅者自行移出热路径。
- 同一个 handler 对同一事件只订阅一次；`reset()` 清空全部订阅。无订阅者的事件是合法空操作，但审计仍记录发布。

## 8. 审计

- 每次已绑定服务的调用、每次事件的发布都记录一条审计：类型（call / event）、契约路径、耗时、成功与否；
  事件额外记录订阅者数量。审计失败不影响业务调用。
- 审计只存元数据，不记录参数正文与返回值内容；环形缓冲与保留规模由宿主决定。
- 审计是轻量调用流水，不是分布式追踪、采样系统或持久化日志。

## 9. 验证与守门

- 内核与契约声明经静态类型检查验证；`Service` 的 `ParamSpec` 保证绑定实现签名与声明一致，
  检查严格度按 §11 宽松基线；一致性测试套件供宿主可选运行，不强加宿主 CI。
- 守门测试至少覆盖：路径唯一与自动派生、未绑定缺失分类、重复绑定 / 幂等、`override` 恢复、`reset` 隔离、
  事件去重与异常隔离、审计成功失败、模块关闭 / 装配缺项、契约模块不运行期 import 业务模块、
  旧字符串总线 API 在源码中零引用。
- 本地权威检查入口为 `scripts/check.sh`；CI 仅作为可选镜像调用同一入口。
- 随仓交付 `examples/minimal/`（契约 + 组装根 + 测试三件套）与 `compliance/test_bus.py`
  （宿主复制后改一行 `CONTRACTS_ROOT`）；两者不随发行包分发，不做脚手架生成器。
- 不留兼容层或新旧 API 双轨；旧字符串 API（`provide(name, fn)` / `call(name)` / `has_service(name)` /
  `emit(name)` / `subscribe(name)`）不得存在。

## 10. Core 接口形态

- **单一全局内核**：`@service` / `@event` / `bind` / `bound` / `override` / `emit` / `subscribe` /
  `configure` / `reset` / `set_assembled` / `assembled` / `services` 为模块级入口；不提供多实例 `Bus`。
- **可选配置**：`configure(contracts_root, audit_sink=None, log_sink=None)` 设定契约根包、审计 sink 与日志 hook；
  不传审计 sink 时使用内置内存环形缓冲，不强制注入任何组件。
- **运行期依赖**：仅 Python 标准库。包名 `mmcb_core`。
- **审计接口**：`AuditEntry`（`kind` / `path` / `duration` / `ok` / `subscribers` / `ts`，不含参数正文）
  与 `AuditSink.record(entry)`；`kind` 为 `AuditKind`（`call` / `event`），`subscribers` 仅事件有值；
  默认 `MemoryAuditSink` 随包提供。
- **契约树加载器**：可选 `load_contracts(package)`，由应用显式调用，内核不自动扫描；
  `package` 为带 `__path__` 的常规包对象，导入失败必须汇总抛出，不得静默忽略。
- **版本**：从 `0.1.0` 起按 SemVer；Python 版本跟进策略见 §1。

## 11. 异常、并发与工程基线

- 异常统一继承 `BusError`，带稳定点分 `code`：`ServiceMissing`（`bus.service.missing`）、
  `ContractPathError`（`bus.contract.path`）、`DuplicateContract`（`bus.contract.duplicate`）、
  `BindingConflict`（`bus.bind.conflict`）、`OverrideError`（`bus.override.invalid`）。
  订阅者异常逐个隔离，经可选 `log_sink` 记录（默认 `warnings.warn`），不影响发布方与其他订阅者。
- 全局 `threading.RLock()` 只保护绑定 / 订阅 / 装配集的短临界区；`emit()` 复制订阅者列表后在锁外同步分发；
  分发期间不得 `reset()`。
- 代码标识符英文、注释与 docstring 中文，且不出现 MMCB / Core 字样。
- 检查基线宽松：mypy 只查内核包、不开 strict；ruff 基础规则 + 格式化，行宽 100；Python ≥3.14。
- SemVer：`0.x` 允许破坏性变更无弃用期；`1.0` 冻结路径派生、`Service` / `Event` 公开签名、
  `ServiceMissing` 状态、`AuditEntry` 字段与 `reset()` 语义，此后只增不删。
- 一致性测试以参数化测试文件 + 最小示例交付，Python 3.14 起，不设内核覆盖率硬门槛。

## 12. 工程接口细则

- 配置入口：`configure(contracts_root, audit_sink=None, log_sink=None)`；`contracts_root` 为 dotted 包名字符串
  （如 `app.contracts`），须在契约模块被 import 前调用；重复调用更新根包与 sink / hook，已声明契约的路径不变；
  `log_sink` 为 `Callable[[str, BaseException], None]`，默认 `warnings.warn`。
  `audit_sink` / `log_sink` 抛出的异常一律被内核捕获忽略，绝不影响业务调用。
- `override` 仅测试使用，不加运行期开关，靠约定与守门测试约束；进入与退出都必须恢复原绑定。
- 不规定应用侧契约目录名，只要求带 `__path__` 的常规包；`load_contracts()` 的导入失败必须汇总抛出。

## 13. 核心 API 契约

以下为公开入口的形态约定（签名即契约，实现不属本文）：

```python
@service  # fn: Callable[P, R] -> Service[P, R]
@event    # fn: Callable[P, None] -> Event[P]

service.<path>(*args, **kwargs) -> R          # 调用已绑定实现
service.<path>.bind(impl: Callable[P, R])     # 绑定实现
service.<path>.bound -> bool                  # 是否已绑定
service.<path>.override(impl)                 # 仅测试：上下文管理器，退出恢复
service.<path>.emit(*args, **kwargs)          # 事件发布（同步）
service.<path>.subscribe(handler)             # 事件订阅（去重）

configure(contracts_root: str, audit_sink=None, log_sink=None)
reset()                    # 清空绑定 / 订阅 / 装配集
set_assembled(modules)     # 注入本次装配的模块集合
assembled()                # 读取装配集
services()                 # 诊断清单：path / owner / bound
load_contracts(package)    # 可选：扫描并导入契约模块
```

- `services()` 每项为 `ServiceInfo(path, owner, bound)`，按 `path` 升序。
- `AuditEntry` 为不可变 dataclass：`kind`（`AuditKind`：`call` / `event`）/ `path` / `duration` / `ok` /
  `subscribers`（仅事件有值，调用为 `None`）/ `ts`（单调时钟）；`AuditSink.record(entry)`。
- 默认 `MemoryAuditSink(max_entries=1000)`：线程安全环形缓冲，`recent(limit=None)` 新→旧返回；
  `summary()` 返回 `{calls, events, total}`（按路径聚合 `count` / `total_ms` / `errors` / `avg_ms`）。
- `log_sink`：`Callable[[str, BaseException], None]`；默认 `warnings.warn`。
- `BusError` 及子类见 §11；事件 handler 返回 `None`，返回值忽略。

## 14. 最小接入次序

1. 应用在自己的契约包下声明 `@service` / `@event`（只定义签名与类型，无副作用）。
2. 在导入契约模块前调用 `configure(contracts_root="...")`，可选注入 `audit_sink` / `log_sink`。
3. 用 `load_contracts(package)` 导入契约树，或由宿主显式 import。
4. `reset()` 后 `set_assembled(...)`，由组装根显式对需要的契约调用 `.bind(impl)`；
   构造器、import、路由与命令不自行绑定。
5. 跨模块调用直接 `service.<路径>(...)`；可选能力显式判 `.bound`；
   装配集变化时重新 `reset()` 并重复第 4 步，不累积订阅。
6. 测试用 `reset()` + `override()` 隔离，不直接改内部字典。

## 15. 宿主职责

Core 只提供内核语义；以下由采用 Core 的应用自行提供：契约树与契约根包、组装根与显式绑定、
装配集来源、审计持久化与查询、日志接入、模块系统与开关。
