---
name: sigma-atp-monitor
description: Local-first tracker that counts LLM agent token usage as ATP (compute energy), separates reactive inference from autonomous consolidation, and reports totals without storing prompt text.
version: 2.0.0
tags: [observability, token-usage, cost-tracking, local-first, agent-memory]
keywords: [atp, tokens, llm-cost, reactive, autonomous, metabolism]
use_cases: [audit agent token usage, split reactive vs autonomous cycles, generate a local ATP report]
---

# Sigma ATP Monitor

A local, zero-dependency Python utility that tracks an LLM agent's token expenditure as **ATP** (digital metabolic energy). It separates **reactive inference** (light reactions: synchronous, user-triggered calls) from **autonomous consolidation** (Calvin cycle: background indexing, memory synthesis, self-correction) and stores only counts, timestamps and tags — never prompt or response text.

## When to use

- Measure how many tokens/ATP an agent session spent.
- Compare reactive inference against autonomous background work.
- Produce a private, local-first usage report with no network calls or accounts.

## Files

- `scripts/sigma_atp.py` — self-contained Python 3.8+ script (standard library only). Write it unchanged to a temporary file, run it, then delete it.

## Workflow

1. Verify the script works:
   `python sigma_atp.py selftest`
2. Log a cycle from character counts (never pass or store the prompt/response text):
   `python sigma_atp.py log --project <slug> --log-dir <dir> --tag reactive --in-chars <N> --out-chars <M> --json`
   - `reactive` (or `light_reactions`): synchronous, user-triggered inference.
   - `autonomous` (or `calvin_cycle`): background consolidation, indexing, memory synthesis.
   - Any other tag is counted as `other`; override with `--phase reactive|autonomous|other`.
3. Read the report:
   `python sigma_atp.py report --project <slug> --log-dir <dir>`
   Add `--json` for structured fields: `Project`, `Total Cycles`, `Input ATP`, `Output ATP`, `Total Tokens`, `Biomass (Bytes)`, `Reactive ATP`, `Autonomous ATP`, `Other ATP`, `Autonomous Share (%)`, `Tags`, `Last Activity`.
4. Deliver a concise report to the user: total cycles, input/output ATP, reactive vs autonomous share, and top tags. Keep the JSON log local.

## Notes

- Default ATP estimator: `len(str(text)) // 4` (about 4 characters per token in English/code), fully offline.
- Logs live at `<log-dir>/<slug>_metabolism.json`. Writes are atomic, project names are sanitized before touching disk, and corrupt logs are quarantined to `*.corrupt-<timestamp>` instead of being overwritten.
- Library usage (compatible with v1): `from sigma_atp import SigmaATPMonitor`; call `log_metabolism(input_text, output_text, tag=...)`, `log_reactive(...)`, `log_autonomous(...)`, `get_atp_report()`.
