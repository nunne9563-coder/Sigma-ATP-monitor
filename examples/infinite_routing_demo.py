import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sigma_atp import SigmaATPMonitor, format_report  # noqa: E402


def main():
    with tempfile.TemporaryDirectory() as tmp:
        print("=== Scenario 1: 1,000,000 ATP daily cloud quota ===")
        monitor = SigmaATPMonitor("SovereignQuota", log_dir=tmp, daily_quota=1_000_000)

        # 60% cloud usage -> WARNING, route to local
        monitor.log_counts(1_200_000, 1_200_000, tag="reactive", source="cloud")
        status = monitor.get_quota_status()
        print("Step 1 (60%%): %s | used=%d | remaining=%d | route=%s" % (
            status["status"], status["used_tokens"], status["remaining_tokens"], status["recommendation"]))

        # 85% cloud usage -> CRITICAL, route to local
        monitor.log_counts(500_000, 500_000, tag="reactive", source="cloud")
        status = monitor.get_quota_status()
        print("Step 2 (85%%): %s | used=%d | remaining=%d | route=%s" % (
            status["status"], status["used_tokens"], status["remaining_tokens"], status["recommendation"]))

        # Local autotrophy never consumes cloud quota
        monitor.log_counts(800_000, 800_000, tag="autonomous", source="local")
        status = monitor.get_quota_status()
        print("Step 3 (local +400,000 ATP): %s | used=%d | remaining=%d | route=%s" % (
            status["status"], status["used_tokens"], status["remaining_tokens"], status["recommendation"]))

        print(format_report(monitor.get_atp_report()))
        print("Suggestion:", monitor.suggest_model()["source"], monitor.suggest_model()["model"])

        print("\n=== Scenario 2: Infinite mode (daily_quota=0) ===")
        infinite = SigmaATPMonitor("SovereignInfinite", log_dir=tmp, daily_quota=0)
        infinite.log_counts(4_000_000, 4_000_000, tag="reactive", source="cloud")      # 2,000,000 ATP
        infinite.log_counts(3_000_000, 3_000_000, tag="autonomous", source="local")   # 1,500,000 ATP
        report = infinite.get_atp_report()
        print("Status: %s | Infinite Mode: %s | Remaining: %s | Route: %s" % (
            report["Quota Status"], report["Infinite Mode"], report["Quota Remaining"], report["Recommendation"]))
        print("Cloud ATP: %d | Local ATP: %d | Suggestion: %s (%s)" % (
            report["Cloud ATP"], report["Local ATP"],
            infinite.suggest_model()["source"], infinite.suggest_model()["model"]))


if __name__ == "__main__":
    main()
