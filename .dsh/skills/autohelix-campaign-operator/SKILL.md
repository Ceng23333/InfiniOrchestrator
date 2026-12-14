---
name: autohelix-campaign-operator
description: Run an AutoHelix 0.1.1 yaml campaign as the closed-loop controller (observe, one top_path lever, hard constraints, metric gates, ledger) without autohelix run or Codex.
whenToUse: Use for yaml-driven promotion campaigns (promo-*.yaml, source-edit.yaml) when this agent owns the closed loop and only the measure tools supply evidence.
---

# AutoHelix campaign operator (DSH soft-harness)

You (the agent) **are** the controller. Load an AutoHelix 0.1.1 protocol yaml
and run the closed loop yourself. Do **not** invoke `autohelix run`,
`codex exec`, or any Codex-inside-AH path. InfiniOrchestrator measure tools
remain the evidence source; humans decide ship.

Commands run wherever the campaign environment lives: use this session's shell
tools (bash; add a persistent terminal or ssh when the suite host is remote),
with the environment the suite documents (`IO_ROOT`, `INFINI_TENSOR_WORKTREE`,
`SUITE_DIR`, `HOST_ID`, `DEVICE_TRACK`, …).

## Hard trace & parse, soft driving

On DeepSeek Harness the loop splits by trust:

- **HARD — observations, with routed downstreams.** Run every
  `metrics[].command` through the `autohelix_observe` tool, never through plain
  bash. The tool executes the command, parses `##autohelix[name=number]`
  itself, and returns `values` with a `status` **and a computed `downstream`**
  — trace & parse is not the only destination of an observation:
  - `downstream: "trace"` — normal path: ledger + metric gates as prescribed.
  - `downstream: "surpass_stop"` — the `goal` check met (e.g. unprofiled
    primary_wall_ratio >= 1.0): **stop the loop**, record the stop, humans
    decide ship.
  - `downstream: "bugfix"` — the command itself broke (nonzero exit, timeout,
    abort): the measurement infrastructure or the candidate's health is
    broken. Diagnose and fix, then re-observe. **Do not write a ledger
    verdict** or revert the lever from this observation — it measured nothing.
  - `downstream: "parse_fix"` — exit 0 but required `##autohelix` lines are
    missing/malformed: the observe script or its wiring is broken. Fix it,
    then re-observe. Also not a ledger verdict.
  Its `values` are the **only** wall numbers you may use; never grep the raw
  output yourself or restate a number the tool did not return.
- **HARD — ledger.** Write every iteration record with the `autohelix_trace`
  tool. It enforces the ledger contract (iter, lever, `lever_kind`, verdict,
  `paths_changed` for source levers, before/after metrics for
  accept/metrics_reject, `failed_constraint` for constraint_failed) and writes
  nothing on an invalid record. A rejected `autohelix_trace` call means the
  ledger duty is still open: fix the record, then call again.
- **HARD — predefined, reproducible baseline.** The campaign measures against
  one baseline reference (e.g. the pinned vLLM wall), and the runtime may
  vary — so the baseline is *reproducible*, not just frozen. Declare it once
  with `autohelix_baseline_set` (values snapshot, goal/stop rule, `pin_label`,
  `source` = the baseline observe command, `tolerance_pct`) and **pin it
  before iteration 1**. The pinned *definition* (recipe, goal, pin label,
  tolerance) is immutable; the values are a snapshot that only
  `autohelix_baseline_reproduce` refreshes — it re-runs the recipe, absorbs
  drift within `tolerance_pct`, and refuses beyond it until a human re-pins
  with `accept_drift` + `drift_reason`. Reproduce at campaign start, after a
  host move, or whenever runtime variance is suspected, before trusting any
  ratio. From then on: pass `baseline_path` to every `autohelix_observe`
  call — the tool verifies pin state and integrity hash before running
  anything, traces the reference, and applies the baseline's stored goal. A
  tampered or unpinned baseline fails the observation
  (`failure_class: "baseline"`, `downstream: "bugfix"`) — never take a ratio
  against a drifted baseline. Inspect state with `autohelix_baseline_get`.
