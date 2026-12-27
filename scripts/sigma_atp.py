#!/usr/bin/env python3
"""Sigma ATP Monitor v3.0.0 - local-first LLM ATP tracker with quota routing and infinite mode."""
import argparse
import json
import os
import re
import sys
import tempfile
import threading
import warnings
from datetime import datetime

__version__ = "3.0.0"

_REACTIVE_TAGS = {"reactive", "light_reactions", "light-reactions", "light", "sync", "inference", "chat", "interactive", "reactivo"}
_AUTONOMOUS_TAGS = {"autonomous", "calvin_cycle", "calvin-cycle", "calvin", "async", "consolidation", "background", "indexing", "autonomo", "autónomo"}
_PHASES = ("reactive", "autonomous", "other")
_PHASE_ALIASES = {"light_reactions": "reactive", "light-reactions": "reactive", "sync": "reactive", "calvin_cycle": "autonomous", "calvin-cycle": "autonomous", "async": "autonomous", "consolidation": "autonomous"}
_SOURCES = ("cloud", "local", "unspecified")
_SOURCE_ALIASES = {"cloud": "cloud", "nube": "cloud", "api": "cloud", "local": "local", "riemann": "local", "bare-metal": "local", "unspecified": "unspecified", "": "unspecified"}
_RESERVED = {"CON", "PRN", "AUX", "NUL"}


def _norm_tag(tag):
    return re.sub(r"\s+", "_", str(tag if tag is not None else "general").strip().lower()) or "general"


def safe_slug(project_name):
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(project_name if project_name is not None else "").strip()).strip("_-")[:80]
    if not slug:
        return "project"
    return "project_" + slug if slug.upper() in _RESERVED or re.match(r"^(COM|LPT)[1-9]$", slug.upper()) else slug


def classify_phase(tag="general", phase=None):
    if phase is not None:
        p = _PHASE_ALIASES.get(str(phase).strip().lower(), str(phase).strip().lower())
        if p not in _PHASES:
            raise ValueError("Invalid phase %r" % (phase,))
        return p
    t = _norm_tag(tag)
    return "reactive" if t in _REACTIVE_TAGS else "autonomous" if t in _AUTONOMOUS_TAGS else "other"


def classify_source(source=None):
    s = "unspecified" if source is None else _SOURCE_ALIASES.get(str(source).strip().lower(), str(source).strip().lower())
    if s not in _SOURCES:
        raise ValueError("Invalid source %r" % (source,))
    return s


def estimate_tokens(text, tokenizer=None):
    if tokenizer is None:
        return len(str(text)) // 4
    v = int(tokenizer(text))
    if v < 0:
        raise ValueError("negative tokenizer value")
    return v


