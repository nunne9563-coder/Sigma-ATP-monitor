"""Unit tests for Sigma ATP Monitor v2.0.0."""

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
        self.assertEqual(shim.__version__, "2.0.0")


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
            self.assertIsNone(report["Last Activity"])
            self.assertFalse(os.path.exists(m.log_file))


class TestStorageAndSafety(unittest.TestCase):
    def test_safe_slug_and_path_confinement(self):
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ("../../etc/passwd", r"..\..\evil", "C:\\Windows\\system32", "..", "", "CON"):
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
            self.assertEqual(cycle["in_atp"], 10)
            self.assertEqual(cycle["out_atp"], 25)

            res = self._run([script, "report", "--project", "CliProj", "--log-dir", tmp, "--json"])
            self.assertEqual(res.returncode, 0, res.stderr)
            report = json.loads(res.stdout)
            self.assertEqual(report["Total Tokens"], 35)
            self.assertEqual(report["Reactive ATP"], 35)

            res = self._run([script, "report", "--project", "CliProj", "--log-dir", tmp])
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Reactive ATP: 35", res.stdout)
            self.assertIn("Sigma ATP Monitor v2.0.0", res.stdout)

            res = self._run([
                script, "log", "--project", "CliProj", "--log-dir", tmp,
                "--in-chars", "-1", "--out-chars", "5",
            ])
            self.assertNotEqual(res.returncode, 0)


if __name__ == "__main__":
    unittest.main()
