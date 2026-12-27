# Sigma ATP Monitor: Technical Specifications (v3.0.0)

## 1. Computational Metabolism Framework

The Sigma ATP Monitor treats LLM inference as a metabolic process. For developers, this translates to the management of **Token Throughput** and **Compute Cost**.

### 1.1 Reactive Inference (Light Reactions)
- **Definition**: Real-time, synchronous LLM calls triggered by user interaction (prompts).
- **Technical Scope**: Interactive chat UI, live RAG retrieval, real-time command execution.
- **ATP Priority**: High (low latency over energy efficiency).
- **API**: `log_reactive(input_text, output_text, tag="reactive", source=None)` or `log_metabolism(..., tag="reactive")`.

### 1.2 Autonomous Consolidation (The Calvin Cycle)
- **Definition**: Asynchronous, background processing independent of user activity.
- **Technical Scope**: Database indexing, Knowledge Item (KI) synthesis, self-correction logs, mass-data validation.
- **ATP Priority**: Optimized (high-density data fixation/serialization).
- **API**: `log_autonomous(input_text, output_text, tag="autonomous", source=None)` or `log_metabolism(..., tag="autonomous")`.

### 1.3 Phase Classification
- `phase` argument (optional): `reactive`, `autonomous` or `other` (aliases such as `light_reactions`, `calvin_cycle`, `sync`, `async` are normalized).
- Without an explicit phase, recognized tags map to reactive/autonomous; all other tags fall under `other`.
- Legacy calls without `phase` remain valid and are classified on read during legacy log migration.

### 1.4 Source Classification and Quota Routing
- `source` argument (optional): `cloud`, `local` or `unspecified` (default `unspecified`; aliases: `nube`, `api` -> `cloud`; `riemann`, `bare-metal` -> `local`).
- Only cycles with `source == "cloud"` logged today (`YYYY-MM-DD` local date) consume the daily cloud quota. `local` autotrophy never consumes cloud quota.
- `compute_quota(history, daily_quota=0, warning_pct=60.0, critical_pct=85.0, today=None)` returns:
  - `status`, `emoji`, `used_tokens`, `remaining_tokens`, `daily_quota`, `pct_used`, `recommendation`, `infinite_mode`.
- States:
  - `daily_quota == 0` -> `INFINITE` (emoji `∞`, `remaining_tokens=None`, `pct_used=0.0`, `recommendation="local"`, `infinite_mode=True`).
  - `pct >= critical_pct` (default 85%) -> `CRITICAL` (`🔴`, route `local`).
  - `pct >= warning_pct` (default 60%) -> `WARNING` (`🟡`, route `local`).
  - otherwise -> `HEALTHY` (`🟢`, route `cloud`).
- Thresholds must satisfy `0 <= warning_pct < critical_pct <= 100`; invalid values raise `ValueError`.
- `suggest_model(prefer_fast=True)`: on `local` route returns `sigma-v1.gguf` (`prefer_fast=False` -> `Qwen3.8-27B-Uncensored-Q4_K.gguf`), runner `scripts/sigma_gguf_riemann_runner.py`, `ram_budget_mb=32`; on `cloud` route returns `gemini-4-hydrogen-medium`.

## 2. ATP Heuristic Logic

To maintain zero-latency and 100% local operation, the default monitor uses a **Character-to-Token Heuristic (CTH)**.

- **Formula**: `ATP_estimate = len(str(text)) // 4`
- **Rationale**: Common tokenizers (Tiktoken/Llama tokenizers) average ~4 characters per sub-word unit in English/code.
- **Implementation**: Pure Python linear complexity `O(n)`, standard library only.
- **Optional exact counting**: pass a callable to `SigmaATPMonitor(..., tokenizer=fn)`; the callable receives the string and must return a non-negative integer. `log_counts()` is disabled when a custom tokenizer is configured because pre-counted characters cannot be tokenized exactly.

## 3. Data Fixation (The RuBisCO Engine)

In biology, RuBisCO fixes CO2. Here it refers to **Structured Output Persistence**:

- **Input Raw**: Unstructured text/context (only its character length is kept).
- **Process**: LLM reasoning + output parsing.
- **Fixation**: Local JSON storage at `<log-dir>/<project-slug>_metabolism.json`.
- **Privacy**: prompt and response text are never written; only lengths, ATP estimates, timestamps, tag, phase and source.
- **Stability**: atomic write (temp file + `fsync` + `os.replace`), so a crash never leaves a half-written log.

