#!/usr/bin/env python3
"""
Sigma ATP Monitor v2.0.0 - local-first LLM agent metabolism tracker.

Treats every estimated token as one ATP unit, separates reactive inference
from autonomous consolidation, and stores only counts, timestamps and tags
(never prompt or response text) in a local JSON log.
"""

import argparse
import json
import os
import re
import sys
import tempfile
import threading
import warnings
from datetime import datetime

__version__ = "2.0.0"

_REACTIVE_TAGS = {
    "reactive", "light_reactions", "light-reactions", "light", "sync",
    "inference", "chat", "interactive", "reactivo",
}
_AUTONOMOUS_TAGS = {
    "autonomous", "calvin_cycle", "calvin-cycle", "calvin", "async",
    "consolidation", "background", "indexing", "autonomo", "autónomo",
}
_PHASES = ("reactive", "autonomous", "other")
_PHASE_ALIASES = {
    "light_reactions": "reactive", "light-reactions": "reactive", "sync": "reactive",
    "calvin_cycle": "autonomous", "calvin-cycle": "autonomous",
    "async": "autonomous", "consolidation": "autonomous",
}
_RESERVED_WIN = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}


def _now_iso():
    return datetime.now().isoformat()


def _norm_tag(tag):
    raw = str(tag if tag is not None else "general").strip().lower()
    raw = re.sub(r"\s+", "_", raw)
    return raw or "general"


def safe_slug(project_name):
    """Return a filesystem-safe project slug (no path separators or traversal)."""
    raw = str(project_name if project_name is not None else "").strip()
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", raw).strip("_-")[:80]
    if not slug:
        return "project"
    if slug.upper() in _RESERVED_WIN or re.match(r"^(COM|LPT)[1-9]$", slug.upper()):
        return "project_" + slug
    return slug


def classify_phase(tag="general", phase=None):
    """Map a cycle to 'reactive', 'autonomous' or 'other'."""
    if phase is not None:
        p = str(phase).strip().lower()
        p = _PHASE_ALIASES.get(p, p)
        if p not in _PHASES:
            raise ValueError("Invalid phase %r; expected one of %s" % (phase, ", ".join(_PHASES)))
        return p
    t = _norm_tag(tag)
    if t in _REACTIVE_TAGS:
        return "reactive"
    if t in _AUTONOMOUS_TAGS:
        return "autonomous"
    return "other"


def estimate_tokens(text, tokenizer=None):
    """Estimate tokens (ATP). Default CTH heuristic: len(str(text)) // 4."""
    if tokenizer is not None:
        value = int(tokenizer(text))
        if value < 0:
            raise ValueError("tokenizer returned a negative value")
        return value
    return len(str(text)) // 4


