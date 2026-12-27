<div align="center">
  <img src="assets/header.jpg" alt="Sigma ATP Monitor v3.0.0 Infinite Mode banner" width="100%">

  # Sigma ATP Monitor

  **The Sovereign AI Metabolism Tracker · v3.0.0 «Infinite Mode»**

  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
  [![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
  [![Version 3.0.0](https://img.shields.io/badge/Version-3.0.0-00E5FF.svg)](CHANGELOG.md)
  [![Release v3.0.0](https://img.shields.io/badge/Release-v3.0.0-10E896.svg)](https://github.com/nunne9563-coder/Sigma-ATP-monitor/releases/tag/v3.0.0)
  [![Tests 20/20](https://img.shields.io/badge/Tests-20%2F20-10E896.svg)](tests/test_sigma_atp.py)
  [![Skill <20 KB](https://img.shields.io/badge/Skill-19%2C861%20B%20%3C%2020%20KB-9D7BFF.svg)](scripts/sigma_atp.py)
  [![Agent Skill](https://img.shields.io/badge/Agent%20Skill-SKILL.md-00E5FF.svg)](SKILL.md)
  [![Zero Dependencies](https://img.shields.io/badge/Dependencies-0%20(stdlib)-brightgreen.svg)](scripts/sigma_atp.py)
  [![Local-First](https://img.shields.io/badge/Architecture-Local--First-FFB020.svg)](SECURITY.md)
</div>

**Sigma ATP Monitor** turns every LLM call into measurable **metabolic energy (ATP)**. It separates **reactive inference** (light reactions · *Thylakoid*) from **autonomous consolidation** (Calvin cycle · *Stroma*), tracks **cloud vs local** energy sources, enforces an **optional daily cloud quota** with automatic **local-autotrophy routing**, and includes an **Infinite Mode** (`quota = 0`) with no ceiling.

It is agent-agnostic, zero-dependency (Python standard library only), fits in a single script under **20 KB**, and **never stores prompt or response text**.

> **One-line pitch:** your agent's token metabolism, measured on your machine, routed from cloud to local before the quota runs out.

## At a Glance

| | |
| :--- | :--- |
| **Current version** | `3.0.0` — Infinite Mode, quota routing, source analytics |
| **Canonical script** | [`scripts/sigma_atp.py`](scripts/sigma_atp.py) — **19,861 bytes (< 20 KB)** |
| **Runtime** | Python **3.8+**, standard library only, zero dependencies |
| **Storage** | Local JSON — only counts, timestamps, tags, phase and source; **never text** |
| **Network** | None: no telemetry, no API calls, no API keys, no subprocess |
| **Quota engine** | Daily cloud quota (default `0` = infinite) · `60%` WARNING · `85%` CRITICAL |
| **Routing** | `HEALTHY → cloud` · `WARNING / CRITICAL / INFINITE → local` |
| **Tests** | **20/20** unit & CLI tests + offline `selftest` |
| **Agent Skill** | [`SKILL.md`](SKILL.md) + `scripts/sigma_atp.py` (Claude Code, Codex, Cursor, OpenClaw, etc.) |
| **License** | MIT |

---

## Table of Contents

- [Why Sigma ATP Monitor?](#why-sigma-atp-monitor)
- [Architecture](#architecture)
- [What's New in v3.0.0 «Infinite Mode»](#whats-new-in-v300-infinite-mode)
- [Live Verification Snapshot](#live-verification-snapshot)
- [Installation](#installation)
- [Quick Start](#quick-start)
  - [1. CLI](#1-cli)
  - [2. Python library](#2-python-library)
  - [3. Agent Skill](#3-agent-skill)
- [Quota States, Sources & Phases](#quota-states-sources--phases)
- [CLI Reference](#cli-reference)
- [Python API Reference](#python-api-reference)
- [Report Fields](#report-fields)
- [Storage Schema v3 & Migration](#storage-schema-v3--migration)
- [Integration Recipes](#integration-recipes)
- [Examples](#examples)
- [Testing](#testing)
- [Security & Privacy](#security--privacy)
- [Biological-to-Technical Mapping](#biological-to-technical-mapping)
- [Roadmap (Ideas, Not Yet Shipped)](#roadmap-ideas-not-yet-shipped)
- [Resumen en español](#resumen-en-español)
- [Contributing](#contributing)
- [License & Credits](#license--credits)

---

## Why Sigma ATP Monitor?

Modern agents mix two very different workloads: **synchronous, user-triggered calls** (expensive, latency-sensitive, usually paid cloud tokens) and **background autonomous work** (indexing, consolidation, self-correction, usually cheap or local). Most trackers flatten both into one opaque bill.

| Problem | Sigma ATP Monitor answer |
| :--- | :--- |
| Token spend is invisible until the invoice arrives | Every cycle is metered locally as **ATP** (`len(text) // 4` or any custom tokenizer), zero cloud dependency |
| Reactive prompts and background autonomy look the same | **Phase split**: `reactive` (Thylakoid) vs `autonomous` (Calvin cycle) vs `other`, plus **Autonomous Share (%)** |
| Cloud quotas run out mid-session | **Daily cloud quota** with configurable thresholds (`60%` WARNING, `85%` CRITICAL) and automatic **local route** |
| What happens once the ceiling is reached? | **Infinite Mode** (`quota = 0`): unlimited tracking, `Quota Status: INFINITE`, local-first routing |
| Prompts leak into observability logs | **Zero-trace storage**: lengths, counts, timestamps, tag, phase and source only — **never prompt or response text** |
| Local (bare-metal) inference is invisible or mixed with cloud | **Source accounting**: `cloud`, `local` and `unspecified` buckets; only `cloud` cycles count toward the daily quota |

Sigma ATP Monitor is **descriptive first** (measure truthfully) and **advisory second** (`suggest_model()` recommends the route; your orchestrator decides).

---

## Architecture

<div align="center">
  <img src="assets/architecture.svg" alt="Sigma ATP Monitor v3.0.0 architecture" width="100%">
</div>

**Data flow (5 stages):**

1. **LLM agent cycles** — synchronous calls (`reactive`, Thylakoid) and background jobs (`autonomous`, Calvin cycle) enter the meter.
2. **ATP meter** — converts characters to ATP (`chars // 4` or a custom callable) and records metadata only (tag, phase, source, counts).
3. **Source & quota engine** — classifies each cycle as `cloud` / `local` / `unspecified`, sums **today's cloud ATP**, compares against the daily quota and selects the route.
4. **Local storage** — atomic JSON at `<log-dir>/<slug>_metabolism.json` with `history[]` and aggregated `totals` (`by_tag`, `by_phase`, `by_source`).
5. **Model router** — `suggest_model()` recommends `cloud` (`gemini-4-hydrogen-medium`) or `local` (`sigma-v1.gguf` / heavy `Qwen3.8-27B-Uncensored-Q4_K.gguf` on a 32 MB Riemann runner).

```mermaid
flowchart LR
    Q["daily_quota"] -->|"0"| INF["INFINITE - route: LOCAL"]
    Q -->|"positive"| U["Cloud ATP today / quota"]
    U -->|"below 60%"| H["HEALTHY - route: CLOUD"]
    U -->|"60% to under 85%"| W["WARNING - route: LOCAL"]
    U -->|"85% or more"| C["CRITICAL - route: LOCAL"]
    H --> HCM["gemini-4-hydrogen-medium"]
    W --> L["sigma-v1.gguf - 32 MB Riemann"]
    C --> L
    INF --> L
```

> Only cycles with `source = cloud` **and** today's local date (`YYYY-MM-DD`) consume the daily quota. Local autotrophy never consumes cloud quota — even in a non-infinite quota plan.

---

## What's New in v3.0.0 «Infinite Mode»

- **Cloud / local source tracking** — `classify_source()`, per-cycle `source="cloud|local|unspecified"`, `by_source` totals, and report keys `Cloud ATP`, `Local ATP`, `Unspecified ATP`.
- **Optional daily cloud quota and routing** — `compute_quota()`, `get_quota_status()`, `daily_quota=` (default `0` = infinite mode), configurable `warning_pct=60.0` / `critical_pct=85.0`.
- **Infinite Mode** — `quota = 0` means no ceiling: `Quota Status: INFINITE` (`∞`), `Quota Remaining: None`, `Infinite Mode: True`, route `LOCAL`.
- **Model routing** — `suggest_model(prefer_fast=True)` and CLI `suggest`: local `sigma-v1.gguf` (or `Qwen3.8-27B-Uncensored-Q4_K.gguf` / `--prefer-heavy`), runner `scripts/sigma_gguf_riemann_runner.py`, `ram_budget_mb: 32`; cloud `gemini-4-hydrogen-medium`.
- **CLI upgrades** — `--quota`, `--warn-pct`, `--crit-pct`, `log --source {cloud,local,unspecified}`, and new `suggest [--prefer-heavy] [--json]`.
- **Report additions** — `Daily Quota`, `Quota Used`, `Quota Remaining`, `Quota %`, `Quota Status`, `Recommendation`, `Infinite Mode`.
- **Docs, SVG architecture, recipes and examples** — this README, `assets/architecture.svg`, `examples/infinite_routing_demo.py`, `examples/auto_routing_example.py`, updated `SKILL.md`, `TECH_SPECS.md`, `SECURITY.md`, `CHANGELOG.md`.
- **Tests** — **20/20** passing (+7 new tests covering source classification, quota thresholds, infinite mode, custom thresholds/validation, v2 log migration and CLI quota/source/suggest).
- **Zero breaking changes from v2.0.0** — v1/v2 logs migrate transparently; missing `source` becomes `unspecified`; all previous report keys and APIs remain valid. Script still **19,861 bytes (< 20 KB)**.

Full history: [`CHANGELOG.md`](CHANGELOG.md).

---

## Live Verification Snapshot

Measured on 2026-12-26 (local) / 2026-12-27 UTC while releasing v3.0.0:

| Check | Result |
| :--- | :--- |
| Script size | **19,861 bytes** (< 20 KB limit) |
| Offline selftest | `SELFTEST OK` (script + root shim) |
| Test suite | **Ran 20 tests in 1.548s — OK** |
| Quota 1,000,000 ATP path | `0% HEALTHY/cloud` → `60% WARNING/local` → `85% CRITICAL/local` |
| Local autotrophy isolation | `+400,000 ATP local` → quota stayed **850,000 / 85.0%** (Cloud 850,000 · Local 400,000) |
| Infinite Mode (`quota=0`) | **3,500,000 ATP** (2,000,000 cloud + 1,500,000 local) · `INFINITE` · Remaining `None` · share `42.9%` |
| Local Bare-Metal Riemann | `sigma-lite-v1.gguf` · qwen2 · 338 tensors · Q4_K · 1.544B → **31.92 MB RAM**, **MAE 0.000529**, **1604.6 ms**, no Ollama / llama.cpp |

```text
=== Scenario 1 · daily_quota = 1,000,000 ATP ===
[initial (0%)]                       HEALTHY  | pct=0.0%  | used=0     | rem=1000000 | route=cloud | gemini-4-hydrogen-medium
[cloud reactive +600,000 ATP (60%)]  WARNING  | pct=60.0% | used=600000| rem=400000  | route=local | sigma-v1.gguf (32 MB)
[cloud reactive +250,000 ATP (85%)]  CRITICAL | pct=85.0% | used=850000| rem=150000  | route=local | sigma-v1.gguf (32 MB)
[local autonomous +400,000 ATP]      CRITICAL | pct=85.0% | used=850000| rem=150000  | route=local | sigma-v1.gguf (32 MB)

Sigma ATP Monitor v3.0.0 - SovereignQuotaV3
Cycles: 3 | Input ATP: 625000 | Output ATP: 625000 | Total Tokens (ATP): 1250000
Reactive ATP: 850000 | Autonomous ATP: 400000 | Other ATP: 0 | Autonomous share: 32.0%
Cloud ATP: 850000 | Local ATP: 400000 | Unspecified ATP: 0
Quota: CRITICAL | Used today: 850000 / 1000000 (85.0%) | Remaining: 150000 | Route: LOCAL | Infinite: False
```

```text
[OK] sigma-lite-v1.gguf | qwen2 | 338 tens | Q4_K (blk.0.attn_q.weight) | MAE=0.000529 | RAM=31.92 MB | 1604.6 ms
ollama_required: false | llama_cpp_required: false
```

---

## Installation

No package manager, no virtualenv, no dependencies. Either clone or drop the single file into your project.

```bash
git clone https://github.com/nunne9563-coder/Sigma-ATP-monitor.git
cd Sigma-ATP-monitor
python scripts/sigma_atp.py selftest
```

**As an Agent Skill:** copy [`SKILL.md`](SKILL.md) and [`scripts/sigma_atp.py`](scripts/sigma_atp.py) unchanged into your skill directory (or let the agent write the script to a temporary file, run it and remove it). Works with SKILL.md-compatible agents such as Claude Code, Codex, Cursor and OpenClaw.

**As a library:** place `scripts/sigma_atp.py` anywhere on your `PYTHONPATH` (or use the root shim `sigma_atp.py` inside the repo).

---

## Quick Start

### 1. CLI

```bash
# Offline integrity check
python scripts/sigma_atp.py selftest

# Log a cloud reactive cycle (characters only — never pass prompt text)
python scripts/sigma_atp.py log --project Orion-Agent --tag reactive --source cloud \
  --quota 1000000 --in-chars 1200 --out-chars 2400

# Log a local autonomous cycle (never consumes cloud quota)
python scripts/sigma_atp.py log --project Orion-Agent --tag autonomous --source local \
  --quota 1000000 --in-chars 4000 --out-chars 1600

# Read the report (human-readable or JSON)
python scripts/sigma_atp.py report --project Orion-Agent --quota 1000000
python scripts/sigma_atp.py report --project Orion-Agent --quota 1000000 --json

# Ask where the next call should run (after the two logs above: 2,300 ATP = 0.23%)
python scripts/sigma_atp.py suggest --project Orion-Agent --quota 1000000
# → Route: CLOUD | Model: gemini-4-hydrogen-medium | Cloud quota healthy (0.23% used)
# Once cloud usage crosses 60% / 85%, suggest switches to LOCAL sigma-v1.gguf

# Infinite mode: omit --quota (or pass --quota 0)
python scripts/sigma_atp.py report --project Orion-Agent
# → Quota: INFINITE | Used today: ... / unlimited (0.0%) | Remaining: unlimited | Route: LOCAL | Infinite: True
```

Sample text report:

```text
Sigma ATP Monitor v3.0.0 - SovereignQuotaV3
Cycles: 3 | Input ATP: 625000 | Output ATP: 625000 | Total Tokens (ATP): 1250000
Reactive ATP: 850000 | Autonomous ATP: 400000 | Other ATP: 0 | Autonomous share: 32.0%
Cloud ATP: 850000 | Local ATP: 400000 | Unspecified ATP: 0
Quota: CRITICAL | Used today: 850000 / 1000000 (85.0%) | Remaining: 150000 | Route: LOCAL | Infinite: False
Biomass (chars): 5000000 | Last activity: 2026-12-26T23:34:26.112562
Tags: autonomous=400000 ATP/1c, reactive=850000 ATP/2c
```

### 2. Python library

```python
from sigma_atp import SigmaATPMonitor, compute_quota, classify_source

monitor = SigmaATPMonitor(
    project_name="Orion-Agent",
    log_dir="atp_logs",          # local directory; created lazily on first write
    daily_quota=1_000_000,       # 0 = Infinite Mode (unlimited, local-first)
    warning_pct=60.0,            # WARNING threshold -> local route
    critical_pct=85.0,           # CRITICAL threshold -> local route
)

# Reactive inference (Thylakoid) on cloud
monitor.log_reactive(prompt, response, source="cloud")

# Autonomous consolidation (Calvin cycle) on local bare-metal
monitor.log_autonomous(raw_data, structured_ki, source="local")

# Legacy tag-based API still works (phase inferred from tag or passed explicitly)
monitor.log_metabolism("health probe", "all systems nominal", tag="system_health")

# Pre-counted characters (no text needed; default chars/4 estimator only)
monitor.log_counts(in_chars=4000, out_chars=1000, tag="reactive", source="local")

report = monitor.get_atp_report()
quota = monitor.get_quota_status()
suggestion = monitor.suggest_model()

print(report["Quota Status"], report["Quota %"], report["Cloud ATP"], report["Local ATP"])
print(quota["status"], quota["recommendation"], quota["remaining_tokens"])
print(suggestion["source"], suggestion["model"], suggestion["reason"])

# Optional: exact tokenizer instead of chars // 4
exact = SigmaATPMonitor("ExactProj", tokenizer=lambda s: max(1, len(str(s)) // 3))
exact.log_reactive(prompt, response, source="cloud")
```

### 3. Agent Skill

Hand [`SKILL.md`](SKILL.md) + [`scripts/sigma_atp.py`](scripts/sigma_atp.py) to a SKILL.md-compatible agent. Typical agent instructions:

- Run `python sigma_atp.py selftest` before first use.
- After every LLM call, log **only character counts** with `--phase`/`--tag` and `--source cloud|local`.
- Before each new call, read `report`/`suggest` (or call `suggest_model()`) and route to local when `Recommendation == "local"` or quota status is `WARNING`/`CRITICAL`/`INFINITE`.
- Keep the JSON log local; report only totals, share and route to the user.

---

## Quota States, Sources & Phases

### Quota states (`compute_quota` / `get_quota_status`)

| State | Condition | Route | Suggested model | `Quota Remaining` | `Infinite Mode` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `INFINITE` `∞` | `daily_quota == 0` | `LOCAL` | `sigma-v1.gguf` (32 MB) | `None` (unlimited) | `True` |
| `HEALTHY` `🟢` | `pct < warning_pct` (default `60%`) | `CLOUD` | `gemini-4-hydrogen-medium` | `quota - used` | `False` |
| `WARNING` `🟡` | `warning_pct <= pct < critical_pct` (`60.00%–84.99%`) | `LOCAL` | `sigma-v1.gguf` (32 MB) | `max(0, quota - used)` | `False` |
| `CRITICAL` `🔴` | `pct >= critical_pct` (default `85%`) | `LOCAL` | `sigma-v1.gguf` (32 MB) | `max(0, quota - used)` | `False` |

- `pct = used * 100.0 / daily_quota`, where `used` is the sum of `in_atp + out_atp` for **today's** (`YYYY-MM-DD` local date) cycles with `source == "cloud"`. `pct_used` is reported rounded to 2 decimals; threshold comparisons use the exact value.
- `daily_quota` must be a non-negative integer (booleans and negative values raise `ValueError`). Thresholds must satisfy `0 <= warning_pct < critical_pct <= 100`; invalid values raise `ValueError` (CLI exits non-zero).
- In Infinite Mode (`quota = 0`), today's cloud ATP is still shown in `Quota Used` / `Quota %` stays `0.0` and the route is always `LOCAL`.

### Sources (`classify_source`)

| Source | Accepted aliases | Consumes cloud quota? | Meaning |
| :--- | :--- | :--- | :--- |
| `cloud` | `nube`, `api` | **Yes** (today's cycles only) | Heterotrophy: external API / paid credits |
| `local` | `riemann`, `bare-metal` | **Never** | Autotrophy: local hardware / bare-metal Riemann |
| `unspecified` | `None`, `""` (default) | No | Legacy/unknown; v1/v2 logs migrate here |

### Phases (`classify_phase`)

| Phase | Inferred tags | Explicit `phase=` aliases | Meaning |
| :--- | :--- | :--- | :--- |
| `reactive` | `reactive`, `light_reactions`, `light-reactions`, `light`, `sync`, `inference`, `chat`, `interactive`, `reactivo` | `light_reactions`, `light-reactions`, `sync` | Synchronous, user-triggered inference (Thylakoid / light reactions) |
| `autonomous` | `autonomous`, `calvin_cycle`, `calvin-cycle`, `calvin`, `async`, `consolidation`, `background`, `indexing`, `autonomo`, `autónomo` | `calvin_cycle`, `calvin-cycle`, `async`, `consolidation` | Background consolidation, indexing, memory synthesis (Stroma / Calvin cycle) |
| `other` | Any other tag | `other` | Uncategorized cycles (e.g. `system_health`, `security_audit`) |

---

## CLI Reference

`log`, `report` and `suggest` accept: `--project <slug>` (default `SigmaProject`), `--log-dir <dir>` (default `logs`), `--quota <int>` (default `0` = infinite), `--warn-pct <float>` (default `60.0`), `--crit-pct <float>` (default `85.0`). `selftest` takes no flags.

| Command | Flags | Purpose |
| :--- | :--- | :--- |
| `selftest` | — | Run offline self-test in a temporary directory (`SELFTEST OK`) |
| `log` | `--tag <tag>` (default `general`), `--phase reactive\|autonomous\|other`, `--source cloud\|local\|unspecified` (default `unspecified`), `--in-chars <int>` *(required)*, `--out-chars <int>` *(required)*, `--json` | Log one cycle from character counts (never prompt text) |
| `report` | `--json` | Print human-readable report or structured JSON |
| `suggest` | `--prefer-heavy`, `--json` | Recommend route/model from current quota (`Route: ... | Model: ... | reason`) |

Notes:
- `log_counts()` / CLI `log` requires the default `chars // 4` estimator (no custom tokenizer).
- `--prefer-heavy` selects `Qwen3.8-27B-Uncensored-Q4_K.gguf` instead of `sigma-v1.gguf` when routing local.
- Exit code is non-zero on invalid counts, invalid source/phase/thresholds, or bad arguments.

---

## Python API Reference

### Class `SigmaATPMonitor`

```python
SigmaATPMonitor(project_name="SigmaProject", log_dir="logs", tokenizer=None,
                daily_quota=0, warning_pct=60.0, critical_pct=85.0)
```

| Member | Signature | Returns / Notes |
| :--- | :--- | :--- |
| `log_metabolism` | `(input_text, output_text, tag="general", phase=None, source=None)` | Cycle dict (`timestamp`, `tag`, `phase`, `source`, `in_chars`, `out_chars`, `in_atp`, `out_atp`) |
| `log_reactive` | `(input_text, output_text, tag="reactive", source=None)` | Same, with `phase="reactive"` |
| `log_autonomous` | `(input_text, output_text, tag="autonomous", source=None)` | Same, with `phase="autonomous"` |
| `log_counts` | `(in_chars, out_chars, tag="general", phase=None, source=None)` | Same, from pre-counted character lengths (default tokenizer only) |
| `get_history` | `()` | Copy of recorded cycle history |
| `get_quota_status` | `(daily_quota=None)` | Quota dict: `status`, `emoji`, `used_tokens`, `remaining_tokens`, `daily_quota`, `pct_used`, `recommendation`, `infinite_mode` |
| `get_atp_report` | `()` | Full report dict (22 fields, see below) |
| `suggest_model` | `(prefer_fast=True)` | Route dict: `source`, `model`, `reason`, `quota_status` (+ `runner`, `ram_budget_mb` for local) |

### Module functions

| Function | Purpose |
| :--- | :--- |
| `classify_phase(tag="general", phase=None)` | Return `reactive`, `autonomous` or `other` |
| `classify_source(source=None)` | Return `cloud`, `local` or `unspecified` (accepts aliases) |
| `estimate_tokens(text, tokenizer=None)` | Default `len(str(text)) // 4` or custom callable (non-negative int) |
| `compute_quota(history, daily_quota=0, warning_pct=60.0, critical_pct=85.0, today=None)` | Pure quota computation over a history list |
| `safe_slug(project_name)` | Filesystem-safe slug (no separators, traversal or Windows device names) |
| `format_report(report)` | Compact human-readable text report |
| `run_selftest()` | Offline self-test (returns `True`) |

`suggest_model()` shapes:

```json
{
  "source": "local",
  "model": "sigma-v1.gguf",
  "runner": "scripts/sigma_gguf_riemann_runner.py",
  "ram_budget_mb": 32,
  "reason": "Cloud quota at 85.0% - local Bare-Metal Riemann activated",
  "quota_status": {
    "status": "CRITICAL", "emoji": "🔴", "used_tokens": 850000,
    "remaining_tokens": 150000, "daily_quota": 1000000,
    "pct_used": 85.0, "recommendation": "local", "infinite_mode": false
  }
}
```

```json
{
  "source": "cloud",
  "model": "gemini-4-hydrogen-medium",
  "reason": "Cloud quota healthy (25.0% used)",
  "quota_status": {
    "status": "HEALTHY", "emoji": "🟢", "used_tokens": 250000,
    "remaining_tokens": 750000, "daily_quota": 1000000,
    "pct_used": 25.0, "recommendation": "cloud", "infinite_mode": false
  }
}
```

---

## Report Fields

| Key | Type | Meaning |
| :--- | :--- | :--- |
| `Project` | `str` | Project name as supplied |
| `Total Cycles` | `int` | Number of logged cycles |
| `Input ATP` / `Output ATP` | `int` | Estimated input / output token counts |
| `Total Tokens` | `int` | `Input ATP + Output ATP` |
| `Biomass (Bytes)` | `int` | Total input + output character count (legacy key name) |
| `Reactive ATP` / `Autonomous ATP` / `Other ATP` | `int` | ATP split by phase |
| `Autonomous Share (%)` | `float` | Autonomous ATP as % of total ATP, 1 decimal (0.0 when empty) |
| `Cloud ATP` / `Local ATP` / `Unspecified ATP` | `int` | ATP split by source |
| `Daily Quota` | `int` | Configured daily cloud quota (`0` = infinite) |
| `Quota Used` | `int` | Today's cloud ATP consumption |
| `Quota Remaining` | `int \| null` | Remaining daily cloud ATP (`null` in Infinite Mode) |
| `Quota %` | `float` | Percentage of daily cloud quota used (`0.0` in Infinite Mode) |
| `Quota Status` | `str` | `INFINITE`, `HEALTHY`, `WARNING` or `CRITICAL` |
| `Recommendation` | `str` | `cloud` or `local` |
| `Infinite Mode` | `bool` | `True` when `daily_quota == 0` |
| `Tags` | `dict` | Per-tag `{cycles, in_atp, out_atp}` |
| `Last Activity` | `str \| null` | ISO timestamp of the last logged cycle (`null` when empty) |

---

## Storage Schema v3 & Migration

Logs live at `<log-dir>/<project-slug>_metabolism.json`. Writes are atomic (`tempfile` + `fsync` + `os.replace`), project names are sanitized and confined inside `log_dir`, and unreadable logs are quarantined to `*.corrupt-<timestamp>` instead of being overwritten.

```json
{
  "history": [
    {
      "timestamp": "2026-12-26T23:34:26.112562",
      "tag": "reactive",
      "phase": "reactive",
      "source": "cloud",
      "in_chars": 1200,
      "out_chars": 480,
      "in_atp": 300,
      "out_atp": 120
    }
  ],
  "totals": {
    "in_chars": 1200,
    "out_chars": 480,
    "cycles": 1,
    "in_atp": 300,
    "out_atp": 120,
    "by_tag": {"reactive": {"cycles": 1, "in_atp": 300, "out_atp": 120}},
    "by_phase": {
      "reactive": {"cycles": 1, "in_atp": 300, "out_atp": 120},
      "autonomous": {"cycles": 0, "in_atp": 0, "out_atp": 0},
      "other": {"cycles": 0, "in_atp": 0, "out_atp": 0}
    },
    "by_source": {
      "cloud": {"cycles": 1, "in_atp": 300, "out_atp": 120},
      "local": {"cycles": 0, "in_atp": 0, "out_atp": 0},
      "unspecified": {"cycles": 0, "in_atp": 0, "out_atp": 0}
    }
  }
}
```

| Log version | Migration on read/save |
| :--- | :--- |
| **v1** (no `in_atp`, `out_atp`, `by_tag`, `by_phase`) | Totals, phases, tags and sources are derived from `history`; missing `source` → `unspecified` |
| **v2** (no `by_source`, no `source` per cycle) | `by_source` is reconstructed from `history`; missing `source` → `unspecified` |
| **v3** (current) | Validated strictly: non-negative ints, valid phase/source, buckets checked |

- **Lazy creation:** reading a report on a new project never creates files; the log file is created on the first logged cycle.
- **Thread safety:** instance-level `threading.Lock` serializes load-modify-save within a process (single writer per file across processes assumed).
- **Never stored:** prompt text, response text, API keys, model outputs, user identifiers.

---

## Integration Recipes

### 1. Route every call through `suggest_model()`

```python
from sigma_atp import SigmaATPMonitor

monitor = SigmaATPMonitor("Orion-Agent", log_dir="atp_logs", daily_quota=1_000_000)

def run_task(prompt, cloud_llm, local_llm):
    route = monitor.suggest_model()
    llm = local_llm if route["source"] == "local" else cloud_llm
    response = llm.generate(prompt)
    monitor.log_reactive(prompt, response, source=route["source"])
    return response, route
```

### 2. Background consolidation stays local (never consumes cloud quota)

```python
def consolidate(raw_batch, structured_ki, monitor, local_llm):
    summary = local_llm.summarize(raw_batch, structured_ki)
    monitor.log_autonomous(raw_batch, summary, source="local")
    return summary
```

### 3. Hard quota guard before expensive calls

```python
def guard(monitor):
    status = monitor.get_quota_status()
    if status["status"] in ("WARNING", "CRITICAL", "INFINITE"):
        return "local"
    return "cloud"
```

---

## Examples

| Example | Run | Demonstrates |
| :--- | :--- | :--- |
| [`examples/basic_tracking.py`](examples/basic_tracking.py) | `python examples/basic_tracking.py` | Legacy-friendly reactive/autonomous tracking with tag inference |
| [`examples/infinite_routing_demo.py`](examples/infinite_routing_demo.py) | `python examples/infinite_routing_demo.py` | 1,000,000 ATP quota crossing 60%/85%, local isolation and Infinite Mode |
| [`examples/auto_routing_example.py`](examples/auto_routing_example.py) | `python examples/auto_routing_example.py` | Router-driven source selection: cloud until 60%, local afterwards |

Real output of `examples/auto_routing_example.py` (quota 400,000 ATP):

```text
interactive-1      | before=HEALTHY   0.0% | route=CLOUD | model=gemini-4-hydrogen-medium | +  70000 ATP | after=HEALTHY  17.5% (70000/400000)
interactive-2      | before=HEALTHY  17.5% | route=CLOUD | model=gemini-4-hydrogen-medium | +  70000 ATP | after=HEALTHY  35.0% (140000/400000)
interactive-3      | before=HEALTHY  35.0% | route=CLOUD | model=gemini-4-hydrogen-medium | +  70000 ATP | after=HEALTHY  52.5% (210000/400000)
interactive-4      | before=HEALTHY  52.5% | route=CLOUD | model=gemini-4-hydrogen-medium | +  70000 ATP | after=WARNING  70.0% (280000/400000)
background-index-1 | before=WARNING  70.0% | route=LOCAL | model=sigma-v1.gguf            | + 200000 ATP | after=WARNING  70.0% (280000/400000)
background-index-2 | before=WARNING  70.0% | route=LOCAL | model=sigma-v1.gguf            | + 200000 ATP | after=WARNING  70.0% (280000/400000)

TOTAL: 680000 ATP | Cloud 280000 | Local 400000 | Quota WARNING (70.0%) | Route LOCAL
```

---

## Testing

```bash
python -m unittest discover -s tests -v   # 20 unit & CLI tests
python scripts/sigma_atp.py selftest       # offline self-test (SELFTEST OK)
```

Coverage highlights:
- Legacy compatibility (original README example, v1 and v2 log migration, root shim).
- Phase classification and per-phase/per-tag breakdowns; custom tokenizer; lazy file creation.
- Source classification, quota thresholds (`60%`/`85%` and custom), Infinite Mode, validation errors.
- Report formatting, storage safety (slug/path confinement), corrupt-log quarantine, CLI end-to-end (`log`, `report`, `suggest`, invalid inputs).

---

## Security & Privacy

- **Zero network:** no HTTP, no telemetry, no API keys, no subprocess calls.
- **Zero text persistence:** only timestamps, tags, phases, sources, character counts and ATP estimates.
- **Path safety:** project names are sanitized to safe slugs and confined inside `log_dir` via `os.path.commonpath`.
- **Input validation:** non-negative integers only; invalid phase/source/thresholds fail fast with `ValueError`.
- **Crash-safe writes:** temp file + `fsync` + atomic `os.replace`; corrupt logs quarantined with a `RuntimeWarning`.
- **Minimal attack surface:** standard library only (`argparse`, `json`, `os`, `re`, `sys`, `tempfile`, `threading`, `warnings`, `datetime`).

See [`SECURITY.md`](SECURITY.md) for the full policy.

---

## Biological-to-Technical Mapping

| Biology | Location | Engineering equivalent |
| :--- | :--- | :--- |
| **ATP** | Cell | Compute Token Unit (estimated tokens) |
| **Light reactions** | Thylakoid | Reactive inference (synchronous, user-triggered) |
| **Calvin cycle** | Stroma | Autonomous processing (background consolidation) |
| **G3P (sugar)** | Stroma | Persistent knowledge / structured artifacts |
| **RuBisCO fixation** | Chloroplast | Atomic local JSON persistence (`_metabolism.json`) |
| **Autotrophy vs heterotrophy** | Energy source | Local bare-metal compute vs paid cloud API credits |
| **Infinite Mode** | Unbounded sunlight | `daily_quota = 0`: unlimited tracking, local-first routing |

---

## Roadmap (Ideas, Not Yet Shipped)

- Per-model ATP weights or cost coefficients (e.g. different multipliers per model family).
- Rolling multi-day window and daily rollover summaries.
- Optional Prometheus / OpenTelemetry exporter (strictly opt-in, still zero text).
- Provider adapter snippets (OpenAI-compatible, Gemini, Ollama, vLLM).

*None of these are implemented in v3.0.0; they are candidate directions only.*

---

## Resumen en español

- **Qué es:** contador local-first de «energía metabólica» (ATP) para agentes LLM; mide tokens estimados sin guardar jamás el texto de prompts ni respuestas.
- **Fases:** separa inferencia `reactive` (tilacoide) de consolidación `autonomous` (ciclo de Calvin) y calcula el *share* autónomo.
- **Fuentes y cuota:** registra `cloud` / `local` / `unspecified`; solo el consumo `cloud` de hoy gasta la cuota diaria opcional (`--quota`, por defecto `0` = **Modo Infinito** sin techo).
- **Ruteo automático:** `HEALTHY` (<60%) → nube (`gemini-4-hydrogen-medium`); `WARNING` (≥60%), `CRITICAL` (≥85%) o `INFINITE` → local (`sigma-v1.gguf`, presupuesto 32 MB Riemann).
- **Verificado en vivo:** 60% WARNING → 85% CRITICAL → +400.000 ATP locales sin tocar cuota; Modo Infinito con 3.500.000 ATP; script **19.861 B (< 20 KB)**, **20/20 tests OK**, sin dependencias externas.
- **Skill de agente:** [`SKILL.md`](SKILL.md) + `scripts/sigma_atp.py` listos para Claude Code, Codex, Cursor y agentes compatibles.

---

## Contributing

Issues and pull requests are welcome on [GitHub](https://github.com/nunne9563-coder/Sigma-ATP-monitor). Keep the project **zero-dependency**, preserve `scripts/sigma_atp.py` below **20 KB**, never store prompt text, update `CHANGELOG.md` and keep `python -m unittest discover -s tests -v` green (20/20).

For security disclosures, follow [`SECURITY.md`](SECURITY.md) instead of opening a public issue.

---

## License & Credits

MIT License — see [`LICENSE`](LICENSE).

Built with 🥗 by [nunne9563](https://github.com/nunne9563-coder). Part of the **SigmAI Initiative** · 432 Hz · Zero Amnesia.