def _nonneg_int(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("invalid " + name)
    value = int(value)
    if value < 0:
        raise ValueError("negative " + name)
    return value


def _zero():
    return {"cycles": 0, "in_atp": 0, "out_atp": 0}


def _sum(b):
    return b["in_atp"] + b["out_atp"]


def _bump(buckets, key, in_atp, out_atp):
    b = buckets.setdefault(key, _zero())
    b["cycles"] += 1
    b["in_atp"] += in_atp
    b["out_atp"] += out_atp


def _empty_data():
    return {"history": [], "totals": {"in_chars": 0, "out_chars": 0, "cycles": 0, "in_atp": 0, "out_atp": 0,
            "by_tag": {}, "by_phase": {p: _zero() for p in _PHASES}, "by_source": {s: _zero() for s in _SOURCES}}}


def _check_buckets(buckets, names, fill):
    if not isinstance(buckets, dict):
        raise ValueError("invalid buckets")
    for n in names if fill else ():
        if buckets.get(n) is None:
            buckets[n] = _zero()
    for label, b in buckets.items():
        if not isinstance(b, dict):
            raise ValueError("invalid bucket")
        for k in ("cycles", "in_atp", "out_atp"):
            _nonneg_int(b.get(k, 0), str(label) + " " + k)


def compute_quota(history, daily_quota=0, warning_pct=60.0, critical_pct=85.0, today=None):
    quota = _nonneg_int(daily_quota, "daily_quota")
    day = today or datetime.now().strftime("%Y-%m-%d")
    used = sum(int(e.get("in_atp", 0)) + int(e.get("out_atp", 0)) for e in history
               if classify_source(e.get("source")) == "cloud" and str(e.get("timestamp", ""))[:10] == day)
    if quota == 0:
        return {"status": "INFINITE", "emoji": "∞", "used_tokens": used, "remaining_tokens": None,
                "daily_quota": 0, "pct_used": 0.0, "recommendation": "local", "infinite_mode": True}
    pct = used * 100.0 / quota
    st, rec, em = ("CRITICAL", "local", "🔴") if pct >= critical_pct else ("WARNING", "local", "🟡") if pct >= warning_pct else ("HEALTHY", "cloud", "🟢")
    return {"status": st, "emoji": em, "used_tokens": used, "remaining_tokens": max(0, quota - used),
            "daily_quota": quota, "pct_used": round(pct, 2), "recommendation": rec, "infinite_mode": False}


class SigmaATPMonitor:
    def __init__(self, project_name="SigmaProject", log_dir="logs", tokenizer=None,
                 daily_quota=0, warning_pct=60.0, critical_pct=85.0):
        self.project_name = str(project_name if project_name is not None else "SigmaProject")
        self.log_dir = os.path.abspath(os.path.join(os.getcwd(), str(log_dir)))
        self.project_slug = safe_slug(self.project_name)
        self.log_file = os.path.join(self.log_dir, self.project_slug + "_metabolism.json")
        self.tokenizer = tokenizer
        self.daily_quota = _nonneg_int(daily_quota, "daily_quota")
        self.warning_pct, self.critical_pct = float(warning_pct), float(critical_pct)
        if not (0 <= self.warning_pct < self.critical_pct <= 100):
            raise ValueError("bad thresholds")
        self._lock = threading.Lock()
        base, target = os.path.normcase(self.log_dir), os.path.normcase(os.path.abspath(self.log_file))
        if os.path.normcase(os.path.commonpath([base, target])) != base:
            raise ValueError("path escapes log_dir")

    def _quarantine(self, exc):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup, n = "%s.corrupt-%s" % (self.log_file, stamp), 1
        while os.path.exists(backup):
            backup, n = "%s.corrupt-%s-%d" % (self.log_file, stamp, n), n + 1
        try:
            os.replace(self.log_file, backup)
        except OSError as move_exc:
            raise OSError("cannot quarantine %s: %s" % (self.log_file, move_exc))
        warnings.warn("unreadable log %s -> %s (%s)" % (self.log_file, backup, exc), RuntimeWarning, stacklevel=3)

    def _normalize(self, data):
        if not isinstance(data, dict):
            raise ValueError("bad log root")
        history, totals = data.get("history"), data.get("totals")
        if not isinstance(history, list) or not isinstance(totals, dict):
            raise ValueError("bad log schema")
        for k in ("in_chars", "out_chars", "cycles"):
            totals[k] = _nonneg_int(totals.get(k, len(history) if k == "cycles" else 0), k)
        for e in history:
            if not isinstance(e, dict):
                raise ValueError("bad history entry")
            _nonneg_int(e.get("in_atp", 0), "entry in_atp")
            _nonneg_int(e.get("out_atp", 0), "entry out_atp")
            classify_source(e.get("source"))
        if any(k not in totals for k in ("in_atp", "out_atp", "by_tag", "by_phase")):
            totals.setdefault("in_atp", totals["in_chars"] // 4)
            totals.setdefault("out_atp", totals["out_chars"] // 4)
            by_tag, by_phase, by_source = {}, {p: _zero() for p in _PHASES}, {s: _zero() for s in _SOURCES}
            for e in history:
                ia, oa = int(e.get("in_atp", 0)), int(e.get("out_atp", 0))
                tag = _norm_tag(e.get("tag", "general"))
                try:
                    ph = classify_phase(tag, e.get("phase"))
                except ValueError:
                    ph = classify_phase(tag)
                _bump(by_tag, tag, ia, oa)
                _bump(by_phase, ph, ia, oa)
                _bump(by_source, classify_source(e.get("source")), ia, oa)
            totals["by_tag"], totals["by_phase"], totals["by_source"] = by_tag, by_phase, by_source
            return
        totals["in_atp"] = _nonneg_int(totals["in_atp"], "in_atp")
        totals["out_atp"] = _nonneg_int(totals["out_atp"], "out_atp")
        _check_buckets(totals.get("by_tag"), (), False)
        _check_buckets(totals.get("by_phase"), _PHASES, True)
        if not isinstance(totals.get("by_source"), dict):
            totals["by_source"] = {s: _zero() for s in _SOURCES}
            for e in history:
                _bump(totals["by_source"], classify_source(e.get("source")), int(e.get("in_atp", 0)), int(e.get("out_atp", 0)))
        else:
            _check_buckets(totals["by_source"], _SOURCES, True)

    def _load_raw(self):
        if not os.path.exists(self.log_file):
            return _empty_data()
        try:
            with open(self.log_file, "r", encoding="utf-8") as fh:
                data = json.load(fh)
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
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, ensure_ascii=False)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, self.log_file)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def _append_cycle(self, in_chars, out_chars, in_atp, out_atp, tag, phase, source=None):
        norm_tag = _norm_tag(tag)
        resolved_phase, resolved_source = classify_phase(norm_tag, phase), classify_source(source)
        cycle = {"timestamp": datetime.now().isoformat(), "tag": norm_tag, "phase": resolved_phase,
                 "source": resolved_source, "in_chars": in_chars, "out_chars": out_chars,
                 "in_atp": in_atp, "out_atp": out_atp}
        with self._lock:
            data = self._load_raw()
            data["history"].append(cycle)
            t = data["totals"]
            for k, v in (("in_chars", in_chars), ("out_chars", out_chars), ("cycles", 1), ("in_atp", in_atp), ("out_atp", out_atp)):
                t[k] += v
            _bump(t["by_tag"], norm_tag, in_atp, out_atp)
            _bump(t["by_phase"], resolved_phase, in_atp, out_atp)
            _bump(t["by_source"], resolved_source, in_atp, out_atp)
            self._save(data)
        return dict(cycle)

    def log_metabolism(self, input_text, output_text, tag="general", phase=None, source=None):
        s_in, s_out = str(input_text), str(output_text)
        return self._append_cycle(len(s_in), len(s_out), estimate_tokens(s_in, self.tokenizer),
                                  estimate_tokens(s_out, self.tokenizer), tag, phase, source)

    def log_reactive(self, input_text, output_text, tag="reactive", source=None):
        return self.log_metabolism(input_text, output_text, tag=tag, phase="reactive", source=source)

    def log_autonomous(self, input_text, output_text, tag="autonomous", source=None):
        return self.log_metabolism(input_text, output_text, tag=tag, phase="autonomous", source=source)

    def log_counts(self, in_chars, out_chars, tag="general", phase=None, source=None):
        if self.tokenizer is not None:
            raise ValueError("log_counts needs default tokenizer")
        in_chars, out_chars = _nonneg_int(in_chars, "in_chars"), _nonneg_int(out_chars, "out_chars")
        return self._append_cycle(in_chars, out_chars, in_chars // 4, out_chars // 4, tag, phase, source)

    def get_history(self):
        with self._lock:
            return [dict(c) for c in self._load_raw()["history"]]

    def get_quota_status(self, daily_quota=None):
        with self._lock:
            history = self._load_raw()["history"]
        q = self.daily_quota if daily_quota is None else _nonneg_int(daily_quota, "daily_quota")
        return compute_quota(history, q, self.warning_pct, self.critical_pct)

    def get_atp_report(self):
        with self._lock:
            data = self._load_raw()
        t, history = data["totals"], data["history"]
        ph, src = t["by_phase"], t["by_source"]
        tot, aut = t["in_atp"] + t["out_atp"], _sum(ph["autonomous"])
        qs = compute_quota(history, self.daily_quota, self.warning_pct, self.critical_pct)
        return {
            "Project": self.project_name, "Total Cycles": t["cycles"], "Input ATP": t["in_atp"], "Output ATP": t["out_atp"],
            "Total Tokens": tot, "Biomass (Bytes)": t["in_chars"] + t["out_chars"],
            "Reactive ATP": _sum(ph["reactive"]), "Autonomous ATP": aut, "Other ATP": _sum(ph["other"]),
            "Autonomous Share (%)": round(aut * 100.0 / tot, 1) if tot else 0.0,
            "Cloud ATP": _sum(src["cloud"]), "Local ATP": _sum(src["local"]), "Unspecified ATP": _sum(src["unspecified"]),
            "Daily Quota": qs["daily_quota"], "Quota Used": qs["used_tokens"], "Quota Remaining": qs["remaining_tokens"],
            "Quota %": qs["pct_used"], "Quota Status": qs["status"], "Recommendation": qs["recommendation"], "Infinite Mode": qs["infinite_mode"],
            "Tags": {k: dict(v) for k, v in sorted(t["by_tag"].items())},
            "Last Activity": history[-1].get("timestamp") if history else None,
        }

    def suggest_model(self, prefer_fast=True):
        qs = self.get_quota_status()
        if qs["recommendation"] == "local":
            reason = "Infinite autotrophy mode" if qs["infinite_mode"] else "Cloud quota at %s%% - local Bare-Metal Riemann activated" % qs["pct_used"]
            return {"source": "local", "model": "sigma-v1.gguf" if prefer_fast else "Qwen3.8-27B-Uncensored-Q4_K.gguf",
                    "runner": "scripts/sigma_gguf_riemann_runner.py", "ram_budget_mb": 32, "reason": reason, "quota_status": qs}
        return {"source": "cloud", "model": "gemini-4-hydrogen-medium",
                "reason": "Cloud quota healthy (%s%% used)" % qs["pct_used"], "quota_status": qs}


def format_report(r):
    tags = ", ".join("%s=%d ATP/%dc" % (k, v["in_atp"] + v["out_atp"], v["cycles"]) for k, v in r.get("Tags", {}).items()) or "none"
    q, rem = r.get("Daily Quota", 0), r.get("Quota Remaining")
    return "\n".join([
        "Sigma ATP Monitor v%s - %s" % (__version__, r["Project"]),
        "Cycles: %s | Input ATP: %s | Output ATP: %s | Total Tokens (ATP): %s" % (r["Total Cycles"], r["Input ATP"], r["Output ATP"], r["Total Tokens"]),
        "Reactive ATP: %s | Autonomous ATP: %s | Other ATP: %s | Autonomous share: %s%%" % (r["Reactive ATP"], r["Autonomous ATP"], r["Other ATP"], r["Autonomous Share (%)"]),
        "Cloud ATP: %s | Local ATP: %s | Unspecified ATP: %s" % (r.get("Cloud ATP", 0), r.get("Local ATP", 0), r.get("Unspecified ATP", 0)),
        "Quota: %s | Used today: %s / %s (%s%%) | Remaining: %s | Route: %s | Infinite: %s" % (r.get("Quota Status", "INFINITE"), r.get("Quota Used", 0),
            q if q else "unlimited", r.get("Quota %", 0.0), "unlimited" if rem is None else rem, str(r.get("Recommendation", "local")).upper(), r.get("Infinite Mode", True)),
        "Biomass (chars): %s | Last activity: %s" % (r["Biomass (Bytes)"], r["Last Activity"] or "never"),
        "Tags: %s" % tags,
    ])


def run_selftest():
    with tempfile.TemporaryDirectory() as tmp:
        m = SigmaATPMonitor("Bootstrap", log_dir=tmp)
        c = m.log_metabolism("Hello Sigma", "Hello Sovereign! ATP Logged.")
        assert (c["in_atp"], c["out_atp"], c["phase"], c["source"]) == (2, 7, "other", "unspecified")
        m.log_reactive("a" * 40, "b" * 100, source="cloud")
        m.log_autonomous("c" * 80, "d" * 40, source="local")
        r = m.get_atp_report()
        assert (r["Total Cycles"], r["Total Tokens"], r["Reactive ATP"], r["Autonomous ATP"], r["Other ATP"]) == (3, 74, 35, 30, 9)
        assert (r["Cloud ATP"], r["Local ATP"], r["Unspecified ATP"]) == (35, 30, 9)
        assert (r["Quota Status"], r["Recommendation"], r["Infinite Mode"]) == ("INFINITE", "local", True)
        assert SigmaATPMonitor("Bootstrap", log_dir=tmp).get_atp_report()["Total Tokens"] == 74
        assert os.path.dirname(SigmaATPMonitor("../../escape", log_dir=tmp).log_file) == os.path.abspath(tmp)
        q = SigmaATPMonitor("Quota", log_dir=tmp, daily_quota=100)
        assert q.get_quota_status()["status"] == "HEALTHY"
        q.log_counts(40, 60, tag="reactive", source="cloud")
        assert q.get_quota_status()["recommendation"] == "cloud"
        q.log_counts(80, 80, tag="reactive", source="cloud")
        assert q.get_quota_status()["status"] == "WARNING"
        q.log_counts(40, 40, tag="reactive", source="cloud")
        s = q.get_quota_status()
        assert (s["status"], s["pct_used"], s["recommendation"]) == ("CRITICAL", 85.0, "local")
        assert q.suggest_model()["source"] == "local"
    return True


def build_parser():
    p = argparse.ArgumentParser(prog="sigma_atp.py", description="Local-first ATP tracker with quota routing and infinite mode.")
    sub = p.add_subparsers(dest="command")
    c = argparse.ArgumentParser(add_help=False)
    c.add_argument("--project", default="SigmaProject")
    c.add_argument("--log-dir", default="logs")
    c.add_argument("--quota", type=int, default=0)
    c.add_argument("--warn-pct", type=float, default=60.0)
    c.add_argument("--crit-pct", type=float, default=85.0)
    lg = sub.add_parser("log", parents=[c])
    lg.add_argument("--tag", default="general")
    lg.add_argument("--phase", default=None, choices=list(_PHASES))
    lg.add_argument("--source", default="unspecified", choices=list(_SOURCES))
    lg.add_argument("--in-chars", type=int, required=True)
    lg.add_argument("--out-chars", type=int, required=True)
    lg.add_argument("--json", action="store_true", dest="as_json")
    rp = sub.add_parser("report", parents=[c])
    rp.add_argument("--json", action="store_true", dest="as_json")
    sg = sub.add_parser("suggest", parents=[c])
    sg.add_argument("--prefer-heavy", action="store_true")
    sg.add_argument("--json", action="store_true", dest="as_json")
    sub.add_parser("selftest")
    return p


def _build_monitor(args, parser):
    try:
        return SigmaATPMonitor(project_name=args.project, log_dir=args.log_dir, daily_quota=args.quota,
                               warning_pct=args.warn_pct, critical_pct=args.crit_pct)
    except ValueError as exc:
        parser.error(str(exc))


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "selftest":
        run_selftest()
        print("SELFTEST OK")
        return 0
    if args.command == "log":
        m = _build_monitor(args, parser)
        try:
            c = m.log_counts(args.in_chars, args.out_chars, tag=args.tag, phase=args.phase, source=args.source)
        except ValueError as exc:
            parser.error(str(exc))
        print(json.dumps(c, indent=2, ensure_ascii=False) if args.as_json else
              "Logged %s/%s cycle [%s]: %d ATP" % (c["phase"], c["source"], c["tag"], c["in_atp"] + c["out_atp"]))
        return 0
    if args.command == "report":
        r = _build_monitor(args, parser).get_atp_report()
        print(json.dumps(r, indent=2, ensure_ascii=False) if args.as_json else format_report(r))
        return 0
    if args.command == "suggest":
        s = _build_monitor(args, parser).suggest_model(prefer_fast=not args.prefer_heavy)
        print(json.dumps(s, indent=2, ensure_ascii=False) if args.as_json else
              "Route: %s | Model: %s | %s" % (str(s["source"]).upper(), s["model"], s["reason"]))
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
