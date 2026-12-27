# Security Policy: Sigma ATP Monitor

## 🛡️ Sovereign Security Philosophy

As a component of the **SigmAI Initiative**, the Sigma ATP Monitor prioritizes local privacy and air-gapped security. We believe that security is a core pillar of computational sovereignty.

## Supported Versions

| Version | Supported |
| :--- | :--- |
| 3.x | ✅ |
| 2.x | ✅ |
| 1.x | ❌ |

## Reporting a Vulnerability

If you discover a security vulnerability within this repository, please **do not open a public issue.** Instead, follow the Sovereign Disclosure protocol:

1. **Contact**: Send a report via the [nunne9563-coder GitHub Profile](https://github.com/nunne9563-coder) (or use GitHub private vulnerability reporting on this repository).
2. **Description**: Provide a clear description of the vulnerability, including steps to reproduce it.
3. **Response**: We will acknowledge your report and coordinate a fix before any public disclosure.

## Hardening Notes (v3.0.0)

- **Local-Only**: No network calls, no telemetry, no third-party dependencies; designed to run offline or air-gapped.
- **No text persistence**: logs store only timestamps, tags, phases, sources, character counts and ATP estimates — never prompt or response text.
- **Path safety**: `project_name` is sanitized to a safe slug and confined inside `log_dir`; path traversal attempts cannot escape.
- **Input validation**: `daily_quota` must be a non-negative integer (booleans rejected); thresholds enforce `0 <= warning_pct < critical_pct <= 100`; unknown `phase` or `source` values raise `ValueError`.
- **Atomic writes**: log updates use a temp file, `fsync` and `os.replace`.
- **Corruption handling**: unreadable or invalid logs are quarantined to `*.corrupt-<timestamp>` with a `RuntimeWarning` instead of being silently overwritten.
- **Minimal attack surface**: standard library only (`argparse`, `json`, `os`, `re`, `sys`, `tempfile`, `threading`, `warnings`, `datetime`).

---
*Maintained by nunne9563 / SigmAI Ecosystem.*
