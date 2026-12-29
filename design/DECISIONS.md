# MMCB Core 决策记录

> 本记录放组织内部设计决策；对外生效的结论回写根目录 `STANDARD.md`。

## 1. API 门面：单一全局内核 + 可选注入（不引入多实例 Bus）

- 采用模块级全局门面（`@service` / `@event` / `bind` / `override` / `reset` / `set_assembled` / `services`），
  经 `configure(contracts_root, audit_sink=None)` 设置契约根包与审计 sink。
- 决策依据：MMCB 语义本身是「单进程、每契约单槽」，同进程多套总线没有使用场景；
  `@service` 在 import 期构造契约对象，多实例会带来「装饰器归属哪个 Bus」的根本复杂性；
  Aris 现有 493 行守门测试全程靠 `reset()` + `override()` 隔离，已证明够用。
- Python 生态先例：`logging` / `structlog` 的「全局配置 + 每文件便捷入口」是成熟形态。
- 避免「一切皆插件」：审计 sink 与加载器都是**可选**的，不传即用内置实现，内核不强制注入任何组件。

## 2. 包名与依赖

- 包名 `mmcb_core`。
- 内核运行期依赖：仅 Python 标准库（日志、配置、持久化全部由宿主决定）。

## 3. 审计接口

- `AuditEntry` 为不可变 dataclass，字段与标准 §8 一致：`kind`（call / event）、`path`、
  `duration`、`ok`、`subscribers`（仅 event），另带单调 `ts` 供排序；不含参数正文与返回值。
- `AuditSink` Protocol：`record(self, entry: AuditEntry) -> None`。
- 随包提供默认 `MemoryAuditSink`（线程安全环形缓冲 + `recent` / `summary`），默认即可用，
  宿主可注入自己的 sink；不读取任何 TOML 配置。
- Aris 自己的 `core.audit.recent` / `core.audit.summary` 契约服务留在 Aris，不进 Core。

## 4. 契约树加载器

- 收进内核作可选工具 `load_contracts(package)`：用 `pkgutil.walk_packages` 导入该包下全部契约模块，
  跳过 `_` 前缀与 `types`；内核**不自动扫描**，避免 import 副作用，由应用自行决定何时调用。
- Aris 侧 `service/__init__.py` 以后可简化为调用它；本决策不要求改 Aris 本体。

## 5. 版本、发布与推进节奏

- 版本号从 `0.1.0` 起，按 SemVer；主线仍是 Aris Lyra，MMCB Core 时不时推进即可，不急于发版。
- 一致性合规测试套件以 Aris 现有总线守门测试为基线，参数化宿主契约根包，
  作为开发期对照运行，不引入运行期包依赖。

## 6. 异常体系与错误码