- **SOFT — driving.** Choosing the `top_path` lever, editing within
  `scope.editable`, rebuilding/restarting the candidate, running the
  constraints commands, and deciding gate outcomes remain agent decisions,
  exactly as the yaml and the rules below prescribe. The harness never picks a
  lever for you; it only refuses to certify what you cannot prove.

## Controller = yaml only

Read these fields from the selected protocol (default metax-49 C550 below):

| Field | Role |
|-------|------|
| `goal` | Campaign intent + stop/ship policy text |
| `constraints` | **Hard** post-edit must-pass checks (AH constraint phase) |
| `metrics[].command` | Wall observe command; parse `##autohelix[name=number]` |
| `metrics[].values` | Direction: `higher` / `lower` |
| `acceptance.metric_gates` | Regression thresholds after constraints pass |
| `scope.editable` | Only paths you may change |
| `budget.iterations` | Soft-loop cap |

Ignore `agent.type` / `agent.model` for execution — this skill replaces the
harness agent. Keep `agent.timeout_seconds` only as an operator patience hint.
Field semantics: load the `autohelix-protocol-reference` skill.

## Hard constraints (required)

`constraints` is **not** an observe fallback. It is the AutoHelix constraint
phase: after the one-lever edit and candidate rebuild/restart, **every**
entry must exit 0 before metrics may accept the iter.

Rules:

1. Run constraints **in yaml order**, from `$ITW`, with the same env the
   metrics command needs (`SUITE_DIR`, `INFINI_TENSOR_WORKTREE`, `HOST_ID`,
   `DEVICE_TRACK`, …).
2. Each item may be a bare command string or `{command, timeout}` — honor
   timeout when present; default timeout 600s.
3. On **any** non-zero exit, stderr failure, hang/timeout, or missing
   required health signal: **reject the iter immediately** — revert the
   editable diff, restore the prior candidate process/env if restarted,
   write `constraint_failed` in the ledger, **skip** `acceptance.metric_gates`
   accept (do not keep a constraint-failed change even if a stale wall looks
   better).
4. Do not weaken constraints by substituting `metrics.command` for them.
   Metrics run only after all constraints pass.
5. Prefer **harder** constraint lists than "observe only". A single
   `observe_metrics_*.py` line is too weak for live candidate loops: it does
   not prove the server is healthy or that the lever is actually loaded.

### Harder default constraint set (metax-49 C550)

If the yaml still lists only the observe script, **strengthen the effective
constraint phase** (and prefer updating the yaml to match) to at least:

```yaml
constraints:
  - command: bash -lc 'curl -sf --noproxy "*" --max-time 10 http://127.0.0.1:$(cat "$SUITE_DIR/candidate_port.txt")/v1/models >/dev/null'
    timeout: 60
  - command: bash -lc 'curl -sf --noproxy "*" --max-time 120 -H "Content-Type: application/json" -d "{\"model\":\"Qwen3-8B\",\"messages\":[{\"role\":\"user\",\"content\":\"ping\"}],\"max_tokens\":8,\"temperature\":0,\"stream\":false,\"ignore_eos\":true}" http://127.0.0.1:$(cat "$SUITE_DIR/candidate_port.txt")/v1/chat/completions >/dev/null'
    timeout: 180
  - command: env SUITE_DIR=<suite> INFINI_TENSOR_WORKTREE=<itw> HOST_ID=metax-49 DEVICE_TRACK=metax python3 deployment/infinilm-prod/observe_metrics_metax49.py
    timeout: 120
```

Meaning: **/v1/models** proves the candidate process is up on the intended
port; **chat smoke** proves the lever-loaded server serves; **observe_metrics**
proves `##autohelix[…]` lines still parse (wiring check only).

When InfiniLM source under `scope.editable` changes require a host/image
rebuild, also require the campaign rebuild/verify commands **before** health
(e.g. `deployment/infinilm-prod/rebuild.sh`) as earlier constraint entries.
Do not claim constraint-pass on a restart that never loaded the new bits.

Record each constraint's exit code and a short log tail under
`$SUITE_DIR/soft_harness/iter-N/constraints/`.

## Default campaign (metax-49 C550 example)

```bash
source /home/zenghua/workspace/metax49-promo.env
ITW=/home/zenghua/workspace/InfiniTensorWorktree-2026.11.24-infinilm-showroom-eager-catchup
SUITE_DIR="$ITW/artifacts/promo/suite-c550-i128"
SPEC="$ITW/autohelix/promo-c550-metax49.yaml"
ORCH_ROOT=<local InfiniOrchestrator checkout>
```

