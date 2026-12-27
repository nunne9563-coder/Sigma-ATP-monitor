# Sigma ATP Monitor: Technical Specifications (v2.0.0)

## 1. Computational Metabolism Framework

The Sigma ATP Monitor treats LLM inference as a metabolic process. For developers, this translates to the management of **Token Throughput** and **Compute Cost**.

### 1.1 Reactive Inference (Light Reactions)
- **Definition**: Real-time, synchronous LLM calls triggered by user interaction (prompts).
- **Technical Scope**: Interactive chat UI, live RAG retrieval, real-time command execution.
- **ATP Priority**: High (low latency over energy efficiency).
- **API**: `log_reactive(input_text, output_text, tag="reactive")` or `log_metabolism(..., tag="reactive")`.

### 1.2 Autonomous Consolidation (The Calvin Cycle)
- **Definition**: Asynchronous, background processing independent of user activity.
- **Technical Scope**: Database indexing, Knowledge Item (KI) synthesis, self-correction logs, mass-data validation.
- **ATP Priority**: Optimized (high-density data fixation/serialization).
- **API**: `log_autonomous(input_text, output_text, tag="autonomous")` or `log_metabolism(..., tag="autonomous")`.

### 1.3 Phase Classification
- `phase` argument (optional): `reactive`, `autonomous` or `other` (aliases such as `light_reactions`, `calvin_cycle`, `sync`, `async` are normalized).
- Without an explicit phase, recognized tags map to reactive/autonomous; all other tags fall under `other`.
- Legacy calls without `phase` remain valid and are classified on read during legacy log migration.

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
- **Privacy**: prompt and response text are never written; only lengths, ATP estimates, timestamps, tag and phase.
- **Stability**: atomic write (temp file + `fsync` + `os.replace`), so a crash never leaves a half-written log.

### Storage schema (v2.0)

```json
{
  "history": [
    {
      "timestamp": "2026-12-26T22:55:00.123456",
      "tag": "reactive",
      "phase": "reactive",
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
    }
  }
}
```

## 4. Hardening and Safety

- **Path safety**: `safe_slug()` strips path separators, traversal sequences and Windows reserved device names; constructor verifies `os.path.commonpath` stays inside `log_dir`.
- **Corruption recovery**: unreadable JSON or invalid schema is moved to `<log>.corrupt-<YYYYmmdd-HHMMSS>` and a clean log is started; a `RuntimeWarning` is emitted.
- **Lazy storage**: reading a report for a new project does not create files on disk; the directory/file is created on the first logged cycle.
- **Thread safety**: an instance-level `threading.Lock` serializes load-modify-save within one process (single writer per log file assumed across processes).
- **No network / no subprocess**: standard library only; no API keys, no outbound requests, no shell execution.

## 5. CLI and Agent Skill

- Canonical implementation: `scripts/sigma_atp.py` (single file, < 20 KB, zero dependencies, usable standalone from a temporary file by agent-skill runtimes).
- Root `sigma_atp.py` re-exports the same classes/functions for backward-compatible imports (`from sigma_atp import SigmaATPMonitor`).
- Commands: `selftest`, `log --project --log-dir --tag --phase --in-chars --out-chars [--json]`, `report --project --log-dir [--json]`.
- `SKILL.md` describes the agent workflow; it does not store prompt text and keeps all data local.

## 6. Architectural Autotrophy (Local vs Cloud)

| Metric | Heterotroph (Cloud) | Autotroph (Local) |
| :--- | :--- | :--- |
| **Energy Source** | External Credits / API Keys | Local Electricity + VRAM |
| **Latency** | Network Dependent | Hardware Dependent |
| **Sovereignty** | Limited (Third-party logs) | Absolute (Zero-trace) |
| **Recovery** | Waiting on Rate Limits | GPU Cycle Turnaround |

## 7. Integration Best Practices

Wrap the completion call at the orchestrator level:

```python
def get_completion(prompt):
    response = llm.generate(prompt)
    atp_monitor.log_reactive(prompt, response)
    return response
```

Use explicit tags such as `reactive`, `autonomous`, `system_health`, and `security_audit` for granular metabolic analysis.

---
*Technical Sovereignty through Precise Resource Management.*
