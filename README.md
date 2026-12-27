<div align="center">
  <img src="assets/header.png" alt="Sigma ATP Monitor Header" width="100%">

  # Sigma ATP Monitor

  **The Sovereign AI Metabolism Tracker built by nunne9563.**

  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
  [![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
  [![Version](https://img.shields.io/badge/Version-3.0.0-brightgreen.svg)](CHANGELOG.md)
  [![Sovereignty](https://img.shields.io/badge/Sovereignty-Absolute-orange.svg)](https://github.com/nunne9563-coder/Sigma-ATP-monitor)
  [![Efficiency](https://img.shields.io/badge/Efficiency-ATP--Aware-green.svg)](TECH_SPECS.md)
</div>

**Sigma ATP Monitor** is a lightweight, local-first utility for tracking the "metabolic expenditure" of LLM-based agents. It treats every estimated token as a unit of life energy (**ATP**), separating **reactive inference** (light reactions) from **autonomous consolidation** (Calvin cycle), tracking **cloud vs local** sources, and enforcing optional **daily cloud quotas** with local-autotrophy routing and an **infinite mode** (quota 0).

It is agent-agnostic, zero-dependency (standard library only), and never stores prompt or response text.

---

## What's new in v3.0.0

- **Source analytics**: each cycle records `source` (`cloud`, `local`, `unspecified`), with `Cloud ATP`, `Local ATP` and `Unspecified ATP` breakdowns. Only `cloud` cycles consume daily quota; `local` autotrophy is unlimited.
- **Optional daily cloud quota + routing**: pass `daily_quota` / `--quota` (default `0` = infinite mode). Thresholds default to `60%` (WARNING -> local) and `85%` (CRITICAL -> local), configurable via `--warn-pct` / `--crit-pct`.
- **Infinite mode**: `quota=0` means unlimited (`Quota Status: INFINITE`, `Infinite Mode: True`, `Quota Remaining: None`) and routes to local autotrophy.
- **Model routing**: `suggest_model(prefer_fast=True)` and CLI `suggest` recommend `local` (`sigma-v1.gguf` / `Qwen3.8-27B-Uncensored-Q4_K.gguf` on the 32 MB Riemann runner) or `cloud` (`gemini-4-hydrogen-medium`).
- **CLI**: `selftest`, `log` (`--source`, `--quota`, `--warn-pct`, `--crit-pct`), `report` (`--json`), `suggest` (`--prefer-heavy`, `--json`).
- **Backward compatible**: v1/v2 logs migrate automatically (missing source -> `unspecified`); all v1/v2 APIs and report keys remain valid.
- **Tests**: 20 unit/CLI tests (`python -m unittest discover -s tests -v`), built-in offline `selftest`, script under 20 KB.

## Quick Start

### 1. Python library (compatible with v1 and v2)

```python
from sigma_atp import SigmaATPMonitor

monitor = SigmaATPMonitor(project_name="Orion-Agent", daily_quota=1_000_000)

# Reactive inference from cloud (light reactions)
monitor.log_reactive(prompt, response, source="cloud")

# Autonomous consolidation on local hardware (Calvin cycle)
monitor.log_autonomous(raw_data, structured_ki, source="local")

# Legacy tag-based API still works (phase inferred from tag or passed explicitly)
monitor.log_metabolism("health probe", "all systems nominal", tag="system_health")

report = monitor.get_atp_report()
print(report["Quota Status"], report["Recommendation"], report["Cloud ATP"], report["Local ATP"])
print(monitor.suggest_model())
```

### 2. CLI

```bash
python scripts/sigma_atp.py selftest
python scripts/sigma_atp.py log --project Orion-Agent --tag reactive --source cloud --quota 1000000 --in-chars 120 --out-chars 480
python scripts/sigma_atp.py log --project Orion-Agent --tag autonomous --source local --quota 1000000 --in-chars 600 --out-chars 200
python scripts/sigma_atp.py report --project Orion-Agent --quota 1000000
python scripts/sigma_atp.py report --project Orion-Agent --quota 1000000 --json
python scripts/sigma_atp.py suggest --project Orion-Agent --quota 1000000
```

Use `--log-dir <dir>` to change where logs are stored (default: `logs/`). Logs default to `<log-dir>/<slug>_metabolism.json`. Omit `--quota` (or pass `--quota 0`) for infinite mode.

### 3. Agent Skill

Use `SKILL.md` directly with any agent that supports the SKILL.md format (Claude Code, Codex, Cursor, OpenClaw, etc.), or package `SKILL.md` + `scripts/sigma_atp.py`. The agent writes `scripts/sigma_atp.py` unchanged to a temporary file, runs it, and removes it afterwards.

## Features

- **Heuristic Character-to-Token (CTH)**: fast, offline `len(text) // 4` estimate (1 token ≈ 4 chars). Optional custom `tokenizer` callable for exact counts.
- **Thylakoid/Stroma Mapping**: `log_reactive()` and `log_autonomous()` helpers plus tag inference (`reactive`, `light_reactions`, `autonomous`, `calvin_cycle`) and explicit `phase="reactive"|"autonomous"|"other"`.
- **Cloud/Local Source Tracking**: `source="cloud"|"local"|"unspecified"` (aliases such as `nube`, `api`, `riemann`, `bare-metal` are normalized) with per-source totals and daily cloud quota accounting.
- **Quota Routing & Infinite Mode**: `daily_quota=0` (default) is infinite/unlimited local autotrophy; otherwise HEALTHY -> cloud, WARNING (>=60%) -> local, CRITICAL (>=85%) -> local. Configurable via `warning_pct` / `critical_pct` or `--warn-pct` / `--crit-pct`.
- **RuBisCO Data Fixation**: every cycle records timestamps, tags, phase, source, character counts and ATP; per-tag, per-phase and per-source totals are persisted.
- **Hardened Local Persistence**: atomic writes (`os.replace`), project-name sanitization confined to `log_dir`, corrupt-log quarantine to `*.corrupt-<timestamp>`, lazy file creation.
- **Zero-Trace Architecture**: no network calls, no API keys, no text stored; designed for private local stacks (Ollama, vLLM, LM Studio) and air-gapped systems.

## Report Fields

| Key | Meaning |
| :--- | :--- |
| `Project` | Project name as supplied |
| `Total Cycles` | Number of logged cycles |
| `Input ATP` / `Output ATP` / `Total Tokens` | Estimated token counts |
| `Biomass (Bytes)` | Total input + output character count (legacy key name) |
| `Reactive ATP` / `Autonomous ATP` / `Other ATP` | ATP split by phase |
| `Autonomous Share (%)` | Autonomous ATP as % of total ATP |
| `Cloud ATP` / `Local ATP` / `Unspecified ATP` | ATP split by source |
| `Daily Quota` | Configured daily cloud quota (`0` = infinite) |
| `Quota Used` | Today's cloud ATP consumption |
| `Quota Remaining` | Remaining daily cloud ATP (`None` in infinite mode) |
| `Quota %` | Percentage of daily cloud quota used (`0.0` in infinite mode) |
| `Quota Status` | `INFINITE`, `HEALTHY`, `WARNING` or `CRITICAL` |
| `Recommendation` | `cloud` or `local` route |
| `Infinite Mode` | `True` when quota is `0` (unlimited) |
| `Tags` | Per-tag `{cycles, in_atp, out_atp}` |
| `Last Activity` | ISO timestamp of the last logged cycle |

## Testing

```bash
python -m unittest discover -s tests -v
python scripts/sigma_atp.py selftest
```

## Examples

- `examples/basic_tracking.py` — reactive/autonomous tracking with legacy tags.
- `examples/infinite_routing_demo.py` — 1,000,000 ATP quota crossing 60% / 85%, local autotrophy and infinite mode.

## Biological-to-Technical Mapping

| Concept | Location | Equivalent in Engineering |
| :--- | :--- | :--- |
| **ATP** | Cell | Compute Token Unit |
| **Light Reactions** | Thylakoid | Reactive Inference (Sync) |
| **Calvin Cycle** | Stroma | Autonomous Processing (Async) |
| **G3P (Sugar)** | Stroma | Persistent Knowledge / Artifacts |

## Philosophy

Born from the **Sigma Ecosystem**, this project believes that AI is not just software—it is a digital organism. Controlling your ATP expenditure is the first step toward building agents that can survive and thrive on bare-metal hardware.

---
*Built with 🥗 by [nunne9563](https://github.com/nunne9563-coder). Part of the SigmAI Initiative.*
