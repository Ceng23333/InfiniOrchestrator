# Refined promo-loop harness: preflight, permits, lever verifier, degenerate reject, re-vertex

Status: implemented in `harness/adapters/promo_loop/` (controller.py + campaign.py).
All new sections are OPTIONAL — existing campaign yamls run unchanged.

Lessons encoded (each maps 1:1 to a real iteration cost in the c610 minicpm5-16a3
AutoHelix campaign, 2026-12-15/16):

| Incident | Mechanism added |
|---|---|
| iter4 looked clean with `CAP_ON=False env=None` (lever never reached engine) | `lever_verifier` — abort without ledger unless lever echo is proven |
| iter5 `MAX_BATCH=4` wedge surfaced as `bugfix` | `acceptance.degenerate` — parsed-but-degenerate bench = `metrics_reject` |
| ~3 iterations burned on stale/wrong `top_path` | `profiling.on_move` — re-vertex gate after accepted levers with wall move ≥ threshold |
| "all infini* editable" declared only mid-campaign | `permits` — classes claimed up front, injected into every agent prompt |
| iters 1–2 lost to tooling false-fails; takeover had no record of audited glue | `preflight` — evidence-backed checklist popped before budget starts, ledgered as `kind: preflight` |

## Campaign yaml extensions

```yaml
# Optional: preflight checklist, run once before baseline. Hard item fails => run
# aborts BEFORE any budget is spent. Every item is ledgered (kind: preflight).
preflight:
  - label: health-baseline
    where: host                 # or local
    command: curl -sf http://localhost:19000/health
    timeout: 60
    # optional: expect_regex: '"status":\s*"healthy"'
  - label: lever-glue-audited   # optional items are waived with an explicit ledger note
    optional: true
    command: grep -q 'INFINITORCH_M15_TP_CAPTURE' deployment/boot-candidate.sh

# Optional: permit classes for lever picking. Injected into every agent prompt;
# a lever outside all classes must stop the loop as a hard blocker, not skip silently.
permits:
  classes: [deploy, shim_source, infini_stack]
  claimed: >
    full infini* stack editable; rebuilds allowed only via staged ABI ladder
    (infinirt -> infiniccl -> infiniops/core) into an out-of-prefix staging dir

# Optional: proof the lever is actually loaded INSIDE the engine container, run by
# the controller right after apply, BEFORE constraints. Failure (rc != 0 or no
# regex match) aborts the iteration with NO ledger entry — an unloaded lever
# produces no verdict (fix boot glue, retry).
lever_verifier:
  where: host
  command: docker exec c610-m16-boot sh -c 'env | grep -E "CAP_ON|MAX_BATCH" ; cat /boot/markers'
  expect_regex: 'CAP_ON=True'
  timeout: 120

acceptance:
  metric_gates:                 # unchanged
    - { metric: shim_tokps, max_regression_pct: 2 }
  degenerate:                   # NEW: parsed-but-degenerate bench = candidate regression
    - { metric: success_rate_strict, below: 0.5 }

# Optional: re-vertex gate. After an ACCEPTED lever that moved `metric` by
# >= move_pct (vs best-so-far), run these profiling steps and ledger the record
# (kind: profiling, does not consume a lever iteration).
profiling:
  metric: shim_tokps
  move_pct: 2.0
  on_move:
    - label: dlpti-capture-filtered
      where: host
      command: /home/.../wrap-dlpti.sh --mask cmd,cu,curt --bench-timeout 180
      timeout: 1800
```

## Ledger record kinds

- `kind: lever` — normal iterations (accept/reject/baseline/surpass), as before.
- `kind: preflight` — checklist result with per-item ok/rc/regex flags; resume logic
  ignores it (iteration 0 stays the baseline record).
- `kind: profiling` — re-vertex runs; visible cost, not charged to the lever budget.

## Semantics kept intact

- AutoHelix protocol unchanged: one lever per iteration, hard constraints, gates vs
  accepted-only history, surpass stop, `history.jsonl` resume, dashboard.
- All new behavior is opt-in per campaign yaml; dry-run renders the new command
  surface like the rest.
