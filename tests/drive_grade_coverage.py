"""Replay synthetic checks against faulty in-memory reports. No file edits."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_grade_coverage as suite  # noqa: E402


def replay():
    baseline = suite.run()
    original = suite.gc._one
    mutations = []

    def broken(key, sheet):
        result = original(key, sheet)
        controls = result["controls"]
        if label == "absent as null":
            controls["null"] += controls["absent"]
            controls["absent"] = 0
        elif label == "pool near-misses":
            result["by_type"]["near-miss"] = controls.copy()
        elif label == "unresolved as decisions":
            controls["decisions"] += controls["explicit_unresolved"]
        elif label == "all-null as complete" and controls["null"] == controls["n"] > 0:
            controls["status"] = "complete"
        return result

    for label, required in [("absent as null", "absent"),
                            ("pool near-misses", "near-misses"),
                            ("unresolved as decisions", "all unresolved controls"),
                            ("all-null as complete", "all null controls")]:
        with patch.object(suite.gc, "_one", broken):
            failures = [row["case"] for row in suite.run()["rows"] if not row["pass"]]
        mutations.append({"fault": label, "required_failure": required,
                          "observed_failures": failures, "pass": required in failures})
    return {"baseline": baseline, "mutations": mutations, "restored": baseline == suite.run()}


if __name__ == "__main__":
    result = replay()
    rows = result["baseline"]["rows"] + result["mutations"]
    flags = [row["pass"] for row in rows] + [result["restored"]]
    if "--json" in sys.argv:
        print(json.dumps(result, indent=1))
    else:
        for fault in result["mutations"]:
            print(fault["fault"], "->", fault["observed_failures"])
        print(f"{sum(flags)}/{len(flags)} passed")
    raise SystemExit(0 if all(flags) else 1)
