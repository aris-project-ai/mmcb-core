# MMCB Core 决策记录

> 本记录放组织内部设计决策；对外生效的结论回写根目录 `STANDARD.md`。

## 1. API 门面：单一全局内核 + 可选注入（不引入多实例 Bus）

- 采用模块级全局门面（`@service` / `@event` / `bind` / `override` / `reset` / `set_assembled` / `services`），
  经 `configure(contracts_root, audit_sink=None, log_sink=None)` 设置契约根包、审计 sink 与日志 hook。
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

## 17. 包元数据（1A）

- 现在写 `pyproject.toml` 但不发版：名称 `mmcb-core`、导入名 `mmcb_core`、
  `requires-python = ">=3.14"`、`dependencies = []`、MIT、hatchling 构建，
  版本唯一源 `src/mmcb_core/__init__.py` 的 `__version__`（`dynamic = ["version"]`），
  不依赖 git tag 定版本（不用 hatch-vcs），clone 后无 tag 也能本地构建。
- 零运行期依赖由 `dependencies = []` 与本地检查守门。

## 18. 组织内采用与宿主职责（2）

- 交付 `examples/minimal/`（契约 + 组装根 + 测试三件套）与 `compliance/test_bus.py`
  （参数化，宿主复制后改一行 `CONTRACTS_ROOT`），两者排除在 wheel 外；不做脚手架生成器。
- 宿主职责写进 `STANDARD.md`：契约树、组装根、装配集来源、审计持久化 / 查询、日志接入、模块系统。

## 19. 与 Aris Lyra 的同步评估（3）

- **Core 可反哺 M²CB 的设计与现状**（对照 Aris 当前实现的细节见 §27）：
  1. `BusError` + 稳定点分 `code`：Aris 的 T9.5 已引入；但 `BindingConflict` / `OverrideError`
     的错误码尚未与 Core 标准对齐。
  2. `audit_sink` / `log_sink` 解耦：Aris 仍直接依赖 `core.audit` 与 loguru，T9.5 已评估暂不做。
  3. `load_contracts()` 的 `onerror` 汇总抛出：Aris 已采用；跳过规则仍只查末段名。
  4. 明确事件 handler 返回值忽略、分发期间不得 `reset()` 的边界：已补入 Aris 的 `MMCB.md` §6。
  5. `configure(contracts_root)` 替代硬编码 `_PACKAGE_PREFIX`：Aris 仍硬编码，T9.5 已评估暂不做。
- **Core 从 Aris 继承的好设计**（非反哺）：`emit()` 锁内复制订阅者列表、锁外同步分发
  （Aris `_kernel.py` 已如此实现）、`RLock` 护短临界区、订阅去重、审计只存元数据、
  `ServiceMissing` 状态分类（Core 无模块清单，精简为三态，见 §25）、`override` 恢复含未绑定态。
- **利大于弊的评估**：利是把已在 Aris 实战验证的语义沉淀为组织可复用底座、把内核与审计 / 前缀解耦、
  提供一致性守门套件，且不影响 Aris 主线；弊是多一套代码与文档、目前只有 Aris 一个真实消费者、
  长期可能漂移、接口面有变复杂风险。结论：**利略大于弊，但成立前提是轻量、慢推、以 Aris 实战为基线**——
  第一版内核保持约 300 行、纯标准库、不引入新概念；等第二个组织项目真正采用后再扩接口，
  若长期没有第二个消费者就停在 `0.1` 基线，不继续加复杂度。
- 同步纪律：不自动同步、不共享运行期包；按需单向移植并在 `design/` 记一笔；Aris Lyra 本体本轮不改。

## 20. 贡献者文档（5）

- `AGENTS.md` 是给 AI 的规则，与面向人的贡献者文档不算重复；现阶段不加 `CONTRIBUTING.md`，
  等有外部 / 第二位贡献者时再补。

## 21. 运维定案（本地优先）

- `scripts/check.sh` 为本地权威入口，写成 POSIX sh，不绑定特定 shell 或任何代码托管平台；
  pyproject 配 dev 依赖组与版本 `cache-keys`，`uv.lock` 入库。
- `.github/workflows/check.yml` 仅作为可选镜像调用 `sh scripts/check.sh`；删除整个 `.github/`
  不影响本地开发、检查与打包；不依赖 GitHub Packages / Pages / 自动合并。
- 版本不绑 git tag（不用 hatch-vcs），分发走本地 wheel/sdist 或 Git URL，不设 PyPI 自动发布。
- `main` 单分支，不引入 develop / release 双分支。

## 22. 同类调研后的松紧调整

