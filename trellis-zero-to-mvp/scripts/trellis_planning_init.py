#!/usr/bin/env python3
"""Seed the .trellis/planning/ skeleton for trellis-zero-to-mvp.

Run once before finishing S0. It pre-generates the skeletons of every
planning-phase intermediate artifact, turning the small model's job from
"drawing tables" into "filling tables in", which eliminates table-structure
errors:

  .trellis/planning/planning-state.json         state file (maintained by the gate)
  .trellis/planning/full-requirement-matrix.md  Full Requirement Matrix (header ready)
  .trellis/planning/mvp-coverage-matrix.md      MVP Coverage Matrix (header ready)
  .trellis/planning/subtask-ledger.md           Subtask Planning Ledger (header ready)
  .trellis/planning/contract-snapshot.yaml      Contract Snapshot (flat key: value)

Existing files are skipped by default (filled-in content is never clobbered);
--force rebuilds everything.

Usage:
  python trellis_planning_init.py [--planning-dir .trellis/planning] [--force]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

FULL_REQUIREMENT_MATRIX = """# Full Requirement Matrix

<!-- One row per source-verifiable requirement; IDs must start with REQ- -->
<!-- (the gate mechanically counts rows by the REQ- prefix in the first column). -->
<!-- Implementation Status must be one of: DONE / PARTIAL / MISSING / UNTESTED / UNCLEAR -->

| ID | Source Section/Point | Requirement Summary | Implementation Status | Related Code | Existing Tests | Gap |
| --- | --- | --- | --- | --- | --- | --- |
"""

MVP_COVERAGE_MATRIX = """# MVP Coverage Matrix

<!-- One row per REQ; row count must equal the Full Requirement Matrix. -->
<!-- Coverage Status must be one of: TASK / MERGED / BASELINE / OUT_OF_SCOPE / BLOCKED; -->
<!-- the gate locates the "Coverage Status" column by header and mechanically sums the five kinds. -->

| ID | Requirement Summary | Coverage Status | Task Action | Target Task/Baseline/Scope Note | Covering AC | MVP/Backlog Note |
| --- | --- | --- | --- | --- | --- | --- |
"""

SUBTASK_LEDGER = """# Subtask Planning Ledger

<!-- One row per MVP child task whose coverage status is TASK; this table is the -->
<!-- single state source for progressive planning. -->
<!-- Planning Status must be one of: CANDIDATE / DRAFTED / READY_TO_CONFIRM / -->
<!-- USER_CONFIRMED / CREATED / ARTIFACTS_WRITTEN / GATED_PASS / BLOCKED / OUT_OF_SCOPE. -->
<!-- The gate locates the "Planning Status" column by header; rows with a wrong cell -->
<!-- count or an unknown status are reported as LEDGER_ROW_MALFORMED. -->
<!-- PRD/design/implement artifact needs and statuses live in the planning artifact -->
<!-- matrix, not in this table. -->

| Task ID | Requirement IDs | Title | Priority | Batch | Dependencies | Parallel Group | Planning Status | Real Directory | Next Step |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
"""

CONTRACT_SNAPSHOT = """# Contract Snapshot (flat key: value; the gate only parses flat pairs)
# profile is required: a profile name from references/project-contract-profiles.md, or custom
profile: pending
# forbidden_tokens is required: comma-separated wrong names/paths/tables banned from all artifacts
forbidden_tokens: pending
# Fill in the contract fields of the chosen profile, each with an evidence path, e.g.:
# backend_module: ruoyi-business
# backend_module_evidence_path: README.md#L12
# Write not-applicable for fields that do not apply; do not leave them empty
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
