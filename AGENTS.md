# AGENTS.md

> 本文件是 MMCB Core 仓库的最高权威与通用规则；对外标准见 `STANDARD.md`，内部设计讨论见 `design/`。

## 1. 权威与文档分层

- 取用顺序：`AGENTS.md` > `STANDARD.md` > `design/`。
- 仓库根只留标准（`README.md` / `STANDARD.md` / `LICENSE` / `.gitignore`）；内部设计、商讨与过程文档放 `design/`，
  结论回写 `STANDARD.md`。标准只写当前有效结论，不堆历史、不留增量叠层，同一事实只一处。
- 标准不写服务表 / 配置表 / 文件名清单 / 行号。

## 2. 与 Aris Lyra 的关系

- 各自维护一套运行期实现，共享语义规范与一致性测试；不共享运行期包依赖。
- 主线仍是 Aris Lyra；本仓时不时推进即可，不急于发版，不动 Aris 本体（除非开发者明确要求）。

## 3. Git 流程

- **Conventional Commit，中文描述**：`<type>(<scope>): 简短中文描述`，type 取
  `feat|fix|docs|refactor|chore|test|build|ci|perf|style|revert`。
- body：空行后用 `-` 分条列出改了什么，一两句一条，不写长文。
- 小粒度提交：一次只做一件事（代码与文档分开）；同一文件的改动一次改完。
- 不 `git push --force`、不绕过保护、不删除不认识的改动；推送与发版遵循开发者指令。
- 纯文档改动不必跑测试。

## 4. 编码与验证

- Python ≥3.14，运行期仅标准库；标识符英文、注释与 docstring 中文，代码标识符不出现 MMCB / Core 字样。
- 宽松检查基线：mypy 只查内核包、不开 strict；ruff 基础规则 + 格式化，行宽 100、UTF-8 / LF。
- 契约签名禁裸 `Any` 属语义要求（见 `STANDARD.md` §4），不因检查宽松而放宽。
- 改动可能影响运行时须跑测试；一致性测试以参数化测试文件 + 最小示例交付，Python 3.14 起。
