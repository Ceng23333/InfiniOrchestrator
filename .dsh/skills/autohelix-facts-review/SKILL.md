---
name: autohelix-facts-review
description: Stage promotion facts from campaign hosts and render the promo-facts-1 review page — the InfiniOrchestrator facts appendix for AutoHelix on DeepSeek Harness.
whenToUse: Use when the user asks to sync, stage, review, or visualize campaign facts; or before/after a campaign turn to refresh the human-facing review.
---

# AutoHelix facts review appendix

Facts are the human-facing evidence layer of a promotion campaign
(`promo-facts-1`): campaign identity, per-iter walls, ranked backlog, ship
decisions. On DeepSeek Harness this appendix is two tools plus this skill;
the loop itself is the `autohelix-campaign-operator` skill.

## Sync — `autohelix_facts_sync`

Stage facts with the repo's **compact pull policy**, enforced by the tool:

- Pull only summaries: `compare.json` (wall gate), `promotion_backlog.json`,
  FINDINGS markdown, `campaign.json` / `iters.jsonl` / `combined.json`, and
  `profile/autohelix_request.json`.
- Refused mechanically: raw traces (`.nsys`, chrome traces, archives) and
  anything over the ~2 MiB soft cap — summarize on the remote host instead
  (`harness/bin/parse-promo-facts summarize`, `warehouse-compact`).
- Every outcome (staged / refused / failed) is hash-recorded into
  `sync-manifest.json` + `sync.jsonl`. A gap in the local facts tree must be
  explainable from that trace; never hand-copy a fact file around the tool.

Give `entries` as `{path, host}` (host absent = local path) and one
`dest_dir`, keeping the per-host layout the repo expects
(`facts/<host>/campaigns.json`). Prefer remote summarize → small JSON over
pulling vendor trees.

## Visualize — `autohelix_facts_visualize`

Render the review page from a staged facts directory. The tool discovers
envelope documents and suite layouts, computes every number (headline ratio,
gate badges, wall-timeline bars, backlog shares, pie slices), and writes the
vanilla no-CDN page per the repo contract: `review/index.html` with embedded
`#promo-facts` JSON, sibling `facts.json`, and `fetch-config.json`
(`promo-facts-fetch-1`, same-directory source). Serve it for **Fetch latest**
(`python -m http.server 8765 --directory <review>`); under `file://` the
embedded snapshot still renders, the reload button explains the limit.

Do not edit the HTML to change a number; fix the facts upstream and re-sync,
or re-emit the envelope with `harness/bin/parse-promo-facts`.

## Boundaries

- Facts are evidence for humans; the agent does not decide a lever from a
  stale snapshot — re-sync before ranking input.
- Review pages are chat-glance surfaces, not the campaign record; `$SUITE_DIR`
  artifacts and the warehouse stay authoritative.
- Never promote from profiled walls; the review page shows the `profiled`
  marker and gates, and the loop skill's rules still apply.


### Serving & foreign-origin embeds (fetch that actually works)

`Fetch latest` runs a browser `fetch()` from the page's origin. Relative
`sources[].url` values only work when the page is opened over HTTP from the
review directory itself. Two failure modes to avoid:

- `file://` — the browser blocks fetch entirely; the page falls back to the
  embedded snapshot.
- Foreign-origin embeds (GUI/Canvas panels) — a relative URL resolves against
  the embedding origin (no facts there): silent `Failed to fetch`.

Emit `fetch-config.json` with a relative URL for same-directory serving, and
when the consumer embeds the page in a foreign origin, set `sources[].url` to
an absolute URL and serve the directory with CORS headers
(`Access-Control-Allow-Origin: *`) — checked-in utility:
`examples/review/serve_with_cors.py`. Surface the remedy in the page's fetch
status (the template does this in `explainFetchFailure`).

Browser load order: