# Child PRD Template

## Authoring Rules

This PRD is filled during planning and may be implemented by a capability-limited local model. It must pin requirements, contracts, boundaries, acceptance, and dependencies, but it must not replace Trellis 0.6+ `design.md` / `implement.md`.

- Replace every `<...>` placeholder with a concrete value. Do not leave placeholders or "TBD/as needed" for the execution phase.
- Do not leave generic template placeholders such as `{Entity}`, `{domain}`, `{entity}`, or `<PageComponent>`.
- By default, PRD contains requirements, constraints, scope, dependencies, and acceptance. Technical design goes in `design.md`; file plan, ordered steps, self-check commands, rollback, and review gates go in `implement.md`.
- Only low-complexity tasks may keep a compact execution appendix in PRD, and only when the local workflow permits PRD-only and the artifact matrix says `implement.md: not required`.
- Every reasoning decision (naming, paths, API/command/route, schema, state branch, external config) must be pinned during planning; PRD pins behavior contract, `design.md` / `implement.md` pin technical placement.
- Child tasks must reference the parent Project Contract Lock. Do not invent names, paths, APIs, commands, packages/modules, routes, tables, or permission models.
- Copy relevant Contract Snapshot adopted values and forbidden tokens. PRD, `design.md`, `implement.md`, and JSONL must not hit forbidden tokens.
- In Small Model Mode, one child task covers only one primary entity CRUD, one endpoint group, one state transition, one frontend page, one backend aggregate query, or one scaffolding/infrastructure deliverable (module skeleton, build and dependency wiring, menu directory / dictionary / config initialization; no business entity CRUD). Split otherwise.
- A gap-task or MERGED-carrying task must not be filled with an entity CRUD template: never invent an entity, table, CRUD endpoints, CRUD page, or CRUD permissions absent from the source requirements; set the primary-entity anchor to not-applicable and granularity to "one scaffolding/infrastructure deliverable". If a new entity is truly needed, register it in the requirement matrix first (Gate: `GAP_TASK_CRUD_TEMPLATE_HIT`).
- Every child task must fill the `Task Impact Matrix`. If any surface is `yes`, `design.md` must contain the matching design section and `implement.md` must contain the matching implementation-plan section. Section names come from `design-surface-template.md`.
- External config and third-party keys must be fixed config names, existing baseline evidence, `BLOCKED`, or `OUT_OF_SCOPE`. Do not leave `YOUR_KEY`, `API_KEY_HERE`, or "to be provided" placeholders.
- If something cannot be pinned during planning, put it in `Out of Scope` or split it into a separate task. Do not leave it for the execution model to decide.
- `Complexity and Planning Artifacts` must match the analysis-phase Planning Artifact Matrix. Any artifact marked required must exist after task creation.

## Template

