#!/usr/bin/env python3
"""Planning-phase mechanical gate for trellis-zero-to-mvp / trellis-zero-to-mvp-zh.

Run at every planning phase transition (S0-S6). `--phase` ALWAYS names the
phase being ENTERED; the gate validates the outputs of the phase being exited:

  --phase S1_REQUIREMENT_LEDGER          validates S0 exit (transition only)
  --phase S2_CONTRACT_LOCK               validates S1 outputs (requirement matrices)
  --phase S3_FULL_MVP_TASK_CANDIDATES    validates S2 outputs (contract snapshot)
  --phase S4_PROGRESSIVE_BATCH_PLANNING  validates S3 outputs (ledger candidates);
                                         re-run after each batch (re-entry allowed)
  --phase S5_FULL_MVP_PLANNING_GATE      validates S4 outputs (all tasks terminal, batched)
  --phase S6_USER_CONFIRMATION           validates S5 outputs (terminal + parent PRD clean)

Results:
  PASS      all blocking checks passed; enter the phase.
  CONTINUE  no blocking failure, but batch planning is not finished yet
            (only when entering/re-entering S4). Keep planning the next batch.
            CONTINUE is an expected intermediate state, NOT an error.
  FAIL      blocking failures; fix them before re-running. The recorded phase
            does not advance on FAIL.

The model must NOT hand-fill gate results. All counts come from parsing the
matrix/ledger files; the ledger status column is located by header name
(accepts both Chinese and English headers), never by fixed column position.

Exit codes: 0 = PASS or CONTINUE, 1 = FAIL, 2 = usage error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
#  State machine definition
# ---------------------------------------------------------------------------

VALID_STATES = [
    "S0_DISCOVER_CONTEXT",
    "S1_REQUIREMENT_LEDGER",
    "S2_CONTRACT_LOCK",
    "S3_FULL_MVP_TASK_CANDIDATES",
    "S4_PROGRESSIVE_BATCH_PLANNING",
    "S5_FULL_MVP_PLANNING_GATE",
    "S6_USER_CONFIRMATION",
    "S7_TASK_CREATION",
    "S8_ARTIFACT_WRITING",
    "S9_ARTIFACT_GATE",
    "S10_NEXT_IMPLEMENTATION_RECOMMENDATION",
]

STATE_INDEX = {s: i for i, s in enumerate(VALID_STATES)}


def allowed_transition(prev: str | None, next_state: str) -> tuple[bool, str]:
    """+0 (re-enter, e.g. next batch), +1 (advance), backwards (Drift Reset).

    Skipping forward more than one phase is illegal. A missing prior state is
    treated as a fresh start: entering S0 or S1 is allowed (S0 has no gate
    command of its own; the first gate call in the workflow enters S1).
    """
    if next_state not in STATE_INDEX:
        return False, f"Unknown state: {next_state}"
    if prev is None:
        if next_state in ("S0_DISCOVER_CONTEXT", "S1_REQUIREMENT_LEDGER"):
            return True, "Fresh start (no prior planning state)"
        return False, (
            f"No prior planning state; first gate call must enter "
            f"S0_DISCOVER_CONTEXT or S1_REQUIREMENT_LEDGER, got {next_state}. "
            f"Run trellis_planning_init.py to seed .trellis/planning/."
        )
    if prev not in STATE_INDEX:
        return False, f"Unknown previous state: {prev}"
    diff = STATE_INDEX[next_state] - STATE_INDEX[prev]
    if diff == 0:
        return True, "Re-entry into same phase (allowed, e.g. next batch or after gate fix)"
    if diff == 1:
        return True, "Forward one phase (allowed)"
    if diff < 0:
        return True, f"Regression ({prev} -> {next_state}) — allowed only as explicit Drift Reset"
    return False, f"ILLEGAL: skipped {diff - 1} phase(s) ({prev} -> {next_state}). Must progress one phase at a time."


# ---------------------------------------------------------------------------
#  File helpers
# ---------------------------------------------------------------------------

def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")


def try_load_json(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        return json.loads(read_text(path))
    except (json.JSONDecodeError, ValueError):
        return None


def try_load_yaml_as_json(path: Path) -> dict | None:
    """Read a simple flat key:value YAML file and return as dict.

    NOT a full YAML parser. It handles the flat subset used by the
    Contract Snapshot file and legacy planning-state files.
    """
    if not path.exists():
        return None
    result: dict = {}
    for line in read_text(path).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("---"):
            continue
        m = re.match(r"^(\w[\w_]*)\s*:\s*(.+)$", line)
        if m:
            result[m.group(1).strip()] = m.group(2).strip().strip('"').strip("'")
    return result


def load_planning_state(state_file: Path) -> dict | None:
    """The gate writes JSON; also accept legacy flat-YAML state files."""
    data = try_load_json(state_file)
    if data is not None:
        return data
    return try_load_yaml_as_json(state_file)


def save_planning_state(state_file: Path, data: dict) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
#  Markdown matrix parsing
# ---------------------------------------------------------------------------

def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def is_separator_row(cells: list[str]) -> bool:
    return all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c) and any(cells)


def count_matrix_rows(matrix_path: Path) -> int | None:
    """Count data rows (first cell = REQ-xxx) in a Markdown matrix file."""
    if not matrix_path.exists():
        return None
    count = 0
    for line in read_text(matrix_path).splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = split_row(line)
        if len(cells) >= 3 and cells[0].startswith("REQ-"):
            count += 1
    return count


COVERAGE_STATUS_HEADERS = {"覆盖状态", "coverage status"}
COVERAGE_STATUSES = ("TASK", "MERGED", "BASELINE", "OUT_OF_SCOPE", "BLOCKED")


def extract_coverage_status_counts(mvp_matrix_path: Path) -> tuple[dict[str, int], list[str]]:
    """Count coverage statuses from the MVP Coverage Matrix.

    Locates the coverage-status column by header name (ZH `覆盖状态` or
    EN `Coverage Status`) and only counts REQ- data rows, so legend rows and
    other tables cannot inflate the counts. Returns (counts, invalid_rows).
    """
    counts = {s: 0 for s in COVERAGE_STATUSES}
    invalid: list[str] = []
    if not mvp_matrix_path.exists():
        return counts, invalid

    status_col: int | None = None
    for line_no, line in enumerate(read_text(mvp_matrix_path).splitlines(), 1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = split_row(stripped)
        if is_separator_row(cells):
            continue
        lowered = [c.lower() for c in cells]
        if status_col is None:
            for idx, cell in enumerate(lowered):
                if cell in COVERAGE_STATUS_HEADERS:
                    status_col = idx
                    break
            continue
        if not cells[0].startswith("REQ-"):
            continue
        if status_col >= len(cells):
            invalid.append(f"line {line_no}: row has {len(cells)} cells, status column is {status_col + 1}")
            continue
        status = cells[status_col].upper()
        if status in counts:
            counts[status] += 1
        else:
            invalid.append(f"line {line_no}: {cells[0]} has unknown coverage status '{cells[status_col]}'")

    if status_col is None:
        # Fallback for matrices without the standard header: exact-match scan
        # limited to REQ- rows so legend/enumeration rows are ignored.
        for line in read_text(mvp_matrix_path).splitlines():
            stripped = line.strip()
            if not stripped.startswith("|"):
                continue
            cells = split_row(stripped)
            if not cells or not cells[0].startswith("REQ-"):
                continue
            for cell in cells[1:]:
                if cell.upper() in counts:
                    counts[cell.upper()] += 1
                    break
    return counts, invalid


# ---------------------------------------------------------------------------
#  Subtask Planning Ledger parsing (header-name based, ZH/EN)
# ---------------------------------------------------------------------------

LEDGER_ID_HEADERS = {"task id"}
LEDGER_STATUS_HEADERS = {"规划状态", "planning status"}
LEDGER_BATCH_HEADERS = {"批次", "batch"}
PLANNING_STATUSES = {
    "CANDIDATE", "DRAFTED", "READY_TO_CONFIRM", "USER_CONFIRMED",
    "CREATED", "ARTIFACTS_WRITTEN", "GATED_PASS", "BLOCKED", "OUT_OF_SCOPE",
}
TERMINAL_PLANNING_STATUSES = {"READY_TO_CONFIRM", "BLOCKED", "OUT_OF_SCOPE"}


def parse_ledger(ledger_path: Path) -> dict:
    """Parse the Subtask Planning Ledger Markdown table.

    The status/batch columns are located by header name; fixed column
    positions are never assumed, so extra or reordered columns are fine.
    Malformed data rows are reported, never silently dropped.
    """
    result: dict = {
        "file_exists": ledger_path.exists(),
        "header_found": False,
        "status_column_found": False,
        "batch_column_found": False,
        "rows": [],
        "malformed": [],
    }
    if not ledger_path.exists():
        return result

    id_col = status_col = batch_col = None
    header_len = 0
    in_table = False
    for line_no, line in enumerate(read_text(ledger_path).splitlines(), 1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            in_table = False
            continue
        cells = split_row(stripped)
        if is_separator_row(cells):
            continue
        lowered = [c.lower() for c in cells]
        if not in_table:
            if any(c in LEDGER_ID_HEADERS for c in lowered):
                in_table = True
                header_len = len(cells)
                id_col = next(i for i, c in enumerate(lowered) if c in LEDGER_ID_HEADERS)
                status_col = next((i for i, c in enumerate(lowered) if c in LEDGER_STATUS_HEADERS), None)
                batch_col = next((i for i, c in enumerate(lowered) if c in LEDGER_BATCH_HEADERS), None)
                result["header_found"] = True
                result["status_column_found"] = status_col is not None
                result["batch_column_found"] = batch_col is not None
            continue

        # Data row inside a ledger table.
        if len(cells) != header_len:
            result["malformed"].append(
                f"line {line_no}: {len(cells)} cells but header has {header_len}"
            )
            continue
        task_id = cells[id_col] if id_col is not None and id_col < len(cells) else ""
        if not task_id:
            result["malformed"].append(f"line {line_no}: empty Task ID cell")
            continue
        status = cells[status_col].upper() if status_col is not None else ""
        if status_col is not None and status not in PLANNING_STATUSES:
            result["malformed"].append(
                f"line {line_no}: {task_id} has unknown planning status '{cells[status_col]}'"
            )
            continue
        batch = cells[batch_col] if batch_col is not None else ""
        result["rows"].append({"task_id": task_id, "status": status, "batch": batch, "line": line_no})
    return result


def ledger_stats(parsed: dict) -> dict:
    stats = {
        "total_mvp_tasks": len(parsed["rows"]),
        "ready_to_confirm": 0,
        "blocked": 0,
        "out_of_scope": 0,
        "candidate": 0,
        "drafted": 0,
        "other": 0,
        "malformed_rows": len(parsed["malformed"]),
    }
    for row in parsed["rows"]:
        status = row["status"]
        if status == "READY_TO_CONFIRM":
            stats["ready_to_confirm"] += 1
        elif status == "BLOCKED":
            stats["blocked"] += 1
        elif status == "OUT_OF_SCOPE":
            stats["out_of_scope"] += 1
        elif status == "CANDIDATE":
            stats["candidate"] += 1
        elif status == "DRAFTED":
            stats["drafted"] += 1
        else:
            stats["other"] += 1
    stats["terminal"] = stats["ready_to_confirm"] + stats["blocked"] + stats["out_of_scope"]
    stats["non_terminal"] = stats["total_mvp_tasks"] - stats["terminal"]
    return stats


# ---------------------------------------------------------------------------
#  Placeholder scanning (code-fence aware, shared with trellis_zero_gate.py)
# ---------------------------------------------------------------------------

PLACEHOLDER_RE = re.compile(
    r"\{Entity\}|\{domain\}|\{entity\}|<PageComponent>|<任务标题>|"
    r"<path>|<domain>|\bTBD\b|待定|视情况|根据实际情况|YOUR_KEY|"
    r"API_KEY_HERE|待用户提供|待配置|待申请"
)
# ASCII generic angle placeholders (<ControllerClass>, <task-dir>, ...) are
# only flagged OUTSIDE fenced/inline code, where angle brackets usually mean
# real generics or HTML (List<String>, <div>). URLs are excluded.
GENERIC_ANGLE_RE = re.compile(r"<(?!https?://)[A-Za-z0-9_.:/ -]+>")
# CJK angle placeholders (<父任务目录>) are almost never legitimate code, so
# they are flagged everywhere, including inside code fences.
CJK_ANGLE_RE = re.compile(r"<[一-鿿][^<>]{0,40}>")
INLINE_CODE_RE = re.compile(r"`[^`]*`")


def scan_placeholders(text: str, sample_limit: int) -> tuple[int, list[str], int, list[str]]:
    """Return (placeholder_hits, examples, angle_hits, angle_examples)."""
    placeholder_hits: list[str] = []
    angle_hits: list[str] = []
    in_fence = False
    for line_no, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if PLACEHOLDER_RE.search(line):
            placeholder_hits.append(f"line {line_no}: {line.strip()[:80]}")
            continue
        if CJK_ANGLE_RE.search(line):
            angle_hits.append(f"line {line_no}: {line.strip()[:80]}")
            continue
        if not in_fence:
            prose = INLINE_CODE_RE.sub("", line)
            if GENERIC_ANGLE_RE.search(prose):
                angle_hits.append(f"line {line_no}: {line.strip()[:80]}")
    return (
        len(placeholder_hits), placeholder_hits[:sample_limit],
        len(angle_hits), angle_hits[:sample_limit],
    )


# ---------------------------------------------------------------------------
#  Phase-entry checks (each validates the outputs of the phase being exited)
# ---------------------------------------------------------------------------

def check_enter_s2(matrix_path: Path, mvp_matrix_path: Path) -> tuple[list[dict], list[dict]]:
    """Entering S2 validates S1 outputs: requirement matrices."""
    failures: list[dict] = []
    req_count = count_matrix_rows(matrix_path)
    mvp_count = count_matrix_rows(mvp_matrix_path)

    if req_count is None:
        failures.append({
            "code": "FULL_REQUIREMENT_MATRIX_MISSING",
            "detail": f"Full Requirement Matrix not found: {matrix_path}",
        })
    elif req_count == 0:
        failures.append({
            "code": "MATRIX_EMPTY",
            "detail": "Full Requirement Matrix has zero REQ rows; source requirements not extracted",
        })

    if mvp_count is None:
        failures.append({
            "code": "MVP_COVERAGE_MATRIX_MISSING",
            "detail": f"MVP Coverage Matrix not found: {mvp_matrix_path}",
        })
        return failures, []

    coverage_counts, invalid_rows = extract_coverage_status_counts(mvp_matrix_path)
    for detail in invalid_rows:
        failures.append({"code": "COVERAGE_STATUS_INVALID", "detail": detail})

    if req_count:
        total_covered = sum(coverage_counts.values())
        if total_covered != req_count:
            failures.append({
                "code": "COVERAGE_COUNT_MISMATCH",
                "detail": (
                    f"Full Requirement Matrix has {req_count} rows but "
                    f"MVP Coverage Matrix sums to {total_covered} "
                    f"(TASK={coverage_counts['TASK']}, MERGED={coverage_counts['MERGED']}, "
                    f"BASELINE={coverage_counts['BASELINE']}, "
                    f"OUT_OF_SCOPE={coverage_counts['OUT_OF_SCOPE']}, "
                    f"BLOCKED={coverage_counts['BLOCKED']})"
                ),
                "expected_sum": req_count,
                "actual_sum": total_covered,
                "breakdown": coverage_counts,
            })
    return failures, []


def check_enter_s3(contract_path: Path) -> tuple[list[dict], list[dict]]:
    """Entering S3 validates S2 outputs: Contract Snapshot."""
    failures: list[dict] = []
    contract = try_load_yaml_as_json(contract_path)

    if contract is None or not contract:
        failures.append({
            "code": "CONTRACT_SNAPSHOT_MISSING",
            "detail": f"Contract Snapshot not found or unparseable: {contract_path}",
        })
        return failures, []

    if str(contract.get("profile", "")).lower() in {"", "pending"}:
        failures.append({
            "code": "CONTRACT_PROFILE_MISSING",
            "detail": "Contract Snapshot 'profile' field is missing or still 'pending' (see project-contract-profiles.md)",
        })
    if str(contract.get("forbidden_tokens", "")).lower() in {"", "pending"}:
        failures.append({
            "code": "FORBIDDEN_TOKENS_MISSING",
            "detail": "Contract Snapshot 'forbidden_tokens' field is missing or still 'pending'",
        })

    evidence_fields = [k for k in contract if "evidence" in k.lower() or "path" in k.lower()]
    for field in evidence_fields:
        val = contract[field]
        if val and val.lower() in {"unknown", "tbd", "待定", ""}:
            failures.append({
                "code": "EVIDENCE_VAGUE",
                "detail": f"Contract field '{field}' has vague evidence: '{val}'",
            })
    return failures, []


def ledger_structural_failures(parsed: dict, ledger_path: Path) -> list[dict]:
    failures: list[dict] = []
    if not parsed["file_exists"] or not parsed["header_found"]:
        failures.append({
            "code": "LEDGER_EMPTY",
            "detail": f"Subtask Planning Ledger not found or has no `Task ID` table header: {ledger_path}",
        })
        return failures
    if not parsed["status_column_found"]:
        failures.append({
            "code": "LEDGER_STATUS_COLUMN_MISSING",
            "detail": "Ledger table has no `规划状态` / `Planning Status` column; statuses cannot be verified",
        })
    for detail in parsed["malformed"]:
        failures.append({"code": "LEDGER_ROW_MALFORMED", "detail": detail})
    if not parsed["rows"] and not parsed["malformed"]:
        failures.append({
            "code": "LEDGER_EMPTY",
            "detail": "Subtask Planning Ledger has zero task rows; no MVP task candidates identified",
        })
    return failures


def check_enter_s4(ledger_path: Path) -> tuple[list[dict], list[dict]]:
    """Entering (or re-entering) S4 validates S3 outputs: ledger candidates.

    CANDIDATE / DRAFTED statuses are LEGAL here — batching and PRD freezing is
    S4's own job. Remaining non-terminal tasks produce a non-blocking CONTINUE
    signal, not a failure.
    """
    parsed = parse_ledger(ledger_path)
    failures = ledger_structural_failures(parsed, ledger_path)
    continues: list[dict] = []
    if not failures:
        stats = ledger_stats(parsed)
        if stats["non_terminal"] > 0:
            continues.append({
                "code": "BATCH_INCOMPLETE",
                "detail": (
                    f"{stats['terminal']}/{stats['total_mvp_tasks']} tasks terminal "
                    f"(READY_TO_CONFIRM + BLOCKED + OUT_OF_SCOPE); "
                    f"{stats['non_terminal']} remain — keep planning the next batch"
                ),
            })
    return failures, continues


def check_enter_s5(ledger_path: Path) -> tuple[list[dict], list[dict]]:
    """Entering S5 validates S4 outputs: every task terminal and batched."""
    parsed = parse_ledger(ledger_path)
    failures = ledger_structural_failures(parsed, ledger_path)
    if failures:
        return failures, []

    stats = ledger_stats(parsed)
    if stats["non_terminal"] > 0:
        non_terminal_ids = [r["task_id"] for r in parsed["rows"]
                            if r["status"] not in TERMINAL_PLANNING_STATUSES]
        failures.append({
            "code": "BATCH_INCOMPLETE",
            "detail": (
                f"{stats['terminal']}/{stats['total_mvp_tasks']} tasks terminal; "
                f"non-terminal: {', '.join(non_terminal_ids[:10])}"
            ),
        })
    if parsed["batch_column_found"]:
        unbatched = [r["task_id"] for r in parsed["rows"]
                     if r["status"] not in {"BLOCKED", "OUT_OF_SCOPE"}
                     and not re.match(r"^B\d+", r["batch"], re.IGNORECASE)]
        if unbatched:
            failures.append({
                "code": "UNBATCHED_TASK",
                "detail": f"Tasks without a Bxx batch: {', '.join(unbatched[:10])}",
            })
    return failures, []


def check_enter_s6(ledger_path: Path, parent_prd: Path | None, sample_limit: int) -> tuple[list[dict], list[dict]]:
    """Entering S6 validates S5 outputs: terminal ledger + clean parent PRD draft."""
    failures, continues = check_enter_s5(ledger_path)

    if parent_prd is None:
        failures.append({
            "code": "PARENT_PRD_DRAFT_MISSING",
            "detail": "Pass --parent-prd with the parent PRD draft when entering S6",
        })
    elif not parent_prd.exists():
        failures.append({
            "code": "PARENT_PRD_DRAFT_MISSING",
            "detail": f"Parent PRD draft not found: {parent_prd}",
        })
    else:
        text = read_text(parent_prd)
        ph_hits, ph_examples, angle_hits, angle_examples = scan_placeholders(text, sample_limit)
        if ph_hits:
            failures.append({
                "code": "PLACEHOLDER_HIT",
                "detail": f"{ph_hits} placeholder(s) in parent PRD draft",
                "examples": ph_examples,
            })
        if angle_hits:
            failures.append({
                "code": "ANGLE_PLACEHOLDER_HIT",
                "detail": f"{angle_hits} angle-bracket placeholder(s) in parent PRD draft",
                "examples": angle_examples,
            })
    return failures, continues


# ---------------------------------------------------------------------------
#  Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--phase", required=True,
        choices=VALID_STATES,
        help="The phase being ENTERED (the gate validates the previous phase's outputs)",
    )
    parser.add_argument(
        "--state-file",
        default=".trellis/planning/planning-state.json",
        help="Path to planning state file (maintained by this gate)",
    )
    parser.add_argument(
        "--matrix",
        default=".trellis/planning/full-requirement-matrix.md",
        help="Path to Full Requirement Matrix",
    )
    parser.add_argument(
        "--mvp-matrix",
        default=".trellis/planning/mvp-coverage-matrix.md",
        help="Path to MVP Coverage Matrix",
    )
    parser.add_argument(
        "--ledger",
        default=".trellis/planning/subtask-ledger.md",
        help="Path to Subtask Planning Ledger (Markdown table)",
    )
    parser.add_argument(
        "--contract",
        default=".trellis/planning/contract-snapshot.yaml",
        help="Path to Contract Snapshot (flat key: value YAML)",
    )
    parser.add_argument(
        "--parent-prd",
        help="Path to parent prd.md draft (required when entering S6)",
    )
    parser.add_argument(
        "--sample-limit", type=int, default=10,
        help="Max examples per failure type",
    )
    args = parser.parse_args()

    # 1. Load prior state and check the transition.
    state_file = Path(args.state_file).resolve()
    prior_state = load_planning_state(state_file)
    prev_phase = prior_state.get("current_phase") if prior_state else None

    transition_ok, transition_msg = allowed_transition(prev_phase, args.phase)

    # 2. Phase-entry checks.
    failures: list[dict] = []
    continues: list[dict] = []
    if args.phase == "S2_CONTRACT_LOCK":
        failures, continues = check_enter_s2(Path(args.matrix), Path(args.mvp_matrix))
    elif args.phase == "S3_FULL_MVP_TASK_CANDIDATES":
        failures, continues = check_enter_s3(Path(args.contract))
    elif args.phase == "S4_PROGRESSIVE_BATCH_PLANNING":
        failures, continues = check_enter_s4(Path(args.ledger))
    elif args.phase == "S5_FULL_MVP_PLANNING_GATE":
        failures, continues = check_enter_s5(Path(args.ledger))
    elif args.phase == "S6_USER_CONFIRMATION":
        failures, continues = check_enter_s6(
            Path(args.ledger),
            Path(args.parent_prd) if args.parent_prd else None,
            args.sample_limit,
        )

    if not transition_ok:
        failures.insert(0, {"code": "ILLEGAL_STATE_TRANSITION", "detail": transition_msg})

    # 3. Result: FAIL > CONTINUE > PASS.
    if failures:
        gate_result = "FAIL"
    elif continues:
        gate_result = "CONTINUE"
    else:
        gate_result = "PASS"

    # Deduplicate failure codes while preserving first-seen order; the full
    # per-row detail stays in `failures` (e.g. many LEDGER_ROW_MALFORMED rows
    # collapse to one code but keep every line reference).
    dedup_failure_codes = list(dict.fromkeys(f["code"] for f in failures))

    output: dict = {
        "gate_result": gate_result,
        "entered_phase": args.phase if gate_result != "FAIL" else prev_phase,
        "requested_phase": args.phase,
        "previous_phase": prev_phase,
        "transition_message": transition_msg,
        "failure_codes": dedup_failure_codes,
        "failures": failures,
        "continue_codes": [c["code"] for c in continues],
        "continues": continues,
        "phase_specific": {},
    }

    if args.phase == "S2_CONTRACT_LOCK":
        counts, _ = extract_coverage_status_counts(Path(args.mvp_matrix))
        output["phase_specific"]["req_count"] = count_matrix_rows(Path(args.matrix))
        output["phase_specific"]["mvp_coverage_counts"] = counts
    elif args.phase in (
        "S4_PROGRESSIVE_BATCH_PLANNING",
        "S5_FULL_MVP_PLANNING_GATE",
        "S6_USER_CONFIRMATION",
    ):
        output["phase_specific"]["ledger_stats"] = ledger_stats(parse_ledger(Path(args.ledger)))

    # 4. Persist state. The phase only advances on PASS/CONTINUE; on FAIL the
    #    recorded phase stays where it was so the model cannot skip ahead.
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    new_state = dict(prior_state or {})
    new_state.update({
        "current_phase": args.phase if gate_result != "FAIL" else (prev_phase or "S0_DISCOVER_CONTEXT"),
        "last_gate_requested_phase": args.phase,
        "last_gate_result": gate_result,
        "last_gate_failure_codes": dedup_failure_codes,
        "last_gate_timestamp": now,
    })
    save_planning_state(state_file, new_state)
    output["state_file"] = str(state_file)

    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 1 if gate_result == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
