# AutoHelix DSH harness (refined spec)

**Status:** harness-layer contract for running AutoHelix campaigns on DeepSeek
Harness (DSH) as the soft-harness controller.
**Schema id:** `autohelix-baseline-1`
**Companions:** [`performance-promotion-e2e.md`](performance-promotion-e2e.md)
(normative promotion SOP), [`../../autohelix/source-edit.yaml`](../../autohelix/source-edit.yaml)
(protocol example), [`../../.dsh/skills/`](../../.dsh/skills/) (the DSH-native
controller skills — DSH discovers `<projectRoot>/.dsh/skills` automatically).

The reference implementation is the `@local/autohelix-harness` DSH bundle
(local workspace, not checked in here). This document is the repo-side
specification it implements; where the two disagree, the bundle's installed
behavior is the running truth and this doc should be updated.

## Principle: hard trace & parse, soft driving

The harness splits by trust:

- **HARD — parse.** Every `metrics[].command` runs through the harness observe
  tool, which parses `##autohelix[name=number]` in host code. The controller
  never restates a number the tool did not return; running the observe command
  through a raw shell to dodge a failed parse is forbidden.
- **HARD — trace.** Every iteration ledger record is written by the harness
  trace tool, which validates the record against the ledger contract before
  appending. A rejected record writes nothing, so the ledger duty stays
  visibly open.
- **HARD — baseline.** The campaign measures against one predefined,
  reproducible, pinned baseline (below). Tampered or unpinned baselines fail
  observations closed.
- **SOFT — driving.** Choosing the `top_path` lever, editing within
  `scope.editable`, rebuilding/restarting the candidate, running the
  constraints, and deciding gate outcomes stay with the controller (agent),
  exactly as `source-edit.yaml` prescribes. The harness never picks a lever;
  it only refuses to certify what the controller cannot prove.

## Observation contract and downstream routing

An observation is not only "parse + trace". Each observe result carries a
machine-computed `downstream`:

| `downstream` | Condition | Required action |
|---|---|---|
| `trace` | parsed `ok`, goal not met | ledger + metric gates as the loop prescribes |
| `surpass_stop` | goal check met (e.g. unprofiled `primary_wall_ratio >= 1.0`) | stop the loop, record the stop, humans decide ship |
| `bugfix` | command-level failure (nonzero exit, timeout, abort), or baseline unusable | measurement infrastructure / candidate health / baseline is broken: root-cause, fix, re-observe. **Never** a ledger verdict, never a lever revert from this observation |
| `parse_fix` | exit 0 but required `##autohelix` lines missing or malformed | observe script or wiring is broken: fix, re-observe. Also not a ledger verdict |

Goal check: `{ metric, direction: "higher"|"lower", threshold }` — either
passed per call or, preferred, taken from the pinned baseline's stored goal.

## Ledger contract extensions

Beyond the source-edit-spec-2 verdicts:

- `verdict: "surpass_stop"` — records a goal-met stop; requires
  `metrics_after` (the goal-meting observation), no `metrics_before`, no
  paths.
- `lever_kind: "none"` — observe-only / stop records.
- **Baseline trace is required for comparison.** `accept`,
  `metrics_reject`, and `surpass_stop` are comparison verdicts: their walls
  are only comparable when they provably ran against the pinned baseline.
  The record must carry `baseline: {path, integrity}` (copied from the
  `autohelix_observe` result), and the trace tool appends only after finding
  a `reference` event stamped with exactly that integrity in the baseline's
  sibling `-trace.jsonl`. Numbers observed through a raw shell produce no
  reference event and can therefore never be certified into the ledger; a
  record without this provenance is rejected unwritten.

Everything else is unchanged: `accept` requires before/after metric maps;
`constraint_failed` requires `failed_constraint`; `lever_kind: "source"`
requires `paths_changed`.

## Predefined reproducible baseline (`autohelix-baseline-1`)