- 调研参照：`psycopg` 把 SQLSTATE 挂在异常属性（`pgcode`）、[Pydantic](https://pydantic.dev/docs/validation/latest/api/pydantic/errors/) 用
  `PydanticErrorMixin` 提供结构化错误、Python 标准库 `OSError.errno`、JSON-RPC `code`，
  以及组织内 Aris 推理层的 `model.*` / `device.*` / `busy.*` 错误码——共同形态是「机器可读 code + 人类可读消息」。
- 定义 `BusError` 基类，带稳定点分 `code` 与可读消息；子类：`ServiceMissing`
  （`bus.service.missing`，附路径 / 提供模块 / 装配状态）、`ContractPathError`（`bus.contract.path`）、
  `DuplicateContract`（`bus.contract.duplicate`）、`BindingConflict`（`bus.bind.conflict`）、
  `OverrideError`（`bus.override.invalid`）。
- 订阅者异常不进异常层次：逐个隔离并交宿主日志 hook，不中断发布方与其他订阅者。

## 7. 并发与重入

- 参照 [blinker](https://blinker.readthedocs.io/en/stable/) 等同步信号库的做法：全局 `threading.RLock()`
  只保护绑定表 / 订阅表 / 装配集的短临界区；事件在发布方线程同步分发。
- `emit()` 先在锁内复制订阅者列表，再在锁外逐个调用 handler；handler 内允许 `bind` / `emit` / `subscribe`，
  但**不得在 handler 内 `reset()`**（分发期间清空总线属误用，标准不保证其行为）。

## 8. 静态检查与代码风格（宽松基线）

- mypy 只检查内核包，不开 `strict`、不要求全仓零错误；契约签名仍按标准 §4 禁裸 `Any`（这是语义要求，不是检查严格度）。
- ruff 用基础规则 + 格式化，行宽 100、UTF-8 / LF，不引入激进规则集。
- 标识符英文、注释与 docstring 中文；代码标识符不出现 MMCB / Core 字样（中性命名，沿用 M²CB 契约）。
- Python ≥3.14，允许使用新特性但不强求。

## 9. 兼容与 SemVer 边界

- `0.x` 期间允许破坏性变更、不设弃用期；主线仍是 Aris Lyra，本仓不急于发版。
- `1.0` 冻结核心语义：路径派生规则、`Service` / `Event` 公开方法签名、`ServiceMissing` 状态、
  `AuditEntry` 字段、`reset()` 语义；此后字段与可选参数只增不删，语义变更需 major + 迁移说明。

## 10. CI 与一致性测试交付

- Python 测试矩阵从 3.14 起；内核覆盖率不设硬门槛。
- 一致性合规测试以 Aris 现有总线守门测试为基线，参数化宿主契约根包，
  以参数化测试文件 + 最小示例交付，作为开发期对照运行；不引入运行期包依赖，不上 pytest plugin。

## 11. 文档准入

- 仓库根只留标准正文，`design/` 放内部设计与讨论；结论回写标准。
- 标准不写服务表 / 配置表 / 文件名清单 / 行号；同一事实只在一处写完整。
## 12. 契约根包布局与加载器错误处理

- 调研依据：Python pkgutil.walk_packages 官方文档指出该函数必须导入所有包以读取 __path__，
  且未提供 onerror 时会静默忽略 ImportError。
- Core 不规定应用侧契约目录名（可为 service/ / contracts/ 等），只要求常规包（带 __init__.py 与 __path__）
  及子模块树；文档提供最小示例，不强制布局。
- load_contracts(package) 跳过 _ 前缀与 types，必须传 onerror 并把导入失败汇总抛出，
  不允许静默吞掉坏契约（否则服务会凭空缺席）。

## 13. 宿主日志 hook 与 sink 失败策略

- configure(contracts_root, audit_sink=None, log_sink=None)：log_sink 为可选
  Callable[[str, BaseException], None]，用于接收订阅者异常隔离等 warning。
- 默认不传时用标准库 warnings.warn（零配置、无第三方依赖）；宿主可接入自己的 logging。
- audit_sink 与 log_sink 抛出的任何异常一律被内核捕获忽略，绝不影响业务调用与事件分发。

## 14. 事件返回值与调用顺序

- 事件 handler 签名为 Callable[P, None]，返回值忽略，按订阅顺序同步调用；
  不提供优先级、返回值收集或异步队列（区别于 blinker 的 Signal.send()）。
- 理由：事件只做通知；需要请求 / 响应时应走 Service，避免把事件当 RPC 用。

## 15. override 的运行期边界

- 不加运行期开关或权限模式，仅靠「仅测试使用」约定 + 上下文管理器语义（进入替换、退出恢复原绑定或未绑定态）。
- 生产源码零 override 由各应用自己的守门测试检查；加开关会滑向 DI 容器，违背定位。

## 16. 一致性测试套件的接入方式

- 交付可复制的参数化 pytest 测试文件 + 最小示例；宿主在文件中设一行 CONTRACTS_ROOT 即可运行。
- 不引入 pytest plugin、环境变量隐式状态或运行期包依赖。
- 「旧字符串 API 零引用」AST 扫描范围：宿主全部 Python 源码（测试目录可排除）。
