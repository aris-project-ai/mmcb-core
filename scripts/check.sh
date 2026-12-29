#!/bin/sh
# 本地权威检查入口（本地优先；CI 只调用本脚本；POSIX sh，不绑定特定 shell）
# 用法：sh scripts/check.sh / bash scripts/check.sh / evil scripts/check.sh
set -eu

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

echo "==> ruff check"
uv run ruff check .

echo "==> ruff format --check"
uv run ruff format --check .

echo "==> mypy（内核包）"
uv run mypy src/mmcb_core

echo "==> pytest"
uv run pytest -q

echo
echo "全部通过。"