The runtime may vary (thermal, host moves, noise), so the baseline is
**reproducible rather than completely frozen**. The document splits by
mutability:

| Field | Mutability |
|---|---|
| `source` (reproduction recipe: `{ kind: "observe", command, workdir?, timeout_ms? }`), `goal`, `pin_label`, `tolerance_pct` | **Pinned definition** — immutable; only a human-justified `override_reason` (traced as its own event) may change it |
| `values`, `values_meta` | **Reproducible snapshot** — refreshed only through reproduction; never hand-edited mid-campaign |
| `integrity` | Canonical sha256 over the sorted document (computed by the tool on every write; readers recompute to detect tampering) |

Lifecycle:

1. `baseline.set` — declare once (values snapshot, goal/stop rule,
   `pin_label` from the yaml `pin_baseline`, recipe, tolerance) and **pin
   before iteration 1**. Pinning freezes the definition, not the noise.
2. `baseline.reproduce` — re-run the recorded recipe; per-metric drift vs the
   snapshot decides:
   - drift ≤ `tolerance_pct` (default 5) → snapshot refreshed
     (`values_meta.op: "reproduce"`; noise absorbed, future ratios stay
     honest);
   - drift > tolerance → refused, baseline untouched, measured drift returned
     (`trace: reproduce_drift`); only a human re-pins via
     `accept_drift: true` + `drift_reason` (host move, runtime change) →
     `trace: reproduce_update`, `values_meta.accepted_drift: true`.
   Reproduce at campaign start, after a host move, or whenever runtime
   variance is suspected — before trusting any ratio.
3. Observations reference the baseline by path: integrity and pin state are
   verified **before** the command runs; an unpinned/tampered baseline fails
   the observation (`failure_class: "baseline"`, `downstream: "bugfix"`), and
   every reference is traced (`reference` events) and stamped with the
   baseline hash it ran against.

Trace events on `baseline-trace.jsonl`: `create`, `create+pin`, `pin`,
`update`, `override`, `reproduce`, `reproduce_update`, `reproduce_drift`,
`reproduce_failed`, `integrity_fail`, `reference`. A gap in the local facts
or an unexplained baseline change must be explainable from this trace.
Inspect state read-only with `baseline.get`. See
[`../../autohelix/baseline.example.json`](../../autohelix/baseline.example.json).

## Facts appendix

Sync and review follow the converged promotion-facts contract:
[`../../.cursor/skills/performance-promotion-loop/facts.md`](../../.cursor/skills/performance-promotion-loop/facts.md)
(`promo-facts-1`) and
[`../../.cursor/skills/performance-promotion-loop/review.md`](../../.cursor/skills/performance-promotion-loop/review.md)
(vanilla review page, `#promo-facts` embed + `fetch-config.json`). The DSH
tools enforce the compact pull policy mechanically (summaries only, ~2 MiB
soft cap, raw traces refused; every staged artifact hash-recorded) and compute
every number on the review page. Boundaries: re-sync before ranking input;
review pages are chat-glance surfaces, not the campaign record.

## Profiling vertex (`profile/autohelix_request.json`)

The soft loop's invariant — exactly one `top_path` lever chosen from ranked
evidence, never from `insufficient_evidence` — is a **HARD CONSTRAINT** of
the harness as of 2026-12-12 (operator direction): the trace layer
mechanically refuses any source-lever ledger record (`accept`,
`metrics_reject`, `constraint_failed`) that does not carry real vertex
provenance — `vertex.top_path`, `vertex.top_path_status` ≠
`insufficient_evidence`, non-empty `vertex.attribution_source`, and
`record.lever == vertex.top_path`. Without the vertex the ledger duty stays
open and no iteration can be certified; the campaign cannot proceed past
iteration 0 on vibes. That file is produced by the **profiling vertex**: an
InfiniProfiler (or standalone hcTracer) attribution run over the fiducial
workload.

