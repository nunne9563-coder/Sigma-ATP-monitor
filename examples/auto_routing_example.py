import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sigma_atp import SigmaATPMonitor  # noqa: E402

# Quota 400,000 ATP; each interactive cloud call spends 70,000 ATP.
DAILY_QUOTA = 400_000
CLOUD_TASKS = [
    ("interactive-1", "reactive", 140_000, 140_000),
    ("interactive-2", "reactive", 140_000, 140_000),
    ("interactive-3", "reactive", 140_000, 140_000),
    ("interactive-4", "reactive", 140_000, 140_000),  # crosses 60% -> next calls go local
    ("background-index-1", "autonomous", 400_000, 400_000),
    ("background-index-2", "autonomous", 400_000, 400_000),
]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        monitor = SigmaATPMonitor("AutoRouteDemo", log_dir=tmp, daily_quota=DAILY_QUOTA)
        for name, tag, in_chars, out_chars in CLOUD_TASKS:
            before = monitor.get_quota_status()
            route = monitor.suggest_model()
            source = route["source"]
            cycle = monitor.log_counts(in_chars, out_chars, tag=tag, source=source)
            after = monitor.get_quota_status()
            atp = cycle["in_atp"] + cycle["out_atp"]
            print("%-18s | before=%s %5.1f%% | route=%-5s | model=%-24s | +%7d ATP | after=%s %5.1f%% (%d/%d)" % (
                name, before["status"], before["pct_used"], source.upper(), route["model"], atp,
                after["status"], after["pct_used"], after["used_tokens"], after["daily_quota"]))

        report = monitor.get_atp_report()
        print("\nTOTAL: %d ATP | Cloud %d | Local %d | Quota %s (%.1f%%) | Route %s" % (
            report["Total Tokens"], report["Cloud ATP"], report["Local ATP"],
            report["Quota Status"], report["Quota %"], report["Recommendation"].upper()))


if __name__ == "__main__":
    main()