```markdown
# <Task Title>

## Requirement IDs

- REQ-001
- AC-001

## Goal

Implement or validate this independently verifiable MVP capability.

## Project Contract Reference

Copy the contract items this task must follow from the parent Project Contract Lock. If this task needs a different name/path/API, update the parent contract first and explain why.

| Contract Item | Profile Field | This Task Uses | Parent Evidence Path |
| --- | --- | --- | --- |
| <item> | <profile field> | <specific path/name/API/command/module or not-applicable> | <path> |

### Contract Snapshot Check

| Check | Value |
| --- | --- |
| Required adopted values | <paths/names/APIs/commands/modules/routes/tables/permissions> |
| Forbidden tokens for this task | <tokens; none if none> |
| Scan scope | This PRD, design.md, implement.md, implement.jsonl, check.jsonl |
| Handling | Any hit makes Artifact Gate FAIL; fix before execution |

## Semantic Anchors

Use concrete values. Keep these consistent with Project Contract Reference, acceptance criteria, `design.md`, and `implement.md`. Write `not-applicable` for irrelevant fields instead of applying another tech stack.

| Item | Value |
| --- | --- |
| Project Contract Profile | <selected profile> |
| Business / Capability Domain | <e.g. site / cli-task-create / workflow-template / auth-page> |
| Primary Object / Entity / Interface | <specific name or not-applicable; a gap-task/MERGED-carrying or scaffolding task must use not-applicable unless the source requirements define the entity> |
| User-Visible Entry | <page path / CLI command / API endpoint / SDK function / workflow section> |
| Data or State Object | <table / schema / config key / state block / not-applicable> |
| Code Landing Summary | <module, package, workspace, template, or not-applicable> |
| Permission / Auth Model | <permission prefix / guard / config / not-applicable> |
| Adjacent Domains This Task Must Not Touch | <domains unless listed as dependencies> |

## Small Model Granularity Check

| Check | Result |
| --- | --- |
| Task granularity | <one entity CRUD / endpoint group / state transition / frontend page / backend aggregate query / scaffolding-infrastructure deliverable> |
| Primary object count | <n, usually 1 in Small Model Mode> |
| Independent capability count | <n, usually 1 in Small Model Mode> |
| Includes high-complexity combination | <yes/no; if yes, explain why not split> |
| Needs split | <no/yes; if a forbidden combination is present, write yes unless the user explicitly approved the merge and it is recorded in dependencies/risks> |
| gap-task/MERGED invented entity CRUD | <no; if the task action is gap-task or the task carries a MERGED constraint and this is yes, GAP_TASK_CRUD_TEMPLATE_HIT fires and the PRD must be rewritten as a scaffolding/infrastructure deliverable> |

## Gap Source

- Requirement status before this task: <PARTIAL/MISSING/UNTESTED>
- Task action: <gap-task/new-task/test-only>
- Existing baseline dependencies:
  - <existing:path-or-capability, or "none">
- Trellis task dependencies:
  - <task slug or "none">
- Scope rule: this task must not recreate behavior already listed in Existing Implementation Baseline.

## Current Gap

- Current implementation: <existing behavior or none>
- Gap: <missing behavior>
- Risk: <why this matters>

## Complexity and Planning Artifacts

- Complexity: <low/medium/high, assessed against execution model capability>
- Execution model assumption: <qwen3.6 35b local / GPT-5.5 / Opus 4.8>
- Batch: <B01/B02/...>
- Parallel group: <G01/G02/...; none if not parallel>
- Ledger status: <must match parent Subtask Planning Ledger>
- Artifact matrix row: <copy this task's row from planning artifact matrix>
- Required artifacts:
  - `prd.md`: required
  - `design.md`: <required/not required and reason>
  - `implement.md`: <required/not required and reason>
  - `implement.jsonl`: <required/not required and reason; jsonl_mode=required/optional/inline>
  - `check.jsonl`: <required/not required and reason; jsonl_mode=required/optional/inline>
- Trellis 0.6+ artifact boundary: <file plan, steps, and self-check commands are in implement.md; or low-complexity PRD-only appendix>
- Spec freshness: <which `.trellis/spec/` files were read; if stale, name refresh task>

## Task Impact Matrix


**Mandatory constraints when granularity is "one scaffolding/infrastructure deliverable"**:

Scaffolding/infrastructure tasks (module skeleton, Maven wiring, menu seeds, dictionary init, build config) **must NOT contain any business entity CRUD design**. Impact surfaces must follow this matrix:

| Surface | Scaffolding | Description | Gate on Violation |
| --- | --- | --- | --- |
| Inter-Module Interaction | **YES** | Maven wiring, pom.xml, module registration | INTER_MODULE_CONTRACT_MISSING |
| Permission / Data Scope | **YES** | SQL menu seeds, button perms (NOT entity CRUD perms) | PERMISSION_CONTRACT_MISSING |
| Dictionary / State Machine | **YES** | SQL dict init (sys_dict_type, sys_dict_data) | STATE_TRANSITION_MISSING |
| Initialization / Migration | **YES** | Directory skeleton, .gitkeep, SQL order | MIGRATION_COMPATIBILITY_MISSING |
| Configuration / Environment | **YES** | Maven config, npm scripts, env placeholders | CONFIG_CONTRACT_MISSING |
| Framework Convention | **YES** | Package structure, naming, directory standards | FRAMEWORK_CONVENTION_MISSING |
| Test Strategy | **YES** | Build tests (mvn test, npm build), import validation | TEST_STRATEGY_MISSING |
| Manual Acceptance | **YES** | Module compiles, SQL executable, dicts visible | MANUAL_ACCEPTANCE_UNCLEAR |
| **Below surfaces MUST be "NO" for scaffolding, or GAP_TASK_CRUD_TEMPLATE_HIT fires** |
| Database / Data Model | **NO** | No business tables/fields; only directory skeleton | DATABASE_SCHEMA_MISSING |
| API Interface | **NO** | No business REST endpoints; only Spring registration | API_CONTRACT_MISSING |
| UI / Project Style | **NO** | No business pages; only frontend skeleton/placeholders | UI_DESIGN_MISSING |
| Query / Import Export | **NO** | No business queries, pagination, export logic | QUERY_CONTRACT_MISSING |
| Validation / Error Semantics | **NO** | No business field validation; only pom/SQL syntax | VALIDATION_CONTRACT_MISSING |
| Audit / Logging | **NO** | No business operation logs; build logs excepted | AUDIT_LOG_CONTRACT_MISSING |
| External System Interface | **NO** | No external API/MQ integration | EXTERNAL_INTERFACE_CONTRACT_MISSING |
| Transaction / Concurrency | **NO** | No business transaction boundaries | TRANSACTION_CONTRACT_MISSING |
| Async Job / Event | **NO** | No scheduled jobs or event listeners | ASYNC_JOB_CONTRACT_MISSING |
| Performance / Capacity | **NO** | No performance metrics requirements | PERFORMANCE_CONSTRAINT_MISSING |
| Security / Sensitive Data | **NO** | No sensitive business data; config secrets excepted | SECURITY_CONTRACT_MISSING |
| Documentation / Operations | **YES** | Module README, build docs, SQL execution order | OPS_DOC_CONTRACT_MISSING |

**Non-scaffolding tasks use the general impact matrix below:**
This matrix declares impact surfaces only; do not expand detailed technical design in PRD. If any row is `yes`, write the corresponding sections in `design.md` and `implement.md`. If the task is low complexity and the local workflow permits PRD-only, still keep the matrix and clearly explain all `no` rows. Do not omit the matrix.

| Surface | Involved | Design Location | Implementation Plan Location | Gate |
| --- | --- | --- | --- | --- |
| Database / data model | yes/no | design.md#Database Schema Design | implement.md#Database Migration Plan | DATABASE_SCHEMA_MISSING |
| API interface | yes/no | design.md#API Contract Design | implement.md#API Implementation Plan | API_CONTRACT_MISSING |
| Inter-module interaction | yes/no | design.md#Inter-Module Interaction Design | implement.md#Inter-Module Wiring Plan | INTER_MODULE_CONTRACT_MISSING |
| External system interface | yes/no | design.md#External System Interface Design | implement.md#External Adapter Plan | EXTERNAL_INTERFACE_CONTRACT_MISSING |
| UI / project style | yes/no | design.md#UI Design and Style Contract | implement.md#UI Implementation Plan | UI_DESIGN_MISSING |
| Permission / data scope | yes/no | design.md#Permission and Data Scope Design | implement.md#Permission Wiring Plan | PERMISSION_CONTRACT_MISSING |
| Dictionary / state machine | yes/no | design.md#Dictionary and State Design | implement.md#State Implementation Plan | STATE_TRANSITION_MISSING |
| Query / import / export | yes/no | design.md#Query and Import Export Design | implement.md#Query Export Plan | QUERY_CONTRACT_MISSING |
| Validation / error semantics | yes/no | design.md#Validation and Error Semantics | implement.md#Validation Implementation Plan | VALIDATION_CONTRACT_MISSING |
| Transaction / concurrency / idempotency | yes/no | design.md#Transaction Concurrency and Idempotency Design | implement.md#Transaction Implementation Plan | TRANSACTION_CONTRACT_MISSING |
| Async job / event | yes/no | design.md#Async Job and Event Design | implement.md#Job Event Plan | ASYNC_JOB_CONTRACT_MISSING |
| Audit / logging | yes/no | design.md#Audit and Logging Design | implement.md#Audit Implementation Plan | AUDIT_LOG_CONTRACT_MISSING |
| Initialization / migration | yes/no | design.md#Data Initialization and Migration Design | implement.md#Migration Plan | MIGRATION_COMPATIBILITY_MISSING |
| Test strategy | yes/no | design.md#Test Strategy Design | implement.md#Test Implementation Plan | TEST_STRATEGY_MISSING |
| Performance / capacity | yes/no | design.md#Performance and Capacity Design | implement.md#Performance Verification Plan | PERFORMANCE_CONSTRAINT_MISSING |
| Security / sensitive data | yes/no | design.md#Security and Sensitive Data Design | implement.md#Security Verification Plan | SECURITY_CONTRACT_MISSING |
| Configuration / environment | yes/no | design.md#Configuration Design | implement.md#Configuration Plan | CONFIG_CONTRACT_MISSING |
| Framework conventions | yes/no | design.md#Framework Convention Design | implement.md#Framework Implementation Plan | FRAMEWORK_CONVENTION_MISSING |
| Manual acceptance | yes/no | design.md#Manual Acceptance Design | implement.md#Manual Verification Plan | MANUAL_ACCEPTANCE_UNCLEAR |
| Documentation / operations | yes/no | design.md#Documentation and Operations Handoff | implement.md#Docs Ops Plan | OPS_DOC_CONTRACT_MISSING |

## Context Manifest

The execution model must read these before editing:

| Kind | Path | Purpose |
| --- | --- | --- |
| Existing example | <path> | <pattern to copy> |
| Contract/spec | <path> | <API/schema/state rules> |
| Test example | <path> | <test style to copy> |

## Decision Table

Pin every decision that would otherwise require execution-time reasoning:

| Decision | Selected Option | Reason | Affected File or Artifact |
| --- | --- | --- | --- |
| <naming/schema/state branch/API/command choice> | <exact choice> | <reason> | <prd/design/implement or paths> |

## External Config and Open Items

All external config must be fixed or excluded. Do not leave placeholders.

If a `BLOCKED` external config is required for implementation, this task must be `BLOCKED` or the dependent behavior must be out of scope. Executable tasks can only implement behavior that does not depend on unresolved config.

| Config / External Dependency | Status | Planning Handling | Execution Behavior |
| --- | --- | --- | --- |
| <map key / third-party API / hardware protocol> | FIXED/BASELINE/BLOCKED/OUT_OF_SCOPE | <config name, evidence, or exclusion reason> | <exact behavior> |

## Reference Implementation

During execution, prefer copying these examples and replacing only this task's names/fields:

- Business/interface example: <existing file path to copy; if none, write "none, build from design.md / implement.md">
- Data/state/config example: <schema / mapper / template / config / workflow path or none>
- UI/CLI/SDK example: <page, component, command, SDK API, or template path or none>
- Replacement notes: <replace Xxx with this task's Yyy; detailed file replacement is in implement.md>

## Implementation Plan Location

Trellis 0.6+ stores detailed file plans in `implement.md` by default. This section only states where execution planning lives, to avoid PRD and `implement.md` drifting.

| Item | Value |
| --- | --- |
| File plan location | `implement.md` / this PRD compact appendix |
| Ordered steps location | `implement.md` / this PRD compact appendix |
| Self-check commands location | `implement.md` / this PRD compact appendix |
| PRD-only evidence | <low complexity + local workflow permits + artifact matrix says implement.md not required; otherwise not-applicable> |

### PRD-only Compact Execution Appendix (low complexity only)

Delete this subsection for non-PRD-only tasks and fill `implement.md` instead.

| Action | File Path | Notes |
| --- | --- | --- |
| New/Modify | <path> | <what this file does; do not fill for non-PRD-only tasks> |

1. <only for PRD-only: concrete action; otherwise write "see implement.md">

```bash
<only for PRD-only: self-check command; otherwise write "see implement.md">
```

## Mount Points

These make the capability visible. Rule: "if this line disappears, the feature disappears from the user/system point of view." Usually list 3-5 entries. Execution wires each one, and review checks each one to prevent implementation that is never connected.

| Mount Point | Type | Location | Exact Wiring Action |
| --- | --- | --- | --- |
| <name> | route registration / config entry / event subscription / DI binding / menu entry / CLI registration / SDK export | <path> | <exact action> |

## Behavior Constraints

- <required behavior as a decidable assertion>
- <boundary condition behavior for empty/oversized/duplicate input>
- <error handling: exact error code/message>
- <compatibility requirement: behavior that must not break>

## Acceptance Criteria

Use machine-checkable or individually tickable assertions:

- [ ] REQ-001 is fully implemented for this task scope.
- [ ] <build/compile command> passes.
- [ ] <specific call/command/page action + input> returns <exact expectation>.
- [ ] <failure path> returns <exact error code/message>.
- [ ] Existing MVP behavior is not broken.
- [ ] Required tests pass.

## Automated Tests Required

### Unit Tests

- <test point: method + input + expected output>

### Integration Tests

- <test point>

### Regression Tests

- <test point>

### E2E / Smoke Tests

- <test point>

## Dependencies

- Trellis task dependencies:
  - <task slug or none>
- Existing baseline dependencies:
  - <existing:path-or-capability or none>
- Reason:
  - <why this dependency exists>

## Unlocks

- <tasks unlocked by this work>

## Out of Scope

- <explicit exclusions>
- <anything that cannot be pinned during planning and must not be left to execution model discretion>

## Forbidden

- Do not create base/utility classes that already exist; reuse the existing ones referenced above.
- Do not touch files outside the `implement.md` file plan; PRD-only low-complexity tasks must stay inside the compact appendix file list.
- Do not introduce dependencies or frameworks not listed in `design.md` / `implement.md`.
- Do not change Project Contract Reference names, paths, APIs, commands, packages/modules, routes, tables, or permission models.
- Do not use Contract Snapshot forbidden tokens.
- Do not implement adjacent domains opportunistically; adjacent work needs dependency or separate task.
- Do not leave `YOUR_KEY`, `API_KEY_HERE`, `TBD`, `to be provided`, `as needed`, or unresolved placeholders.
- <other project-specific red lines>

## Technical Notes

- Related files:
- Existing patterns:
- Relevant specs:
- Risks:
```