- 调研样本：[blinker](https://github.com/pallets-eco/blinker)（字符串信号、随时 connect、同步发送）、
  [bubus](https://github.com/browser-use/bubus)（Pydantic 事件模型、随时 on、异步队列）、
  [AstrBot EventBus](https://opendeep.wiki/AstrBotDevs/AstrBot/3-architecture/3.2-event-bus)（全局队列 + dispatch 循环）、
  [structlog](https://github.com/hynek/structlog/blob/main/pyproject.toml)（全局 configure + 对内 strict、对外渐进）。
- 规律：同类普遍「松注册、弱诊断」；成熟库「对外严格、对内渐进」；守门与审计是应用规模产物。
- **放宽（Lyra 规模带来的紧）**：绑定入口由应用定义、推荐组装根但不限唯一入口；
  `set_assembled` 可选、未注入时状态按尚未装配处理、不做更细分类；宿主业务代码不强制全仓零错误 / 全局禁 `Any`；
  一致性测试套件可选运行、不强加宿主 CI；不限制宿主事件数量。
- **不放宽（MMCB 的立身之本）**：`@service` / `@event` 声明即契约、路径自动派生与唯一；
  `Service[**P, R]` 的 `ParamSpec` 签名校验与契约声明 / 内核禁裸 `Any`；未绑定显式 `ServiceMissing`；
  同步分发、订阅去重、异常逐个隔离、`reset()` 清空；审计只存元数据、sink 失败不影响业务。

## 23. 文档与变更流程

- 调研参照：[Keep a Changelog](https://keepachangelog.com/en/2.0.0/)（面向人、按版本分段、ISO 日期、
  `[Unreleased]` 置顶、Added / Changed / Fixed / Removed / Security 分类）、
  [pyOpenSci 打包指南](https://www.pyopensci.org/python-package-guide/documentation/repository-files/changelog-file.html)
  （Python 包把 `CHANGELOG.md` 作为仓库文档资产并配合 SemVer）、
  [Fowler ADR](https://www.martinfowler.com/bliki/ArchitectureDecisionRecord.html)
  （短文档记录单个决策的背景、选择与影响，不事后改写，由新决策取代）。
- 定案：根目录维护 `CHANGELOG.md` 记录面向使用者的变化，内部重构不进；`design/DECISIONS.md` 记录
  标准 / 架构决策；历史由 tag 与 git log 承担，不再另设其他变更文档。
- 标准变更先记 `design/DECISIONS.md` 再回写 `STANDARD.md`；面向使用者的变化同步写入 `CHANGELOG.md`。

## 24. 契约根参数与声明时序

- `configure(contracts_root: str)` 收 dotted 包名字符串（与 Aris 的包前缀同形态，纯词法配置、不导入任何包）；
  `load_contracts(package)` 收带 `__path__` 的常规包对象（扫描文件树需要包对象）。
- 契约路径在声明时派生，`configure` 必须在契约模块被 import 前调用；重复调用更新根包与 sink / hook，
  已声明契约的路径不变。
- 理由：参数类型各自贴合用途，避免 `configure` 产生 import 副作用；声明期校验路径最直接。

## 25. 缺失状态与装配集

- Core 不含模块清单，`ServiceMissing` 的状态只由 `set_assembled` 推断：未注入 →「尚未装配」；
  已注入且提供模块（路径首段）在集合内 →「已装配但未绑定」；不在集合内 →「模块已关闭」。
- 不做「归属模块未知」分类；未注入装配集时不强制更细诊断。

## 26. 审计与诊断接口形态

- 沿用 Aris 现有习惯：`ServiceInfo(path, owner, bound)` 按 path 升序；`AuditEntry` 不可变 dataclass，
  `kind` 用 `AuditKind`，`subscribers` 仅事件有值，`ts` 用单调时钟；`MemoryAuditSink(max_entries=1000)`
  线程安全环形缓冲，`recent(limit=None)` 新→旧，`summary()` 返回 `{calls, events, total}` 聚合。
- 形态细节以 `STANDARD.md` §13 为准。

## 27. 与 Aris Lyra 当前实现的一致性对照

- 对照范围：只读比对 Aris 的 `core/bus/_kernel.py`、`service/` 契约树、`tests/test_bus_*.py`、
  `docs/forAiDoc/MMCB.md`，并以 `compliance/test_bus.py` 同等逻辑对 Aris 契约树实跑只读核对。
- 实跑结果：契约树 167 个服务，路径升序 / 小写 / 唯一 / owner 一致全部通过；契约模块运行期
  import 边界 0 违规；`src/` 下旧字符串总线 API 调用 0 处。
- 主体语义一致：路径自动派生与唯一、绑定幂等与冲突、绑定方法去重、`override` 恢复与嵌套、
  `reset()` 清空绑定 / 订阅 / 装配集、事件按订阅顺序同步分发 / 去重 / 异常隔离 / 分发快照、
  审计成功失败、`services()` 按路径升序与 `owner` / `bound` 诊断。
- 有意保留的接口差异：缺失状态 Core 按 §25 精简为三态（Aris 保留模块清单与「归属模块未知」扩展
  及 core / system 特判）；审计与日志 Core 走可注入 sink（Aris 直接依赖 `core.audit` 与 loguru）；
  `AuditEntry` 用 `subscribers` 整型计数（Aris 为 `AuditRecord.detail="subscribers=N"` 且多 `wall_ts`）；
  `configure` / `load_contracts` 为 Core 新增入口。
- 需要 Aris 侧后续对齐的偏差（本轮不改 Aris 本体）：
  1. 错误码：Aris 为 `bus.service.binding_conflict` / `bus.service.override_error`，Core 标准 §11 为
     `bus.bind.conflict` / `bus.override.invalid`；Aris T9.5 晚于 Core 标准定稿，应以标准为准。
  2. 缺失状态文案：Aris「模块已装配但契约未绑定」「尚未装配（未调用 serve.assemble()）」与
     Core「已装配但未绑定」「尚未装配」不一致；共享一致性测试断言精确文案会对不上。
  3. 加载器跳过规则：Aris 只跳过末段名 `_` / `types`，嵌套在私有 / 类型子包内的模块仍会导入；
     Core 按相对路径任意段跳过。
- 轻量偏差保持现状：Core 服务调用审计捕获 `BaseException`（Aris 仅 `Exception`）；
  Core `override.__exit__` 未进入即抛 `OverrideError`（Aris 静默）；Aris 的 `ServiceMissing`
  多 `assembled` 属性；Aris 审计聚合只对 calls 计算 `avg_ms`，Core 对 calls / events 都计算。
- 结论：Core 语义未偏离 Aris 主体实现；偏差集中在错误码、状态文案与加载器细节，列入 Aris 侧
  后续单向同步清单，Core 本轮无需改语义。
