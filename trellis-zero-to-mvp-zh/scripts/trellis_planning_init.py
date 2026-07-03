#!/usr/bin/env python3
"""Seed the .trellis/planning/ skeleton for trellis-zero-to-mvp-zh.

在 S0 结束前运行一次，预生成规划期全部中间产物的骨架文件，把小模型的工作从
"画表"降为"填表"，消除表格结构错误：

  .trellis/planning/planning-state.json         状态文件（由 Gate 脚本维护）
  .trellis/planning/full-requirement-matrix.md  完整源需求矩阵（表头已就位）
  .trellis/planning/mvp-coverage-matrix.md      MVP 覆盖矩阵（表头已就位）
  .trellis/planning/subtask-ledger.md           子任务规划账本（表头已就位）
  .trellis/planning/contract-snapshot.yaml      契约快照（扁平 key: value）

已存在的文件默认跳过（不会覆盖已填写的内容）；--force 强制重建全部文件。

Usage:
  python trellis_planning_init.py [--planning-dir .trellis/planning] [--force]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

FULL_REQUIREMENT_MATRIX = """# Full Requirement Matrix（完整源需求矩阵）

<!-- 每个源需求可验收功能点一行；ID 必须以 REQ- 开头，Gate 按首列 REQ- 前缀机械计数。 -->
<!-- 实现状态只能使用：DONE / PARTIAL / MISSING / UNTESTED / UNCLEAR -->

| ID | 源章节/功能点 | 需求摘要 | 实现状态 | 相关代码 | 现有测试 | 缺口 |
| --- | --- | --- | --- | --- | --- | --- |
"""

MVP_COVERAGE_MATRIX = """# MVP Coverage Matrix（当前 MVP 覆盖矩阵）

<!-- 每个 REQ 一行，行数必须等于 Full Requirement Matrix。 -->
<!-- 覆盖状态只能使用：TASK / MERGED / BASELINE / OUT_OF_SCOPE / BLOCKED； -->
<!-- Gate 按"覆盖状态"列表头定位并机械统计五类之和。 -->

| ID | 需求摘要 | 覆盖状态 | 任务动作 | 建议任务/基线/范围外说明 | 覆盖 AC | MVP/Backlog 说明 |
| --- | --- | --- | --- | --- | --- | --- |
"""

SUBTASK_LEDGER = """# Subtask Planning Ledger（子任务规划账本）

<!-- 每个 MVP 覆盖状态为 TASK 的子任务一行；本表是渐进式规划的唯一状态源。 -->
<!-- 规划状态只能使用：CANDIDATE / DRAFTED / READY_TO_CONFIRM / USER_CONFIRMED / -->
<!-- CREATED / ARTIFACTS_WRITTEN / GATED_PASS / BLOCKED / OUT_OF_SCOPE。 -->
<!-- Gate 按"规划状态"表头定位状态列；列数不符或状态非法的行会报 LEDGER_ROW_MALFORMED。 -->
<!-- PRD/design/implement 产物需求与状态记录在规划产物矩阵，不在本表。 -->

| Task ID | 需求 ID | 标题 | 优先级 | 批次 | 依赖 | 可并行组 | 规划状态 | 真实目录 | 下一步 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
"""

CONTRACT_SNAPSHOT = """# Contract Snapshot（契约快照，扁平 key: value，Gate 只解析扁平键值）
# profile 必填：来自 references/project-contract-profiles.md 的画像名或 custom
profile: pending
# forbidden_tokens 必填：逗号分隔，禁止出现在任何产物中的错误命名/路径/表名
forbidden_tokens: pending
# 按所选 profile 补齐契约字段，每个字段附证据路径，例如：
# backend_module: ruoyi-business
# backend_module_evidence_path: README.md#L12
# 不适用的字段写 not-applicable，不要留空
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--planning-dir",
        default=".trellis/planning",
        help="Target planning directory (default: .trellis/planning)",
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Overwrite existing files (default: skip files that already exist)",
    )
    args = parser.parse_args()

    planning_dir = Path(args.planning_dir).resolve()
    planning_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    initial_state = json.dumps(
        {
            "current_phase": "S0_DISCOVER_CONTEXT",
            "last_gate_requested_phase": None,
            "last_gate_result": None,
            "last_gate_failure_codes": [],
            "last_gate_timestamp": now,
            "seeded_by": "trellis_planning_init.py",
        },
        ensure_ascii=False,
        indent=2,
    )

    files = {
        "planning-state.json": initial_state,
        "full-requirement-matrix.md": FULL_REQUIREMENT_MATRIX,
        "mvp-coverage-matrix.md": MVP_COVERAGE_MATRIX,
        "subtask-ledger.md": SUBTASK_LEDGER,
        "contract-snapshot.yaml": CONTRACT_SNAPSHOT,
    }

    created, skipped = [], []
    for name, content in files.items():
        target = planning_dir / name
        if target.exists() and not args.force:
            skipped.append(name)
            continue
        target.write_text(content, encoding="utf-8")
        created.append(name)

    print(json.dumps(
        {
            "result": "OK",
            "planning_dir": str(planning_dir),
            "created": created,
            "skipped_existing": skipped,
        },
        ensure_ascii=False,
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
