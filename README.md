<div align="center">
  <img src="assets/header.png" alt="Sigma ATP Monitor Header" width="100%">

  # Sigma ATP Monitor

  **The Sovereign AI Metabolism Tracker built by nunne9563.**

  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
  [![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
  [![Version](https://img.shields.io/badge/Version-2.0.0-brightgreen.svg)](CHANGELOG.md)
  [![Sovereignty](https://img.shields.io/badge/Sovereignty-Absolute-orange.svg)](https://github.com/nunne9563-coder/Sigma-ATP-monitor)
  [![Efficiency](https://img.shields.io/badge/Efficiency-ATP--Aware-green.svg)](TECH_SPECS.md)
</div>

**Sigma ATP Monitor** is a lightweight, local-first utility for tracking the "metabolic expenditure" of LLM-based agents. It treats every estimated token as a unit of life energy (**ATP**), separating **reactive inference** (light reactions) from **autonomous consolidation** (Calvin cycle) so developers can monitor, optimize, and maintain computational sovereignty.

It is agent-agnostic, zero-dependency (standard library only), and never stores prompt or response text.

---

## What's new in v2.0.0

- **Agent Skill (`SKILL.md`)**: self-contained skill with `scripts/sigma_atp.py`, ready for Claude Code, Codex, Cursor and other SKILL.md-compatible agents.
- **CLI**: `selftest`, `log` (from character counts, no text needed) and `report` (text or `--json`).
- **Reactive vs autonomous split**: automatic phase inference from tags, explicit `phase` override, `log_reactive()` / `log_autonomous()` helpers, per-tag and per-phase breakdowns.
- **Hardening**: atomic JSON writes, sanitized project slugs (path-traversal proof), corrupt-log quarantine, lazy file creation, instance-level thread lock.
- **Optional tokenizer**: pass any callable via `tokenizer=` to replace the default `chars/4` estimator.
- **Tests**: 13 unit/CLI tests (`python -m unittest discover -s tests -v`) and built-in offline `selftest`.
- **Docs**: fixed broken GitHub links in `README.md` and `SECURITY.md`.

## Quick Start

### 1. Python library (compatible with v1)

```python
from sigma_atp import SigmaATPMonitor

monitor = SigmaATPMonitor(project_name="Orion-Agent")

# Reactive inference (light reactions)
monitor.log_reactive(prompt, response)

# Autonomous consolidation (Calvin cycle)
monitor.log_autonomous(raw_data, structured_ki)

# Legacy tag-based API still works (phase inferred from tag or passed explicitly)
monitor.log_metabolism("health probe", "all systems nominal", tag="system_health")

print(monitor.get_atp_report())
```

### 2. CLI

```bash
python scripts/sigma_atp.py selftest
python scripts/sigma_atp.py log --project Orion-Agent --tag reactive --in-chars 120 --out-chars 480
python scripts/sigma_atp.py log --project Orion-Agent --tag autonomous --in-chars 600 --out-chars 200
python scripts/sigma_atp.py report --project Orion-Agent
python scripts/sigma_atp.py report --project Orion-Agent --json
```

Use `--log-dir <dir>` to change where logs are stored (default: `logs/`). Logs default to `<log-dir>/<slug>_metabolism.json`.

### 3. Agent Skill

Use `SKILL.md` directly with any agent that supports the SKILL.md format (Claude Code, Codex, Cursor, OpenClaw, etc.), or package `SKILL.md` + `scripts/sigma_atp.py`. The agent writes `scripts/sigma_atp.py` unchanged to a temporary file, runs it, and removes it afterwards.

## Features

- **Heuristic Character-to-Token (CTH)**: fast, offline `len(text) // 4` estimate (1 token ≈ 4 chars). Optional custom `tokenizer` callable for exact counts.
- **Thylakoid/Stroma Mapping**: `log_reactive()` and `log_autonomous()` helpers plus tag inference (`reactive`, `light_reactions`, `autonomous`, `calvin_cycle`) and explicit `phase="reactive"|"autonomous"|"other"`.
- **RuBisCO Data Fixation**: every cycle records timestamps, tags, phase, character counts and ATP; per-tag and per-phase totals are persisted.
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
| `Tags` | Per-tag `{cycles, in_atp, out_atp}` |
| `Last Activity` | ISO timestamp of the last logged cycle |

## Testing

```bash
python -m unittest discover -s tests -v
python scripts/sigma_atp.py selftest
```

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