- **With the measure warehouse present** (campaign host runs the
  InfiniOrchestrator tools): `bin/rank-promotion` / `emit-promo-facts` produce
  and warehouse the rank evidence; the DSH controller skills only verify it
  ("InfiniProfiler tip matches the intended pin"; rank file has a real
  `top_path`).
- **Standalone suites** (remote campaign host, no warehouse): the controller
  must **self-generate the vertex before iteration 1**. Methodology
  (InfiniLM M7 attribution precedent, `EXCLUSIVE_UNION_WITH_EXPLICIT_CORRELATION`):
  1. InfiniProfiler `api,stream` trace over the fiducial workload; isolate the
     steady decode window (first token after the last graph instantiate).
  2. Attribute per API and per kernel, split into **HOST** (launch submit,
     sync-wait), **DEVICE** (kernels), **SYNC** walls.
  3. Pitfalls: tracer `launch` durations are host submit (queue backpressure),
     not device time; one-time init bursts (vendor stream-pool init, tens of
     ms once per process) must never amortize into per-token walls;
     graph-replay dispatch is expected cheap.
  4. Every ranked lever entry carries its HOST/DEVICE/SYNC split; an entry
     without attribution is `insufficient_evidence`.
  5. Record attribution provenance (trace file, profiler mode, traced binary
     fingerprint) in `profile/`.
- Attribution is **diagnostic only**: ranking and lever choice read it, but
  acceptance gates compare unprofiled observe walls; never gate or promote
  from instrumented walls.
- Re-run the vertex when a lever moves the wall by ≥ its own noise floor
  (rankings shift), and after a host move or candidate rebuild that changes
  the executed-op profile.

### No-surpass refinement loop (profile → compare → hypothesize → one lever)

`downstream: "trace"` means the goal is not met; that is the loop's working
state, and each pass through it follows one fixed cycle before source is
touched again:

1. **Unprofiled observe (gate walls).** The gate observation always runs
   with the profiler off; its walls — and the ledger record certifying them
   against the baseline trace — are the only acceptance evidence.
2. **Profiled observe (attribution).** Re-run the same fiducial observe
   with InfiniProfiler attached (`api,stream` trace + HOST/DEVICE/SYNC attribution). Instrumented walls
   are diagnostic only: they never enter the ledger as gate evidence and
   never gate or promote.
3. **Deep dive from trace comparison.** Feed the certified ledger through
   `autohelix_trace_compare`: per-lever `metrics_before → metrics_after`
   deltas, cross-iteration step deltas, plus the HOST/DEVICE/SYNC split of
   the two nearest vertex runs. The hypothesis must name where the wall
   actually moved (host submit, sync-wait, or kernel) and why the previous
   lever under-delivered.
4. **Apply one lever on the hypothesis.** Pick exactly one `top_path`
   lever consistent with the attribution; edit, rebuild, run hard
   constraints, and return to step 1. If the ledger deltas and the
   attribution together cannot localize the wall, the state is
   `insufficient_evidence`: regenerate the profiling vertex instead of
   guessing a lever.

Re-run the vertex whenever a lever moved the wall by ≥ its own noise floor
(rankings shift), and after a host move or candidate rebuild that changes
the executed-op profile.

The DSH controller skills
([`autohelix-campaign-operator`](../../.dsh/skills/autohelix-campaign-operator/SKILL.md),
[`autohelix-protocol-reference`](../../.dsh/skills/autohelix-protocol-reference/SKILL.md))
carry the condensed operator form of this contract in their "Profiling vertex"
sections.

## Relationship to `autohelix run`

The DSH soft-harness replaces the harness **agent/controller**: it runs the
closed loop itself and must not invoke `autohelix run`, `autohelix watch`, or
`codex exec` as the loop owner. Measure tools
(`harness/bin/parse-promo-facts`, `run-promotion-loop-step`, `rank-promotion`,
`emit-promo-facts`) remain the evidence source, invoked through the shell,
unchanged. Humans decide ship.
