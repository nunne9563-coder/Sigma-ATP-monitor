"""Unit tests for Sigma ATP Monitor v3.0.0."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import sigma_atp as shim  # noqa: E402
from scripts import sigma_atp as core  # noqa: E402


class TestLegacyCompatibility(unittest.TestCase):
    def test_original_readme_example(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = core.SigmaATPMonitor(project_name="Bootstrap", log_dir=tmp)
            cycle = m.log_metabolism("Hello Sigma", "Hello Sovereign! ATP Logged.")
            self.assertEqual(cycle["in_atp"], 2)
            self.assertEqual(cycle["out_atp"], 7)
            self.assertEqual(cycle["tag"], "general")
            self.assertEqual(cycle["phase"], "other")
            self.assertEqual(cycle["source"], "unspecified")
            report = m.get_atp_report()
            self.assertEqual(report["Project"], "Bootstrap")
            self.assertEqual(report["Total Cycles"], 1)
            self.assertEqual(report["Input ATP"], 2)
            self.assertEqual(report["Output ATP"], 7)
            self.assertEqual(report["Total Tokens"], 9)
            self.assertEqual(report["Biomass (Bytes)"], 39)
            for key in ("Project", "Total Cycles", "Input ATP", "Output ATP", "Total Tokens", "Biomass (Bytes)"):
                self.assertIn(key, report)

    def test_root_shim_exports_same_class(self):
        self.assertIs(shim.SigmaATPMonitor, core.SigmaATPMonitor)
        self.assertEqual(shim.__version__, "3.0.0")
        self.assertIs(shim.classify_source, core.classify_source)
        self.assertIs(shim.compute_quota, core.compute_quota)


class TestPhasesAndReports(unittest.TestCase):
    def test_phase_classification(self):
        self.assertEqual(core.classify_phase("reactive"), "reactive")
        self.assertEqual(core.classify_phase("light-reactions"), "reactive")
        self.assertEqual(core.classify_phase("calvin_cycle"), "autonomous")
        self.assertEqual(core.classify_phase("general"), "other")
        self.assertEqual(core.classify_phase("anything", phase="autonomous"), "autonomous")
        with self.assertRaises(ValueError):
            core.classify_phase("general", phase="bogus")

    def test_breakdown_and_convenience_methods(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = core.SigmaATPMonitor("Orion-Agent", log_dir=tmp)
            m.log_reactive("a" * 40, "b" * 100)       # 10 + 25 = 35
            m.log_autonomous("c" * 80, "d" * 40)     # 20 + 10 = 30
            m.log_metabolism("e" * 4, "f" * 8, tag="security_audit")  # 1 + 2 = 3
            report = m.get_atp_report()
            self.assertEqual(report["Total Cycles"], 3)
            self.assertEqual(report["Reactive ATP"], 35)
            self.assertEqual(report["Autonomous ATP"], 30)
            self.assertEqual(report["Other ATP"], 3)
            self.assertEqual(report["Total Tokens"], 68)
            self.assertEqual(report["Autonomous Share (%)"], 44.1)
            self.assertEqual(report["Cloud ATP"], 0)
            self.assertEqual(report["Local ATP"], 0)
            self.assertEqual(report["Unspecified ATP"], 68)
            self.assertEqual(report["Quota Status"], "INFINITE")
            self.assertEqual(report["Recommendation"], "local")
            self.assertTrue(report["Infinite Mode"])
            self.assertEqual(report["Daily Quota"], 0)
            self.assertIsNone(report["Quota Remaining"])
            self.assertEqual(report["Tags"]["reactive"]["cycles"], 1)
            self.assertEqual(report["Tags"]["autonomous"]["in_atp"], 20)
            self.assertEqual(report["Tags"]["security_audit"]["out_atp"], 2)
            self.assertIsNotNone(report["Last Activity"])
            self.assertEqual(len(m.get_history()), 3)

            # validate persisted JSON and no temp files left behind
            files = os.listdir(tmp)
            self.assertEqual(files, ["Orion-Agent_metabolism.json"])
            with open(os.path.join(tmp, files[0]), "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            self.assertEqual(raw["totals"]["cycles"], 3)
            self.assertIn("reactive", raw["totals"]["by_phase"])
            self.assertIn("unspecified", raw["totals"]["by_source"])

    def test_custom_tokenizer(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = core.SigmaATPMonitor("Tok", log_dir=tmp, tokenizer=lambda s: max(1, len(str(s)) // 2))
            cycle = m.log_metabolism("abcd", "abcdefgh")
            self.assertEqual((cycle["in_atp"], cycle["out_atp"]), (2, 4))
            self.assertEqual(m.get_atp_report()["Total Tokens"], 6)
            with self.assertRaises(ValueError):
                m.log_counts(10, 10)

    def test_lazy_init_does_not_create_file_on_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = core.SigmaATPMonitor("EmptyProj", log_dir=tmp)
            report = m.get_atp_report()
            self.assertEqual(report["Total Cycles"], 0)
            self.assertEqual(report["Total Tokens"], 0)
            self.assertEqual(report["Quota Status"], "INFINITE")
            self.assertIsNone(report["Last Activity"])
            self.assertFalse(os.path.exists(m.log_file))


class TestQuotaSourcesAndInfinite(unittest.TestCase):
    def test_source_classification(self):
        self.assertEqual(core.classify_source("cloud"), "cloud")
        self.assertEqual(core.classify_source("Nube"), "cloud")
        self.assertEqual(core.classify_source("api"), "cloud")
        self.assertEqual(core.classify_source("local"), "local")
        self.assertEqual(core.classify_source("Riemann"), "local")
        self.assertEqual(core.classify_source("bare-metal"), "local")
        self.assertEqual(core.classify_source(None), "unspecified")
        self.assertEqual(core.classify_source(""), "unspecified")
        with self.assertRaises(ValueError):
            core.classify_source("satellite")

    def test_quota_thresholds_and_routing(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = core.SigmaATPMonitor("Route", log_dir=tmp, daily_quota=100)
            self.assertFalse(m.get_atp_report()["Infinite Mode"])
            self.assertEqual(m.get_quota_status()["status"], "HEALTHY")
            self.assertEqual(m.suggest_model()["source"], "cloud")

            m.log_counts(40, 60, tag="reactive", source="cloud")   # 10 + 15 = 25 -> 25%
            st = m.get_quota_status()
            self.assertEqual((st["status"], st["recommendation"], st["pct_used"]), ("HEALTHY", "cloud", 25.0))
            self.assertEqual(st["remaining_tokens"], 75)
            self.assertEqual(m.suggest_model()["model"], "gemini-4-hydrogen-medium")

            m.log_counts(80, 80, tag="reactive", source="cloud")   # +20 +20 = 40 -> 65%
            st = m.get_quota_status()
            self.assertEqual((st["status"], st["recommendation"], st["pct_used"]), ("WARNING", "local", 65.0))
            self.assertEqual(st["remaining_tokens"], 35)
            self.assertEqual(m.suggest_model()["source"], "local")
            self.assertEqual(m.suggest_model(prefer_fast=False)["model"], "Qwen3.8-27B-Uncensored-Q4_K.gguf")

            # local source does not consume cloud quota
            m.log_counts(400, 400, tag="autonomous", source="local")  # +100 +100 = 200 local
            st = m.get_quota_status()
            self.assertEqual((st["status"], st["pct_used"], st["remaining_tokens"]), ("WARNING", 65.0, 35))

            m.log_counts(80, 80, tag="reactive", source="cloud")   # +40 -> 105% CRITICAL
            st = m.get_quota_status()
            self.assertEqual((st["status"], st["recommendation"], st["remaining_tokens"]), ("CRITICAL", "local", 0))
            report = m.get_atp_report()
            self.assertEqual(report["Cloud ATP"], 105)
            self.assertEqual(report["Local ATP"], 200)
            self.assertEqual(report["Quota Used"], 105)
            self.assertEqual(report["Quota Status"], "CRITICAL")

    def test_infinite_mode_unlimited_and_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = core.SigmaATPMonitor("Infinite", log_dir=tmp)  # quota=0 default
            cycle = m.log_counts(4_000_000, 4_000_000, tag="reactive", source="cloud")  # 2,000,000 ATP
            self.assertEqual(cycle["in_atp"] + cycle["out_atp"], 2_000_000)
            report = m.get_atp_report()
            self.assertEqual(report["Quota Status"], "INFINITE")
            self.assertEqual(report["Recommendation"], "local")
            self.assertTrue(report["Infinite Mode"])
            self.assertEqual(report["Quota Remaining"], None)
            self.assertEqual(report["Quota %"], 0.0)
            self.assertEqual(report["Cloud ATP"], 2_000_000)
            sug = m.suggest_model()
            self.assertEqual(sug["source"], "local")
            self.assertEqual(sug["model"], "sigma-v1.gguf")
            self.assertIn("Infinite", sug["reason"])

    def test_custom_thresholds_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = core.SigmaATPMonitor("Custom", log_dir=tmp, daily_quota=100, warning_pct=20.0, critical_pct=50.0)
            m.log_counts(40, 60, tag="reactive", source="cloud")  # 25% -> WARNING
            self.assertEqual(m.get_quota_status()["status"], "WARNING")
            with self.assertRaises(ValueError):
                core.SigmaATPMonitor("Bad", log_dir=tmp, daily_quota=-1)
            with self.assertRaises(ValueError):
                core.SigmaATPMonitor("Bad", log_dir=tmp, daily_quota=True)
            with self.assertRaises(ValueError):
                core.SigmaATPMonitor("Bad", log_dir=tmp, warning_pct=90, critical_pct=80)

    def test_v2_log_migration_adds_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            v2 = {
                "history": [
                    {"timestamp": "2026-12-26T10:00:00", "tag": "reactive", "phase": "reactive",
                     "in_chars": 40, "out_chars": 40, "in_atp": 10, "out_atp": 10},
                ],
                "totals": {
                    "in_chars": 40, "out_chars": 40, "cycles": 1, "in_atp": 10, "out_atp": 10,
                    "by_tag": {"reactive": {"cycles": 1, "in_atp": 10, "out_atp": 10}},
                    "by_phase": {
                        "reactive": {"cycles": 1, "in_atp": 10, "out_atp": 10},
                        "autonomous": {"cycles": 0, "in_atp": 0, "out_atp": 0},
                        "other": {"cycles": 0, "in_atp": 0, "out_atp": 0},
                    },
                },
            }
            with open(os.path.join(tmp, "V2Proj_metabolism.json"), "w", encoding="utf-8") as fh:
                json.dump(v2, fh)
            m = core.SigmaATPMonitor("V2Proj", log_dir=tmp)
            r = m.get_atp_report()
            self.assertEqual(r["Total Tokens"], 20)
            self.assertEqual(r["Unspecified ATP"], 20)
            self.assertEqual((r["Cloud ATP"], r["Local ATP"]), (0, 0))
            m.log_counts(40, 40, tag="autonomous", source="local")  # +20 local
            r = m.get_atp_report()
            self.assertEqual(r["Local ATP"], 20)
            self.assertEqual(r["Unspecified ATP"], 20)
            self.assertEqual(r["Total Tokens"], 40)
            self.assertEqual(r["Autonomous ATP"], 20)

    def test_format_report_v3_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = core.SigmaATPMonitor("Fmt", log_dir=tmp, daily_quota=100)
            m.log_counts(40, 60, tag="reactive", source="cloud")
            text = core.format_report(m.get_atp_report())
            self.assertIn("Sigma ATP Monitor v3.0.0 - Fmt", text)
            self.assertIn("Cloud ATP: 25 | Local ATP: 0 | Unspecified ATP: 0", text)
            self.assertIn("Quota: HEALTHY | Used today: 25 / 100 (25.0%) | Remaining: 75 | Route: CLOUD | Infinite: False", text)


class TestStorageAndSafety(unittest.TestCase):
    def test_safe_slug_and_path_confinement(self):
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ("../../etc/passwd", r"..\..\evil", "C:\\\\Windows\\\\system32", "..", "", "CON"):
                m = core.SigmaATPMonitor(project_name=bad, log_dir=tmp)
                self.assertEqual(os.path.dirname(m.log_file), os.path.abspath(tmp))
                self.assertNotIn("..", m.project_slug)
                self.assertNotIn("/", m.project_slug)
                self.assertNotIn("\\", m.project_slug)
                m.log_metabolism("abcd", "efgh")
                self.assertTrue(os.path.exists(m.log_file))

    def test_legacy_log_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = {
                "history": [
                    {"timestamp": "2026-04-12T10:00:00", "tag": "reactive", "in_atp": 10, "out_atp": 20},
                    {"timestamp": "2026-04-12T10:01:00", "tag": "conceptual_research", "in_atp": 5, "out_atp": 5},
                ],
                "totals": {"in_chars": 61, "out_chars": 101, "cycles": 2},
            }
            legacy_file = os.path.join(tmp, "Orion-Agent_metabolism.json")
            with open(legacy_file, "w", encoding="utf-8") as fh:
                json.dump(old, fh)
            m = core.SigmaATPMonitor("Orion-Agent", log_dir=tmp)
            report = m.get_atp_report()
            self.assertEqual(report["Total Cycles"], 2)
            self.assertEqual(report["Input ATP"], 15)
            self.assertEqual(report["Output ATP"], 25)
            self.assertEqual(report["Total Tokens"], 40)
            self.assertEqual(report["Reactive ATP"], 30)
            self.assertEqual(report["Other ATP"], 10)
            self.assertEqual(report["Unspecified ATP"], 40)
            self.assertEqual(set(report["Tags"]), {"reactive", "conceptual_research"})
            m.log_reactive("aaaa", "bbbbbbbb")  # 1 + 2 = 3 ATP
            report = m.get_atp_report()
            self.assertEqual(report["Total Cycles"], 3)
            self.assertEqual(report["Total Tokens"], 43)
            self.assertEqual(report["Reactive ATP"], 33)
            again = core.SigmaATPMonitor("Orion-Agent", log_dir=tmp).get_atp_report()
            self.assertEqual(again, report)

    def test_corrupt_log_quarantine(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = core.SigmaATPMonitor("Broken", log_dir=tmp)
            with open(m.log_file, "w", encoding="utf-8") as fh:
                fh.write("{not valid json")
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                report = m.get_atp_report()
            self.assertEqual(report["Total Cycles"], 0)
            self.assertTrue(any("unreadable log" in str(w.message) for w in caught))
            backups = [name for name in os.listdir(tmp) if ".corrupt-" in name]
            self.assertEqual(len(backups), 1)
            m.log_metabolism("abcd", "efgh")
            self.assertEqual(m.get_atp_report()["Total Cycles"], 1)

    def test_invalid_counts_raise(self):
        with tempfile.TemporaryDirectory() as tmp:
            m = core.SigmaATPMonitor("BadCounts", log_dir=tmp)
            with self.assertRaises(ValueError):
                m.log_counts(-1, 5)


class TestCLI(unittest.TestCase):
    def _run(self, args, cwd=None):
        return subprocess.run(
            [sys.executable] + args,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
        )

    def test_selftest_cli_script_and_shim(self):
        for script in (REPO / "scripts" / "sigma_atp.py", REPO / "sigma_atp.py"):
            res = self._run([str(script), "selftest"])
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("SELFTEST OK", res.stdout)

    def test_no_args_prints_help_without_creating_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = self._run([str(REPO / "scripts" / "sigma_atp.py")], cwd=tmp)
            self.assertEqual(res.returncode, 0)
            self.assertIn("usage:", res.stdout.lower())
            self.assertEqual(os.listdir(tmp), [])

    def test_log_and_report_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = str(REPO / "scripts" / "sigma_atp.py")
            res = self._run([
                script, "log", "--project", "CliProj", "--log-dir", tmp,
                "--tag", "reactive", "--in-chars", "40", "--out-chars", "100", "--json",
            ])
            self.assertEqual(res.returncode, 0, res.stderr)
            cycle = json.loads(res.stdout)
            self.assertEqual(cycle["phase"], "reactive")
            self.assertEqual(cycle["source"], "unspecified")
            self.assertEqual(cycle["in_atp"], 10)
            self.assertEqual(cycle["out_atp"], 25)

            res = self._run([script, "report", "--project", "CliProj", "--log-dir", tmp, "--json"])
            self.assertEqual(res.returncode, 0, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(report["Total Tokens"], 35)
            self.assertEqual(report["Reactive ATP"], 35)
            self.assertEqual(report["Quota Status"], "INFINITE")

            res = self._run([script, "report", "--project", "CliProj", "--log-dir", tmp])
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Reactive ATP: 35", res.stdout)
            self.assertIn("Sigma ATP Monitor v3.0.0", res.stdout)
            self.assertIn("Quota: INFINITE", res.stdout)

            res = self._run([
                script, "log", "--project", "CliProj", "--log-dir", tmp,
                "--in-chars", "-1", "--out-chars", "5",
            ])
            self.assertNotEqual(res.returncode, 0)

    def test_quota_source_and_suggest_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = str(REPO / "scripts" / "sigma_atp.py")
            res = self._run([
                script, "log", "--project", "QuotaCli", "--log-dir", tmp, "--quota", "100",
                "--tag", "reactive", "--source", "cloud", "--in-chars", "120", "--out-chars", "120", "--json",
            ])
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(json.loads(res.stdout)["source"], "cloud")
            res = self._run([
                script, "log", "--project", "QuotaCli", "--log-dir", tmp, "--quota", "100",
                "--tag", "autonomous", "--source", "local", "--in-chars", "80", "--out-chars", "80", "--json",
            ])
            self.assertEqual(res.returncode, 0, res.stderr)

            res = self._run([
                script, "report", "--project", "QuotaCli", "--log-dir", tmp, "--quota", "100", "--json",
            ])
            self.assertEqual(res.returncode, 0, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(report["Cloud ATP"], 60)
            self.assertEqual(report["Local ATP"], 40)
            self.assertEqual(report["Quota Status"], "WARNING")
            self.assertEqual(report["Recommendation"], "local")

            res = self._run([script, "suggest", "--project", "QuotaCli", "--log-dir", tmp, "--quota", "100"])
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Route: LOCAL", res.stdout)
            self.assertIn("sigma-v1.gguf", res.stdout)

            res = self._run([script, "suggest", "--project", "QuotaCli", "--log-dir", tmp, "--quota", "100", "--json"])
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(json.loads(res.stdout)["source"], "local")

            # invalid thresholds rejected
            res = self._run([script, "report", "--project", "QuotaCli", "--log-dir", tmp,
                             "--warn-pct", "90", "--crit-pct", "80"])
            self.assertNotEqual(res.returncode, 0)


if __name__ == "__main__":
    unittest.main()
