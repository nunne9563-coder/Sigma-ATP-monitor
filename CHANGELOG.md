# Changelog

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
