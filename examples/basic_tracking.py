import os
import sys

# Add parent directory to path to import sigma_atp
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sigma_atp import SigmaATPMonitor


def main():
    # 1. Initialize the Metabolic Tracker
    monitor = SigmaATPMonitor(project_name="CommunityTest")

    print("[*] Simulating AI Metabolic Cycles...")

    # 2. Reactive inference (light reactions) and autonomous consolidation (Calvin cycle)
    prompt = "Design a sovereign energy system based on photosynthesis."
    response = "The system would use high-efficiency solar cells as digital chloroplasts..."
    reactive = monitor.log_reactive(prompt, response)

    raw_data = "unstructured telemetry and observations " * 6
    structured_ki = "Synthesized knowledge item: solar chloroplast architecture."
    autonomous = monitor.log_autonomous(raw_data, structured_ki)

    # Legacy tag-based call still works (e.g. general / security_audit)
    audit = monitor.log_metabolism("health probe", "all systems nominal", tag="system_health")

    print("[+] Reactive ATP: %d | Autonomous ATP: %d | System health ATP: %d" % (
        reactive["in_atp"] + reactive["out_atp"],
        autonomous["in_atp"] + autonomous["out_atp"],
        audit["in_atp"] + audit["out_atp"],
    ))

    # 3. Generate Report
    report = monitor.get_atp_report()
    print("\n--- METABOLIC REPORT ---")
    for key, value in report.items():
        print("%s: %s" % (key, value))


if __name__ == "__main__":
    main()
