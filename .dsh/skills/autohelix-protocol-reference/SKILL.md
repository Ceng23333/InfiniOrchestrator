---
name: autohelix-protocol-reference
description: Field contract of the AutoHelix 0.1.1 campaign yaml (source-edit-spec-2) — constraints, metrics, metric gates, scope, memory, budget, and the ##autohelix parse format.
whenToUse: Use to check a campaign yaml's field semantics before running or editing the loop; the campaign yaml itself stays authoritative.
---

# AutoHelix protocol reference

Distilled from `autohelix/source-edit.yaml` (`spec_version: source-edit-spec-2`)
at InfiniOrchestrator commit `3e362c4`. The selected campaign yaml is
authoritative; this skill only explains its fields.

On DeepSeek Harness, two points of this contract are machine-enforced by the
`autohelix_observe` / `autohelix_trace` tools (hard), while lever choice and
editing stay agent-driven (soft): see the campaign-operator skill.

## Top-level fields

| Field | Meaning |
|-------|---------|
| `goal` | Campaign intent prose plus stop/ship policy; binding text, not a comment |
| `spec_version` | Protocol version, e.g. `source-edit-spec-2` |
| `traceability` | `worktree_manifest`, `artifact_hashes`, `require_rejected_commit` — provenance the controller must preserve |
| `memory` | `failed_levers_path` (jsonl), `require_lever_marker`, `known_failed_levers[]` (`lever`, `rejected_ref`, `rejected_commit`, `failure_class`, optional `metrics`, `reason`) |
| `constraints` | Ordered hard post-edit checks; each is a command string or `{command, timeout}` (default timeout 600s) |
| `metrics` | Observe commands; each has `command` and `values: {metric: higher\|lower}` |
| `acceptance.metric_gates` | `{metric, max_regression_pct}` — reject/revert when the metric regresses beyond the pct vs the pre-lever observation, respecting direction |
| `scope.editable` | Whitelisted paths the loop may change |
| `agent` | `type`, `model`, `timeout_seconds` — harness-agent hint; a DSH soft-harness controller ignores type/model and keeps timeout as patience |
| `budget.iterations` | Soft-loop iteration cap |

## Observation parse contract

Every `metrics[].command` must print one line per value key:

```text
##autohelix[name=number]
```

`name` matches a `metrics[].values` key; the number is the wall metric. An
observe run missing any required `##autohelix` line is a failed observation:
do not invent numbers, stop or revert instead. Profiling instrumentation may
annotate walls for diagnosis, but acceptance uses only unprofiled walls.

On DeepSeek Harness, `autohelix_observe` classifies each observation with a
`downstream` field — parse and trace are not the only destinations:
`trace` (normal gates), `surpass_stop` (goal check met — pass the campaign
goal as `goal: { metric, direction: higher|lower, threshold }`; the stop rule
fires mechanically), `bugfix` (command-level failure: measurement
infrastructure or candidate health broken — fix and re-observe, never a
ledger verdict), `parse_fix` (exit 0 but lines missing/malformed: observe
wiring broken — fix and re-observe).

## Loop invariants

- Ranked evidence comes from the profiling vertex
  (`profile/autohelix_request.json`, HOST/DEVICE/SYNC attribution per entry);
  an entry without attribution is `insufficient_evidence` and must not be
  applied as a lever.

- Exactly one lever (`top_path`) per iteration, chosen from ranked evidence
  (`profile/autohelix_request.json`, `facts/backlog.json`), never from
  `insufficient_evidence` — **hard-enforced since 2026-12-12**: the trace
  vertex gate rejects source-lever `accept` / `metrics_reject` /
  `constraint_failed` records lacking `vertex` provenance (or whose `lever`
  ≠ `vertex.top_path`); the record writes nothing. The rank file is produced
  by the **InfiniProfiler
  attribution vertex** (InfiniProfiler `api,stream` trace + HOST/DEVICE/SYNC split over
  the fiducial workload) — see the harness doc's "Profiling vertex" section;
  when no measure warehouse exists on the host, the controller generates it
  before iteration 1, and every ranked entry must carry that attribution.
- All `constraints` exit 0 before any metric gate runs; any failure means
  revert + ledger `constraint_failed`.
- Gates compare against the pre-lever observation with `max_regression_pct`;
  pass keeps the diff, fail reverts and records `metrics_reject`.
- Ledger per iteration: `$SUITE_DIR/soft_harness/iter-N.md`; status roll-up in
  `$SUITE_DIR/STATUS.md`.
- Failed levers are appended to `failed_levers_path` with their rejected ref,
  commit, failure class, and reason; do not retry a known failed lever without
  first proving its recorded cause is fixed.
