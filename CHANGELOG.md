# Changelog

## [3.0.0] - 2026-12-26

### Added
- **Cloud/local source tracking**: `classify_source()`, per-cycle `source="cloud|local|unspecified"` (aliases `nube`/`api` -> cloud, `riemann`/`bare-metal` -> local), `by_source` totals and report keys `Cloud ATP`, `Local ATP`, `Unspecified ATP`.
- **Optional daily cloud quota and routing**: `compute_quota()`, `get_quota_status()`, `daily_quota=` (default `0` = infinite mode), configurable thresholds (`warning_pct=60`, `critical_pct=85`). Only today's `cloud` cycles consume quota; `local` autotrophy never consumes cloud quota.
- **Infinite mode** (quota 0): no ceiling, `Quota Status: INFINITE`, `Quota Remaining: None`, `Infinite Mode: True`, routes to local autotrophy.
- **Model routing**: `suggest_model(prefer_fast=True)` returns `local` (`sigma-v1.gguf`, or `Qwen3.8-27B-Uncensored-Q4_K.gguf` when `prefer_fast=False`, 32 MB RAM Riemann runner) on WARNING/CRITICAL/INFINITE, or `cloud` (`gemini-4-hydrogen-medium`) when healthy.
- **CLI**: `--quota`, `--warn-pct`, `--crit-pct`, `log --source cloud|local|unspecified`, and new `suggest [--prefer-heavy] [--json]` subcommand.
- **Report fields**: `Daily Quota`, `Quota Used`, `Quota Remaining`, `Quota %`, `Quota Status`, `Recommendation`, `Infinite Mode`.
- **Docs and demo**: `examples/infinite_routing_demo.py`, updated `README.md`, `TECH_SPECS.md`, `SECURITY.md`, `SKILL.md`.
- **Tests**: 7 new tests (20 total) covering source classification, quota thresholds/routing, infinite mode, custom thresholds/validation, v2 log migration and CLI quota/source/suggest.

### Changed
- Storage schema v3: history entries record `source`; totals record `by_source` buckets (`cloud`, `local`, `unspecified`).
- `format_report()` adds the Cloud/Local/Unspecified line and the Quota/Route/Infinite line.
- `run_selftest()` now verifies source analytics, infinite mode and 60% / 85% quota transitions.
- Script remains a single self-contained standard-library file under 20 KB (19,861 bytes).

### Preserved
- Full v1/v2 API compatibility (`SigmaATPMonitor`, `log_metabolism`, `log_reactive`, `log_autonomous`, `log_counts`, `get_atp_report`), root `sigma_atp.py` shim, default `chars/4` estimator, optional tokenizer, atomic writes, slug sanitization, path confinement, corrupt-log quarantine and lazy file creation.
- v2 logs without `source` migrate transparently on read/save (cycles counted as `unspecified`).

## [2.0.0] - 2026-12-26

### Added
- `SKILL.md` agent skill definition and self-contained `scripts/sigma_atp.py` canonical script (< 20 KB, stdlib only).
- CLI: `selftest`, `log`, `report` (`--json` / text), `--project`, `--log-dir`, `--tag`, `--phase`.
- Reactive vs autonomous phase classification (`classify_phase`, `log_reactive`, `log_autonomous`, explicit `phase=`), per-tag and per-phase totals, autonomous share.
- Optional custom tokenizer callable (`tokenizer=`), `log_counts()` for pre-counted characters, `get_history()`.
- Atomic JSON writes (`tempfile` + `fsync` + `os.replace`), safe project slugs, `log_dir` path confinement, corrupt-log quarantine.
- 13-test unit and CLI suite (`tests/test_sigma_atp.py`), built-in offline `selftest`.
- `CHANGELOG.md`; docs updated (`README.md`, `TECH_SPECS.md`, `SECURITY.md`, `examples/basic_tracking.py`).

### Changed
- Canonical implementation moved to `scripts/sigma_atp.py`; root `sigma_atp.py` is now a backward-compatible shim.
- Lazy log initialization: reports no longer create files until the first cycle is logged.
- Legacy v1 logs migrate automatically on read/save (totals, tags, phases derived from history).
- Fixed broken GitHub links (`nunne9563` → `nunne9563-coder`).

### Preserved
- Original `SigmaATPMonitor` API (`project_name`, `log_dir`, `log_metabolism`, `get_atp_report`) and core report keys (`Project`, `Total Cycles`, `Input ATP`, `Output ATP`, `Total Tokens`, `Biomass (Bytes)`).
- Default `chars/4` ATP heuristic and zero-dependency, local-first design.
