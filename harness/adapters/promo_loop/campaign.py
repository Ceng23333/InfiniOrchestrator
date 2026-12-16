"""Campaign config loader: AutoHelix-compatible protocol + promo_loop extensions."""

from __future__ import annotations

from pathlib import Path

import yaml


class CampaignError(RuntimeError):
    pass


def _require(mapping: dict, key: str, ctx: str):
    if not isinstance(mapping, dict) or key not in mapping or mapping[key] in (None, "", [], {}):
        raise CampaignError(f"{ctx}: missing required key '{key}'")
    return mapping[key]


def load_campaign(path: str | Path) -> dict:
    path = Path(path).resolve()
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise CampaignError(f"{path}: top level must be a mapping")

    goal = str(_require(doc, "goal", path.name)).strip()
    run = doc.get("run") or {}
    host_key = _require(run, "host", "run")
    repo = Path(str(_require(run, "repo", "run"))).expanduser().resolve()
    hosts = _require(doc, "hosts", path.name)
    if host_key not in hosts:
        raise CampaignError(f"hosts: no entry '{host_key}'")
    host = hosts[host_key]
    if isinstance(host, str):
        host = {"ssh": host}
    _require(host, "workspace", f"hosts.{host_key}")

    where_default = (doc.get("defaults") or {}).get("where", "host")
    constraints = []
    for i, c in enumerate(doc.get("constraints") or []):
        constraints.append({
            "command": str(_require(c, "command", f"constraints[{i}]")),
            "timeout": int(c.get("timeout", 600)),
            "where": c.get("where", where_default),
            "label": c.get("label") or f"constraint-{i + 1}",
        })
    apply_steps = []
    for i, c in enumerate(doc.get("apply") or []):
        apply_steps.append({
            "command": str(_require(c, "command", f"apply[{i}]")),
            "timeout": int(c.get("timeout", 900)),
            "where": c.get("where", "host"),
            "label": c.get("label") or f"apply-{i + 1}",
        })
    observables = []
    for i, o in enumerate(doc.get("observables") or []):
        observables.append({
            "command": str(_require(o, "command", f"observables[{i}]")),
            "values": {str(k): str(v) for k, v in (o.get("values") or {}).items()},
            "timeout": int(o.get("timeout", 900)),
            "where": o.get("where", where_default),
            "label": o.get("label") or f"observable-{i + 1}",
        })
    if not observables:
        raise CampaignError("observables: at least one entry required")

    gates = (doc.get("acceptance") or {}).get("metric_gates") or []
    degenerate = (doc.get("acceptance") or {}).get("degenerate") or []
    agent = doc.get("agent") or {}
    budget = doc.get("budget") or {}
    stop = doc.get("stop") or {}
    dash = doc.get("dashboard") or {}
    editable = doc.get("editable") or (doc.get("scope") or {}).get("editable") or []

    # -- refined-harness extensions ------------------------------------
    preflight = []
    for i, p in enumerate(doc.get("preflight") or []):
        preflight.append({
            "command": str(_require(p, "command", f"preflight[{i}]")),
            "timeout": int(p.get("timeout", 300)),
            "where": p.get("where", where_default),
            "label": p.get("label") or f"preflight-{i + 1}",
            "expect_regex": p.get("expect_regex"),
            "optional": bool(p.get("optional", False)),
        })

    lv = doc.get("lever_verifier") or {}
    lever_verifier = None
    if lv:
        lever_verifier = {
            "command": str(_require(lv, "command", "lever_verifier")),
            "timeout": int(lv.get("timeout", 120)),
            "where": lv.get("where", where_default),
            "label": lv.get("label") or "lever-verifier",
            "expect_regex": lv.get("expect_regex"),
        }

    permits = doc.get("permits") or {}
    profiling = doc.get("profiling") or {}
    prof_steps = []
    for i, p in enumerate(profiling.get("on_move") or []):
        prof_steps.append({
            "command": str(_require(p, "command", f"profiling.on_move[{i}]")),
            "timeout": int(p.get("timeout", 1800)),
            "where": p.get("where", where_default),
            "label": p.get("label") or f"profile-{i + 1}",
        })

    return {
        "path": path,
        "goal": goal,
        "run": {"repo": repo, "host": host_key},
        "hosts": {host_key: host},
        "editable": [str(p) for p in editable],
        "apply": apply_steps,
        "constraints": constraints,
        "observables": observables,
        "acceptance": {
            "metric_gates": [
                {"metric": str(g["metric"]), "max_regression_pct": float(g.get("max_regression_pct", 10))}
                for g in gates
            ],
            "degenerate": [
                {"metric": str(d["metric"]), "below": float(d["below"])} for d in degenerate
            ],
        },
        # refined-harness extensions
        "preflight": preflight,
        "lever_verifier": lever_verifier,
        "permits": {
            "classes": [str(x) for x in (permits.get("classes") or [])],
            "claimed": str(permits.get("claimed") or ""),
        },
        "profiling": {
            "on_move": prof_steps,
            "metric": profiling.get("metric"),
            "move_pct": float(profiling.get("move_pct", 2.0)),
        },
        "stop": {
            "surpass_metric": stop.get("surpass_metric"),
            "surpass_threshold": float(stop.get("surpass_threshold", 1.0)),
        },
        "dashboard": {
            "publish_dir": Path(str(dash["publish_dir"])).expanduser() if dash.get("publish_dir") else None,
        },
        "agent": {
            "type": agent.get("type", "codex"),
            "command": agent.get("command"),
            "model": agent.get("model"),
            "reasoning_effort": agent.get("reasoning_effort"),
            "timeout_seconds": int(agent.get("timeout_seconds", 2700)),
            "extra_args": [str(a) for a in (agent.get("extra_args") or [])],
        },
        "budget": {"iterations": int(budget.get("iterations", 5))},
    }