### Storage schema (v3.0)

```json
{
  "history": [
    {
      "timestamp": "2026-12-26T23:30:00.123456",
      "tag": "reactive",
      "phase": "reactive",
      "source": "cloud",
      "in_chars": 120,
      "out_chars": 480,
      "in_atp": 30,
      "out_atp": 120
    }
  ],
  "totals": {
    "in_chars": 120,
    "out_chars": 480,
    "cycles": 1,
    "in_atp": 30,
    "out_atp": 120,
    "by_tag": {"reactive": {"cycles": 1, "in_atp": 30, "out_atp": 120}},
    "by_phase": {
      "reactive": {"cycles": 1, "in_atp": 30, "out_atp": 120},
      "autonomous": {"cycles": 0, "in_atp": 0, "out_atp": 0},
      "other": {"cycles": 0, "in_atp": 0, "out_atp": 0}
    },
    "by_source": {
      "cloud": {"cycles": 1, "in_atp": 30, "out_atp": 120},
      "local": {"cycles": 0, "in_atp": 0, "out_atp": 0},
      "unspecified": {"cycles": 0, "in_atp": 0, "out_atp": 0}
    }
  }
}
```

Migration:
- **v1 logs** (no `in_atp`, `out_atp`, `by_tag`, `by_phase`): totals and buckets are derived from `history` on read/save; missing `source` -> `unspecified`.
- **v2 logs** (no `by_source`): `by_source` is reconstructed from `history` (missing `source` -> `unspecified`).

## 4. Hardening and Safety

- **Path safety**: `safe_slug()` strips path separators, traversal sequences and Windows reserved device names; constructor verifies `os.path.commonpath` stays inside `log_dir`.
- **Input validation**: non-negative integer checks reject booleans and negatives; invalid `source`/`phase`/thresholds raise `ValueError` (CLI exits non-zero via `parser.error`).
- **Corruption recovery**: unreadable JSON or invalid schema is moved to `<log>.corrupt-<YYYYmmdd-HHMMSS>` and a clean log is started; a `RuntimeWarning` is emitted.
- **Lazy storage**: reading a report for a new project does not create files on disk; the directory/file is created on the first logged cycle.
- **Thread safety**: an instance-level `threading.Lock` serializes load-modify-save within one process (single writer per log file assumed across processes).
- **No network / no subprocess**: standard library only; no API keys, no outbound requests, no shell execution.

## 5. CLI and Agent Skill

- Canonical implementation: `scripts/sigma_atp.py` (single file, 19,861 bytes < 20 KB, zero dependencies, Python 3.8+, usable standalone from a temporary file by agent-skill runtimes).
- Root `sigma_atp.py` re-exports the same classes/functions for backward-compatible imports (`from sigma_atp import SigmaATPMonitor, classify_source, compute_quota`).
- Commands:
  - `selftest`
  - `log --project --log-dir --tag --phase --source --in-chars --out-chars [--quota --warn-pct --crit-pct] [--json]`
  - `report --project --log-dir [--quota --warn-pct --crit-pct] [--json]`
  - `suggest --project --log-dir [--quota --warn-pct --crit-pct] [--prefer-heavy] [--json]`
- `SKILL.md` describes the agent workflow; it does not store prompt text and keeps all data local.

## 6. Architectural Autotrophy (Local vs Cloud)

| Metric | Heterotroph (Cloud) | Autotroph (Local) |
| :--- | :--- | :--- |
| **Energy Source** | External Credits / API Keys | Local Electricity + VRAM |
| **Latency** | Network Dependent | Hardware Dependent |
| **Sovereignty** | Limited (Third-party logs) | Absolute (Zero-trace) |
| **Recovery** | Waiting on Rate Limits | GPU Cycle Turnaround |
| **Quota Accounting** | Consumes daily cloud quota | Unlimited (never consumes cloud quota) |

## 7. Integration Best Practices

Wrap the completion call at the orchestrator level:

```python
def get_completion(prompt, route="cloud"):
    response = llm.generate(prompt)
    atp_monitor.log_reactive(prompt, response, source=route)
    return response
```

Use explicit tags such as `reactive`, `autonomous`, `system_health`, and `security_audit` for granular metabolic analysis, and pass `source="local"` for bare-metal / Riemann inference so it never counts against the cloud quota.

---
*Technical Sovereignty through Precise Resource Management.*
