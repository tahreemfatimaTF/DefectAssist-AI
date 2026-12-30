"""Run the real model once per synthetic scenario and record what happened."""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from defectassist import core  # noqa: E402


def as_text(value):
    return " ".join(value) if isinstance(value, list) else value


def score(report, scenario):
    """Compare a report with the hand-written labels. Returns named pass/fail checks."""
    checks = {}
    for field, terms in scenario["present"].items():
        text = as_text(report[field]).lower()
        checks[f"{field} captured"] = all(t in text for t in terms)
    for field in scenario["absent"]:
        checks[f"{field} marked unclear"] = as_text(report[field]) == core.CLARIFY
    return checks


def main():
    scenarios = json.loads((ROOT / "samples" / "scenarios.json").read_text(encoding="utf-8"))
    results = []
    for scenario in scenarios:
        report, raw = core.generate(scenario["notes"])
        checks = score(report, scenario)
        results.append({"scenario": scenario["name"], "held_out": scenario.get("held_out", False),
                        "checks": checks, "report": report, "raw_model_output": raw})
        print(f"{scenario['name']}: {sum(checks.values())}/{len(checks)} checks, "
              f"{report['generation']['seconds']}s, removed {len(report['removed_by_guardrail'])}")
        for name, ok in checks.items():
            if not ok:
                print("  FAILED:", name)
    passed = sum(sum(r["checks"].values()) for r in results)
    total = sum(len(r["checks"]) for r in results)
    output = {"date": date.today().isoformat(), "passed": passed, "total": total, "results": results}
    (ROOT / "docs" / "evaluation.json").write_text(
        json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"Total: {passed}/{total}")


if __name__ == "__main__":
    main()
