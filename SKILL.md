---
name: sigma-atp-monitor
description: Local-first tracker that counts LLM agent token usage as ATP (compute energy), separates reactive inference from autonomous consolidation, tracks cloud vs local sources, and enforces optional daily cloud quotas with local-autotrophy routing and infinite mode.
version: 3.0.0
tags: [observability, token-usage, cost-tracking, local-first, agent-memory, quota-routing]
keywords: [atp, tokens, llm-cost, reactive, autonomous, metabolism, quota, infinite-mode, local-first]
use_cases: [audit agent token usage, split reactive vs autonomous cycles, route cloud quota to local models, run unlimited local-first metabolism tracking, generate a local ATP report]
---

# Sigma ATP Monitor

A local, zero-dependency Python utility (`scripts/sigma_atp.py`, < 20 KB) that tracks an LLM agent's token expenditure as **ATP** (digital metabolic energy). It separates **reactive inference** (light reactions) from **autonomous consolidation** (Calvin cycle), tracks **cloud vs local** sources, supports an optional **daily cloud quota** with automatic local-autotrophy routing, and includes an **infinite mode** (quota 0) for unlimited local-first tracking. It stores only counts, timestamps, tags, phase and source — never prompt or response text.

## When to use

- Measure how many tokens/ATP an agent session spent.
- Compare reactive inference against autonomous background work.
- Track cloud vs local (autotrophy) energy consumption.
- Enforce a daily cloud quota and route to local models at 60% / 85% thresholds.
- Produce a private, local-first usage report with no network calls or accounts.

## Files

- `scripts/sigma_atp.py` — self-contained Python 3.8+ script (standard library only, < 20 KB). Write it unchanged to a temporary file, run it, then delete it.

## Workflow

1. Verify the script works:
   `python sigma_atp.py selftest`
2. Log a cycle from character counts (never pass or store the prompt/response text):
   `python sigma_atp.py log --project <slug> --log-dir <dir> --tag reactive --source cloud --in-chars <N> --out-chars <M> --json`
   - `reactive` (or `light_reactions`): synchronous, user-triggered inference.
   - `autonomous` (or `calvin_cycle`): background consolidation, indexing, memory synthesis.
   - Any other tag is counted as `other`; override with `--phase reactive|autonomous|other`.
   - `--source cloud|local|unspecified` (default `unspecified`; aliases: `nube`/`api` -> cloud, `riemann`/`bare-metal` -> local). Only `cloud` cycles count toward the daily quota.
3. Optional daily cloud quota and routing:
   - Pass `--quota <N>` (default `0` = **infinite mode**: unlimited, no ceiling, routes to local).
   - Thresholds: `--warn-pct 60` (WARNING -> local) and `--crit-pct 85` (CRITICAL -> local); `0 <= warn < crit <= 100`.
   - Statuses: `INFINITE` (quota 0), `HEALTHY` (cloud), `WARNING` (local), `CRITICAL` (local).
4. Read the report:
   `python sigma_atp.py report --project <slug> --log-dir <dir> [--quota <N>]`
   Add `--json` for structured fields: `Project`, `Total Cycles`, `Input ATP`, `Output ATP`, `Total Tokens`, `Biomass (Bytes)`, `Reactive ATP`, `Autonomous ATP`, `Other ATP`, `Autonomous Share (%)`, `Cloud ATP`, `Local ATP`, `Unspecified ATP`, `Daily Quota`, `Quota Used`, `Quota Remaining`, `Quota %`, `Quota Status`, `Recommendation`, `Infinite Mode`, `Tags`, `Last Activity`.
5. Ask which model to route to:
   `python sigma_atp.py suggest --project <slug> --log-dir <dir> [--quota <N>] [--prefer-heavy] [--json]`
   - Routes to `local` (`sigma-v1.gguf` fast / `Qwen3.8-27B-Uncensored-Q4_K.gguf` heavy, 32 MB RAM Riemann runner) when quota >= warning or in infinite mode; otherwise `cloud` (`gemini-4-hydrogen-medium`).
6. Deliver a concise report to the user: total cycles, reactive vs autonomous share, cloud vs local ATP, quota status/route, and top tags. Keep the JSON log local.

## Notes

- Default ATP estimator: `len(str(text)) // 4` (about 4 characters per token in English/code), fully offline.
- Logs live at `<log-dir>/<slug>_metabolism.json`. Writes are atomic, project names are sanitized before touching disk, and corrupt logs are quarantined to `*.corrupt-<timestamp>` instead of being overwritten.
- v1 and v2 logs migrate automatically; cycles without a source are counted as `unspecified`.
- Library usage: `from sigma_atp import SigmaATPMonitor, compute_quota, classify_source, format_report`; call `log_metabolism(input_text, output_text, tag=..., source=...)`, `log_reactive(...)`, `log_autonomous(...)`, `log_counts(in_chars, out_chars, source=...)`, `get_atp_report()`, `get_quota_status()`, `suggest_model()`.
