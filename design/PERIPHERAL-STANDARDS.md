# 外围标准（待商讨）

> 核心语义与工程接口见根目录 `STANDARD.md`，已定决策见 `DECISIONS.md`。
> 本文件列「给同组织其他 Python 软件当底层」时才会碰到、但尚未拍板的外围约定；
> 目标：够用、不过度设计、不简陋。

## 1. 包元数据与分发

- pyproject 结构、版本唯一源、导入名 `mmcb_core`、MIT 声明与 `requires-python = ">=3.14"`。
- 运行期零依赖的守门方式（pyproject 的 `dependencies` 为空）。
- 分发渠道：组织内 Git 引用 / GitHub Packages / PyPI，是否发到公共索引。
- 倾向：先按可安装的纯标准库包组织元数据，分发渠道等有第一个消费者再定。

## 2. 组织内采用流程

- 新项目接入步骤：装包 → 配置契约根包 → 复制一致性测试文件改一行 `CONTRACTS_ROOT`。
- 是否需要一份最小示例（契约声明 + 组装根 + 测试），放 `examples/` 还是 `design/`。
- Core 与宿主的职责边界清单：哪些必须由宿主提供（契约树、组装根、装配集、审计持久化、日志）。
- 倾向：给一份最小示例 + 一份职责边界清单，不写框架模板或脚手架生成器。

## 3. 与 Aris Lyra 的同步约定

- Lyra 是首个实战参考实现：内核快照来源、哪些改动属于 Core、哪些留在 Lyra、回灌节奏与记录方式。
- 倾向：不自动同步、不共享运行期包依赖；单向按需移植并在 `design/` 记一笔，互不阻塞主线。

## 4. 仓库运维与本地优先（已定，见 DECISIONS.md §21）

- 调研参照：优秀 Python 项目普遍把本地检查做成单一入口（`just` / `make` / `nox`），CI 只调用同一入口；
  [structlog](https://github.com/hynek/structlog/blob/main/pyproject.toml) 用 hatchling + hatch-vcs 定版本；
  Aris 自身用 `scripts/check.sh` 作本地权威入口 + GitHub Actions 跑同样检查。
- **本地优先方案（推荐，取代上一轮「不建 check.sh」的倾向）**：
  1. `scripts/check.sh` 是本地权威入口：ruff check / format --check / mypy src/mmcb_core / pytest -q，
     clone 后不依赖 GitHub、不依赖 forge、不依赖网络即可全检。
  2. `.github/workflows/check.yml` 仅作可选镜像，只调用 `bash scripts/check.sh`；
     不用 GitHub Packages / Pages / 自动合并，删掉整个 `.github/` 不影响本地开发与打包。
  3. 版本唯一源 `__version__` + `dynamic`，不用 hatch-vcs 绑 git tag；本地 `uv build` 随时可用。
  4. 分发不绑 GitHub：本地 wheel/sdist 或 Git URL 引用，不设 PyPI 自动发布。
  5. `main` 单分支，不引入 develop / release 双分支；主线仍是 Aris Lyra，本仓不急于发版。

## 5. 文档与变更流程

- 标准修订流程：先记 `design/DECISIONS.md` 再回写 `STANDARD.md`，是否需要 CHANGELOG。
- 示例与文档的组织位置（根只留标准、`design/` 放内部讨论已定）。
- 倾向：标准变更必配一条决策记录 + 版本影响说明；不设独立 CHANGELOG，靠 tag 与 git log。