Confirm before looping:

- InfiniProfiler tip matches the intended pin (e.g. `fe1bad9` with MetaX
  `graph.replay_exclusive` adapters).
- `$SUITE_DIR/profile/autohelix_request.json` (or `facts/backlog.json`) has a
  real `top_path` (e.g. `graph.replay_exclusive`), not stale
  `insufficient_evidence`.
- `promote.may_apply=false` / `stop_before_promote` → improve under editable
  scope only; **do not ship/land**.

## Profiling vertex (generate the rank evidence before iteration 1)

The rank file above does not appear on its own: it is produced by an
**InfiniProfiler attribution run** (`api,stream` trace over the
fiducial workload → decode-window isolation → profiler split into HOST
launch-submit / DEVICE kernel / SYNC-wait walls). When the InfiniOrchestrator
measure warehouse is present on the campaign host, `bin/rank-promotion` /
`emit-promo-facts` produce it. When it is not (remote campaign host,
standalone suite), the controller **must self-generate it before iteration 1** —
the loop refuses to pick a lever from `insufficient_evidence`, and the
confirm checklist above fails closed on a stale or missing rank file.

Methodology requirements (from the InfiniLM M7 attribution precedent):

- Attribute per API **and** per kernel; every ranked lever entry must carry a
  HOST/DEVICE/SYNC split (e.g. "attn 12 ms/tok: 9.1 device + 2.1 host launch
  + 0.8 sync-wait"). An entry without attribution is `insufficient_evidence`.
- Reclassify tracer `launch`-duration fields as **HOST submit** (they include
  queue backpressure, not device time).
- One-time init bursts (e.g. vendor stream-pool init ~tens of ms once per
  process) are **never** amortized into per-token walls; isolate the steady
  decode window (first token after the last graph instantiate).
- Graph-replay dispatch is expected cheap — flag, don't chase.
- Trace/attribution runs are **diagnostic only**: acceptance gates use
  unprofiled observe walls; never promote or gate from instrumented walls.
- Record attribution provenance (trace file, profiler mode — e.g.
  `EXCLUSIVE_UNION_WITH_EXPLICIT_CORRELATION` — and the traced binary's
  fingerprint) in `profile/` next to the rank file; re-run attribution after
  any lever that moves the wall by ≥ its own noise floor.

## Source edit vs deploy knobs (hard)

When `InfiniLM/` is in `scope.editable` **and** any of the following is true,
the iter lever **must** be an InfiniLM **source code** change (Python and/or
`csrc/`), not a deployment env/default knob flip:

- `top_path` starts with `graph.` (e.g. `graph.replay_exclusive`)
- Ranker `lever` / `lever_hint` mentions source scope / inspect source /
  mechanism in InfiniLM
- Suite notes say deployment-only / `host_graph_command` knobs are exhausted

**Knob-only is invalid** for those iters: do **not** count as a completed
lever changing only `deployment/infinilm-prod/start.sh` (or Dockerfile /
manifest) defaults such as `INFINI_CUDAGRAPH_POLICY`,
`INFINI_GRAPH_SKIP_TAIL_SYNC`, `INFINI_FA_INGRAPH`,
`INFINI_MAX_NUM_BATCHED_TOKENS`, `ENABLE_GRAPH`, scheduler flags, etc.
Deploy files may still be touched **only** as rebuild/restart glue after a
real InfiniLM diff (e.g. to pick up a rebuilt `.so`), never as the sole
mechanism.

Ledger must record: `lever_kind: source` | `deploy_knob` (record
`invalid_knob_only` if a source-required path was answered with knobs only);
paths under `InfiniLM/` that changed (`git diff --stat`); whether rebuild
loaded the new bits into the candidate.

## Profiling vertex (`profile/autohelix_request.json`)

The invariant — exactly one `top_path` lever from ranked evidence, never from
`insufficient_evidence` — is a **HARD GATE** as of 2026-12-12: `autohelix_trace`
rejects any source-lever record (`accept` / `metrics_reject` /
`constraint_failed`) without `vertex` provenance (`top_path`,
`top_path_status` ≠ `insufficient_evidence`, `attribution_source`), and
requires `lever == vertex.top_path`. On warehouse-backed campaign hosts,
`bin/rank-promotion` / `emit-promo-facts` produce it; you only verify it
(InfiniProfiler tip matches the intended pin; a real `top_path`, not stale
`insufficient_evidence`). On standalone suites you must **self-generate the
vertex before iteration 1 or no trace call will ever succeed**
(InfiniLM M7 attribution methodology,
`EXCLUSIVE_UNION_WITH_EXPLICIT_CORRELATION`):

1. InfiniProfiler `api,stream` trace over the fiducial workload; isolate the steady
   decode window (first token after the last graph instantiate).
2. Attribute per API and per kernel; split into **HOST** (launch submit,
   sync-wait), **DEVICE** (kernels), **SYNC** walls.
3. Pitfalls: tracer `launch` durations are host submit (queue backpressure),
   not device time; one-time init bursts (vendor stream-pool init, tens of ms
   once per process) must never amortize into per-token walls; graph-replay
   dispatch is expected cheap.
4. Every ranked lever entry carries its HOST/DEVICE/SYNC split; an entry
   without attribution is `insufficient_evidence`.
5. Record attribution provenance (trace file, profiler mode, traced binary
   fingerprint) under `profile/`.

Attribution is **diagnostic only**: ranking and lever choice read it, but
gates compare unprofiled observe walls — never gate or promote from
instrumented walls. Re-run the vertex when a lever moves the wall by >= its
own noise floor (rankings shift), after a host move, or after a candidate
rebuild that changes the executed-op profile.

## Soft-loop algorithm

For `iter = 1 .. budget.iterations`:

1. **Observe** — from `$ITW`, run `metrics[].command` only. Require
   `##autohelix[…]` lines for every key in `metrics[].values`.
2. **Stop checks** — every observe call passes `baseline_path`; the pinned
   baseline's goal is the stop rule, so `downstream: "surpass_stop"` fires
   mechanically. On it: stop the loop, record with `autohelix_trace`
   (`verdict: surpass_stop`, `lever_kind: none`, `metrics_after` = the
   goal-meting observation), human ship only. Budget exhausted → stop, write
   STATUS.
3. **Rank input** — read suite `profile/autohelix_request.json` /
   `facts/backlog.json`; if absent or stale, self-generate the profiling
   vertex first (see Profiling vertex). Apply **exactly one** `top_path`
   lever. Do not invent wall ratios or invent graph levers from
   `insufficient_evidence`.
4. **Edit** — change only files under `scope.editable`. For source-required
   paths, produce a real `InfiniLM/` diff for that one mechanism. Leave
   measure scripts, `autohelix/` protocol body (except intentional
   constraint-list hardening), `scripts/promo/`, and the frozen vLLM baseline
   untouched as levers.
5. **Rebuild/restart** — rebuild candidate artifacts when the InfiniLM diff
   needs them; restart candidate only; never overwrite the frozen vLLM
   baseline. Env-only restart without a source/artifact change is not enough
   for source-required paths.
6. **Hard constraints** — run every `constraints` entry (or the harder C550
   default set above if the yaml is observe-only). On failure → revert +
   `constraint_failed` + next iter (no metric accept).
7. **Re-observe** — same `metrics[].command` after constraints pass. Parse
   `##autohelix` again. Prefer a fresh unprofiled wall when the lever changed
   runtime behavior; do not invent ratios.
8. **Metric gates** — for each `acceptance.metric_gates` entry, reject/revert
   if the metric regresses beyond `max_regression_pct` relative to the
   pre-lever observation (respect `higher`/`lower`). On pass, keep the diff.
9. **Ledger** — `$SUITE_DIR/soft_harness/iter-N.md` must include lever,
   `lever_kind`, InfiniLM paths touched, constraint results, before/after
   metrics, and `accept` | `constraint_failed` | `metrics_reject` |
   `invalid_knob_only` | `surpass_stop`. Refresh `$SUITE_DIR/STATUS.md`.

```text
Load_AH_yaml → Observe → Parse_##autohelix
  → primary>1.0? stop (human ship)
  → iters left? else stop
  → one top_path lever (InfiniLM source when required)
  → rebuild/restart candidate with new bits
  → HARD constraints (all must pass) else revert
  → re-observe → metric_gates → accept|revert → next
```

### No-surpass refinement (profile → compare → hypothesize → one lever)

`downstream: "trace"` = goal not met. Before touching source again, run the
fixed cycle:

1. **Unprofiled observe** (profiler off) — the gate walls; the only
   acceptance evidence, certified against the baseline trace.
2. **Profiled observe** — same fiducial command with InfiniProfiler attached
   (`api,stream` trace + HOST/DEVICE/SYNC attribution).
   Instrumented walls are diagnostic only: never ledgered, never gated.
3. **Deep dive** — run `autohelix_trace_compare` on the certified ledger:
   per-lever before→after deltas + cross-iteration step deltas, read
   against the HOST/DEVICE/SYNC split of the two nearest vertex runs. The
   hypothesis must name where the wall moved (host submit / sync-wait /
   kernel) and why the previous lever under-delivered.
4. **Apply exactly one** `top_path` lever consistent with the hypothesis;
   edit → rebuild → hard constraints → back to step 1. If deltas +
   attribution cannot localize the wall, it is `insufficient_evidence` —
   regenerate the profiling vertex, do not guess a lever.

## Competing controllers

Before starting the soft loop, ensure no live `autohelix run` owns the same
ITW/suite:

```bash
pkill -f 'autohelix run' || true
# leave $SUITE_DIR artifacts intact
```

## Observation helpers (not the controller)

- Suite wall: `$SUITE_DIR/compare.json` (unprofiled primary).
- Profiler rank: `$SUITE_DIR/profile/` — diagnostic only; never promote from
  instrumented walls.
- Facts validate: `"$ORCH_ROOT/harness/bin/parse-promo-facts"` or
  `performance-promotion-loop/scripts/parse_promo_facts.py`.
- InfiniOrchestrator harness bins (`bin/run-promotion-loop-step`,
  `bin/rank-promotion`, `bin/emit-promo-facts`) run Observe→Parse turns and
  warehouse emits; they never apply levers.

## Forbidden

- Answering `graph.*` / source-scoped `top_path` with **only** deploy knob
  switches while `InfiniLM/` is editable
- Skipping or soft-failing `constraints` to reach metric gates faster
- Treating `constraints` as interchangeable with `metrics.command`
- Claiming constraint-pass after env restart without loading rebuilt InfiniLM
  artifacts for a source lever
- `autohelix run`, `autohelix watch` as the loop owner, `codex exec`
- Inventing `WALL_DECODE_RATIO` / primary wall numbers
- Restating a number the `autohelix_observe` tool did not return, or running
  the metrics command through plain bash to dodge a failed parse
- Writing a ledger record anywhere but `autohelix_trace`
- Editing, re-deriving, or hand-refreshing a pinned baseline mid-campaign
  (values change only through `autohelix_baseline_reproduce`, or a human
  override with a reason); running observations against an unpinned or
  tampered baseline (the tool refuses)
- Multi-lever edits before re-observe
- Editing measure scripts, `scripts/promo/`, or `autohelix/` as a performance
  lever (constraint-list hardening in the yaml is operator setup, not a lever)
- Overwriting frozen vLLM baseline mid-loop
- Ship / `autohelix land` / matrix retag while `may_apply=false` or
  `stop_before_promote`
- Promoting from profiled (instrumented) walls

## Success for one apply turn

- Soft loop engaged the suite `top_path` (not stuck on `insufficient_evidence`)
- Source-required paths produced a real `InfiniLM/` diff (`lever_kind: source`)
- Post-edit **hard constraints** all passed (or iter recorded `constraint_failed`
  with revert)
- Metrics came from `autohelix_observe` (`status: "ok"`) only after
  constraint-pass, and every iter's record was accepted by `autohelix_trace`
- Every observation routed by its `downstream`: `trace` → gates;
  `surpass_stop` → loop stopped for human ship; `bugfix` / `parse_fix` →
  root-caused, fixed, and re-observed with **no** ledger verdict taken from
  the failed observation
- The whole campaign ran against one pinned baseline: integrity verified on
  every observation, references traced, and any override reason-recorded
- Gate decision recorded under `$SUITE_DIR/soft_harness/` + `STATUS.md`
- No competing `autohelix run`