def _nonneg_int(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("invalid %s" % name)
    value = int(value)
    if value < 0:
        raise ValueError("negative %s" % name)
    return value


def _bump(buckets, key, in_atp, out_atp):
    bucket = buckets.setdefault(key, {"cycles": 0, "in_atp": 0, "out_atp": 0})
    bucket["cycles"] += 1
    bucket["in_atp"] += in_atp
    bucket["out_atp"] += out_atp


def _empty_data():
    return {
        "history": [],
        "totals": {
            "in_chars": 0,
            "out_chars": 0,
            "cycles": 0,
            "in_atp": 0,
            "out_atp": 0,
            "by_tag": {},
            "by_phase": {p: {"cycles": 0, "in_atp": 0, "out_atp": 0} for p in _PHASES},
        },
    }


class SigmaATPMonitor:
    """Track estimated token expenditure ('ATP') for an LLM agent project."""

    def __init__(self, project_name="SigmaProject", log_dir="logs", tokenizer=None):
        self.project_name = str(project_name if project_name is not None else "SigmaProject")
        self.log_dir = os.path.abspath(os.path.join(os.getcwd(), str(log_dir)))
        self.project_slug = safe_slug(self.project_name)
        self.log_file = os.path.join(self.log_dir, self.project_slug + "_metabolism.json")
        self.tokenizer = tokenizer
        self._lock = threading.Lock()
        base = os.path.normcase(self.log_dir)
        target = os.path.normcase(os.path.abspath(self.log_file))
        if os.path.normcase(os.path.commonpath([base, target])) != base:
            raise ValueError("Resolved log path escapes log_dir")

    def _quarantine(self, exc):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = "%s.corrupt-%s" % (self.log_file, stamp)
        n = 1
        while os.path.exists(backup):
            backup = "%s.corrupt-%s-%d" % (self.log_file, stamp, n)
            n += 1
        try:
            os.replace(self.log_file, backup)
        except OSError as move_exc:
            raise OSError("Unreadable log %s and could not quarantine: %s" % (self.log_file, move_exc))
        warnings.warn(
            "Sigma ATP Monitor: unreadable log %s moved to %s (%s)" % (self.log_file, backup, exc),
            RuntimeWarning,
            stacklevel=3,
        )

    def _normalize(self, data):
        if not isinstance(data, dict):
            raise ValueError("log root must be an object")
        history = data.get("history")
        totals = data.get("totals")
        if not isinstance(history, list) or not isinstance(totals, dict):
            raise ValueError("log must contain a history list and a totals object")
        totals["in_chars"] = _nonneg_int(totals.get("in_chars", 0), "in_chars")
        totals["out_chars"] = _nonneg_int(totals.get("out_chars", 0), "out_chars")
        totals["cycles"] = _nonneg_int(totals.get("cycles", len(history)), "cycles")
        legacy = any(k not in totals for k in ("in_atp", "out_atp", "by_tag", "by_phase"))
        for entry in history:
            if not isinstance(entry, dict):
                raise ValueError("history entries must be objects")
            _nonneg_int(entry.get("in_atp", 0), "entry in_atp")
            _nonneg_int(entry.get("out_atp", 0), "entry out_atp")
        if legacy:
            if "in_atp" not in totals:
                totals["in_atp"] = totals["in_chars"] // 4
            if "out_atp" not in totals:
                totals["out_atp"] = totals["out_chars"] // 4
            by_tag = {}
            by_phase = {p: {"cycles": 0, "in_atp": 0, "out_atp": 0} for p in _PHASES}
            for entry in history:
                ia = int(entry.get("in_atp", 0))
                oa = int(entry.get("out_atp", 0))
                tag = _norm_tag(entry.get("tag", "general"))
                ph = entry.get("phase")
                ph = _PHASE_ALIASES.get(str(ph).strip().lower(), str(ph).strip().lower()) if ph else classify_phase(tag)
                if ph not in _PHASES:
                    ph = classify_phase(tag)
                _bump(by_tag, tag, ia, oa)
                _bump(by_phase, ph, ia, oa)
            totals["by_tag"] = by_tag
            totals["by_phase"] = by_phase
        else:
            totals["in_atp"] = _nonneg_int(totals["in_atp"], "in_atp")
            totals["out_atp"] = _nonneg_int(totals["out_atp"], "out_atp")
            if not isinstance(totals["by_tag"], dict) or not isinstance(totals["by_phase"], dict):
                raise ValueError("by_tag and by_phase must be objects")
            for key, bucket in totals["by_tag"].items():
                if not isinstance(bucket, dict):
                    raise ValueError("invalid by_tag bucket")
                _nonneg_int(bucket.get("cycles", 0), "by_tag cycles")
                _nonneg_int(bucket.get("in_atp", 0), "by_tag in_atp")
                _nonneg_int(bucket.get("out_atp", 0), "by_tag out_atp")
            for p in _PHASES:
                bucket = totals["by_phase"].get(p)
                if bucket is None:
                    totals["by_phase"][p] = {"cycles": 0, "in_atp": 0, "out_atp": 0}
                elif not isinstance(bucket, dict):
                    raise ValueError("invalid by_phase bucket")
                else:
                    _nonneg_int(bucket.get("cycles", 0), "by_phase cycles")
                    _nonneg_int(bucket.get("in_atp", 0), "by_phase in_atp")
                    _nonneg_int(bucket.get("out_atp", 0), "by_phase out_atp")

    def _load_raw(self):
        if not os.path.exists(self.log_file):
            return _empty_data()
        try:
            with open(self.log_file, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            self._normalize(data)
            return data
        except OSError:
            raise
        except (ValueError, TypeError, KeyError) as exc:
            self._quarantine(exc)
            return _empty_data()

    def _save(self, data):
        os.makedirs(self.log_dir, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix=".sigma_atp_", suffix=".tmp", dir=self.log_dir)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, self.log_file)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def _append_cycle(self, in_chars, out_chars, in_atp, out_atp, tag, phase):
        norm_tag = _norm_tag(tag)
        resolved_phase = classify_phase(norm_tag, phase)
        cycle = {
            "timestamp": _now_iso(),
            "tag": norm_tag,
            "phase": resolved_phase,
            "in_chars": in_chars,
            "out_chars": out_chars,
            "in_atp": in_atp,
            "out_atp": out_atp,
        }
        with self._lock:
            data = self._load_raw()
            data["history"].append(cycle)
            totals = data["totals"]
            totals["in_chars"] += in_chars
            totals["out_chars"] += out_chars
            totals["cycles"] += 1
            totals["in_atp"] += in_atp
            totals["out_atp"] += out_atp
            _bump(totals["by_tag"], norm_tag, in_atp, out_atp)
            _bump(totals["by_phase"], resolved_phase, in_atp, out_atp)
            self._save(data)
        return dict(cycle)

    def log_metabolism(self, input_text, output_text, tag="general", phase=None):
        """Record a cognitive cycle and update ATP stats."""
        s_in = str(input_text)
        s_out = str(output_text)
        in_atp = estimate_tokens(s_in, self.tokenizer)
        out_atp = estimate_tokens(s_out, self.tokenizer)
        return self._append_cycle(len(s_in), len(s_out), in_atp, out_atp, tag, phase)

    def log_reactive(self, input_text, output_text, tag="reactive"):
        """Record a synchronous reactive inference cycle (light reactions)."""
        return self.log_metabolism(input_text, output_text, tag=tag, phase="reactive")

    def log_autonomous(self, input_text, output_text, tag="autonomous"):
        """Record an asynchronous autonomous consolidation cycle (Calvin cycle)."""
        return self.log_metabolism(input_text, output_text, tag=tag, phase="autonomous")

    def log_counts(self, in_chars, out_chars, tag="general", phase=None):
        """Record a cycle from pre-counted character lengths (no text needed)."""
        if self.tokenizer is not None:
            raise ValueError("log_counts requires the default chars/4 estimator")
        in_chars = _nonneg_int(in_chars, "in_chars")
        out_chars = _nonneg_int(out_chars, "out_chars")
        return self._append_cycle(in_chars, out_chars, in_chars // 4, out_chars // 4, tag, phase)

    def get_history(self):
        """Return a copy of the recorded cycle history."""
        with self._lock:
            return [dict(c) for c in self._load_raw()["history"]]

    def get_atp_report(self):
        """Return totals, phase breakdown and tag breakdown."""
        with self._lock:
            data = self._load_raw()
        totals = data["totals"]
        history = data["history"]
        phases = totals["by_phase"]
        reactive = phases.get("reactive", {"in_atp": 0, "out_atp": 0})
        autonomous = phases.get("autonomous", {"in_atp": 0, "out_atp": 0})
        other = phases.get("other", {"in_atp": 0, "out_atp": 0})
        total_tokens = totals["in_atp"] + totals["out_atp"]
        aut_total = autonomous["in_atp"] + autonomous["out_atp"]
        share = round(aut_total * 100.0 / total_tokens, 1) if total_tokens else 0.0
        return {
            "Project": self.project_name,
            "Total Cycles": totals["cycles"],
            "Input ATP": totals["in_atp"],
            "Output ATP": totals["out_atp"],
            "Total Tokens": total_tokens,
            "Biomass (Bytes)": totals["in_chars"] + totals["out_chars"],
            "Reactive ATP": reactive["in_atp"] + reactive["out_atp"],
            "Autonomous ATP": aut_total,
            "Other ATP": other["in_atp"] + other["out_atp"],
            "Autonomous Share (%)": share,
            "Tags": {k: dict(v) for k, v in sorted(totals["by_tag"].items())},
            "Last Activity": history[-1].get("timestamp") if history else None,
        }


def format_report(report):
    """Format an ATP report as compact human-readable text."""
    tags = ", ".join(
        "%s=%d ATP/%dc" % (k, v["in_atp"] + v["out_atp"], v["cycles"])
        for k, v in report.get("Tags", {}).items()
    ) or "none"
    return "\n".join([
        "Sigma ATP Monitor v%s - %s" % (__version__, report["Project"]),
        "Cycles: %s | Input ATP: %s | Output ATP: %s | Total Tokens (ATP): %s" % (
            report["Total Cycles"], report["Input ATP"], report["Output ATP"], report["Total Tokens"]),
        "Reactive ATP: %s | Autonomous ATP: %s | Other ATP: %s | Autonomous share: %s%%" % (
            report["Reactive ATP"], report["Autonomous ATP"], report["Other ATP"], report["Autonomous Share (%)"]),
        "Biomass (chars): %s | Last activity: %s" % (report["Biomass (Bytes)"], report["Last Activity"] or "never"),
        "Tags: %s" % tags,
    ])


def run_selftest():
    """Run an offline self-test in a temporary directory."""
    with tempfile.TemporaryDirectory(prefix="sigma_atp_selftest_") as tmp:
        m = SigmaATPMonitor("Bootstrap", log_dir=tmp)
        c1 = m.log_metabolism("Hello Sigma", "Hello Sovereign! ATP Logged.")
        assert (c1["in_atp"], c1["out_atp"], c1["phase"]) == (2, 7, "other")
        m.log_reactive("a" * 40, "b" * 100)
        m.log_autonomous("c" * 80, "d" * 40)
        r = m.get_atp_report()
        assert r["Total Cycles"] == 3 and r["Total Tokens"] == 74
        assert (r["Reactive ATP"], r["Autonomous ATP"], r["Other ATP"]) == (35, 30, 9)
        assert SigmaATPMonitor("Bootstrap", log_dir=tmp).get_atp_report()["Total Tokens"] == 74
        evil = SigmaATPMonitor("../../escape", log_dir=tmp)
        assert os.path.dirname(evil.log_file) == os.path.abspath(tmp)
        return True


def build_parser():
    parser = argparse.ArgumentParser(
        prog="sigma_atp.py",
        description="Local-first ATP (token) metabolism tracker for LLM agents.",
    )
    sub = parser.add_subparsers(dest="command")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--project", default="SigmaProject", help="Project name (default: SigmaProject)")
    common.add_argument("--log-dir", default="logs", help="Directory for metabolism JSON logs (default: logs)")
    p_log = sub.add_parser("log", parents=[common], help="Log one cycle from character counts")
    p_log.add_argument("--tag", default="general", help="Cycle tag (e.g. reactive, autonomous, general)")
    p_log.add_argument("--phase", default=None, choices=list(_PHASES), help="Explicit phase override")
    p_log.add_argument("--in-chars", type=int, required=True, help="Input character count")
    p_log.add_argument("--out-chars", type=int, required=True, help="Output character count")
    p_log.add_argument("--json", action="store_true", dest="as_json", help="Print cycle as JSON")
    p_rep = sub.add_parser("report", parents=[common], help="Show the ATP report")
    p_rep.add_argument("--json", action="store_true", dest="as_json", help="Print report as JSON")
    sub.add_parser("selftest", help="Run an offline self-test in a temporary directory")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "selftest":
        run_selftest()
        print("SELFTEST OK")
        return 0
    if args.command == "log":
        monitor = SigmaATPMonitor(project_name=args.project, log_dir=args.log_dir)
        try:
            cycle = monitor.log_counts(args.in_chars, args.out_chars, tag=args.tag, phase=args.phase)
        except ValueError as exc:
            parser.error(str(exc))
        if args.as_json:
            print(json.dumps(cycle, indent=2, ensure_ascii=False))
        else:
            print("Logged %s cycle [%s]: %d ATP" % (cycle["phase"], cycle["tag"], cycle["in_atp"] + cycle["out_atp"]))
        return 0
    if args.command == "report":
        monitor = SigmaATPMonitor(project_name=args.project, log_dir=args.log_dir)
        report = monitor.get_atp_report()
        if args.as_json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(format_report(report))
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
