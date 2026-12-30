# Changelog

本文件记录面向使用者的重要变化，格式参照 Keep a Changelog；版本号遵循 SemVer。

## [Unreleased]

### Added

- 实现类型化进程内契约总线内核：`@service` / `@event` 自动派生路径、绑定幂等与冲突检测、
  `override` 测试替换、未绑定 `ServiceMissing` 装配状态分类、事件同步分发与异常隔离。
- 提供审计元数据接口 `AuditEntry` / `AuditKind` / `AuditSink` 与默认 `MemoryAuditSink`。
- 提供可选契约树加载器 `load_contracts(package)` 与 `services()` 诊断清单。
- 交付守门测试、`examples/minimal/` 最小示例与 `compliance/test_bus.py` 一致性测试套件。
