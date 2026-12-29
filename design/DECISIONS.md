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
