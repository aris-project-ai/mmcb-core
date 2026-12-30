# AGENTS.md

> 本文件是 MMCB Core 仓库的最高权威与通用规则；对外标准见 `STANDARD.md`，内部设计讨论见 `design/`。

## 1. 权威与文档分层

- 取用顺序：`AGENTS.md` > `STANDARD.md` > `design/`；代码事实优先于文档，不确定就停下来问开发者。
- 仓库根只留标准（`README.md` / `STANDARD.md` / `CHANGELOG.md` / `LICENSE` / `.gitignore`）；内部设计、商讨与过程文档放 `design/`，
  结论回写 `STANDARD.md`。标准只写当前有效结论，不堆历史、不留增量叠层，同一事实只一处。
- 标准不写服务表 / 配置表 / 文件名清单 / 行号；能从代码或命令得到的事实不写进文档。
- 标准与运行时语义变更必配一条 `design/DECISIONS.md` 决策（写清背景、选择与影响）；面向使用者的变化写入根
  `CHANGELOG.md`（Keep a Changelog 风格：`[Unreleased]` 置顶，按版本分段 + ISO 日期，
  分 Added / Changed / Fixed / Removed / Security）；内部重构不进 CHANGELOG，历史靠 tag 与 git log。
- 需求有歧义时先列出歧义点问开发者；未定的事留作待定，不替开发者做决定；讨论里没被开发者明确点头的方案不算定案。
- 结论及时落地：每轮商议拍板后当场写进 `STANDARD.md` 或 `design/`，不要只留在对话里；
  收尾对一遍定了什么、写进哪一节、还有什么待定。
- 不要主观臆测：外部 API / 协议 / 第三方行为先查官方文档或本地源码 / 实测，不凭印象写；
  查不到就标明「未验证」并问开发者，禁止编造字段、端点、参数。
- 不擅自删不认识的改动：看到不理解的代码、文档、未提交改动先问，不要当垃圾清掉。
- 对话中称「开发者」。
- 面向人的 `README.md` 只介绍项目，不专门指向 `AGENTS.md` 等给 AI 看的文档。

## 2. 与 Aris Lyra 的关系

- 各自维护一套运行期实现，共享语义规范与一致性测试；不共享运行期包依赖。
- 主线仍是 Aris Lyra；本仓时不时推进即可，不急于发版，不动 Aris 本体（除非开发者明确要求）。
- 通用编码与提交要求沿用 Aris Lyra 的规则（见 §3、§4），不另造一套。

## 3. Git 流程

- **Conventional Commit，中文描述**：`<type>(<scope>): 简短中文描述`，type 取
  `feat|fix|docs|refactor|chore|test|build|ci|perf|style|revert`。
- body：空行后用 `-` 分条列出改了什么，一两句一条，必要时简述原因；不写成技术文档长文。
- 小粒度提交：一次只做一件事（代码与文档分开）；同一文件的改动一次改完。
- `main` 单分支，不引入 develop / release 双分支；实现可在特性分支进行，由开发者决定合并。
- 提交前跑 `sh scripts/check.sh`（纯文档改动不必跑测试）。
- 不 `git push --force`、不绕过保护、不删除不认识的改动；推送与发版遵循开发者指令。

## 4. 编码与验证

- Python ≥3.14，运行期仅标准库；标识符英文、注释与 docstring 中文，代码标识符不出现 MMCB / Core 字样。
- 类型标注尽量完整，公开函数与类必须完整；契约签名禁裸 `Any`（语义要求，见 `STANDARD.md` §4），不因检查宽松而放宽。
- 行宽 100（文档不限宽），UTF-8 / LF；ruff 基础规则 + 格式化；mypy 只查内核包、不开 strict。
- KISS：一个东西只做一件事，每处职责单一，不写聪明的花活。YAGNI：不为不存在的需求设计，但基础架构方向要提前明确。
- 简单代码不写废话注释；复杂算法、业务逻辑、易误解处写清楚。
- 改动可能影响运行时须实际运行验证；涉及业务逻辑的改动至少跑 `sh scripts/check.sh`，确认无回归。
- 本地检查以 `sh scripts/check.sh` 为权威入口，CI 只是可选镜像；一致性测试以参数化测试文件 + 最小示例交付，Python 3.14 起。
