"""Synthetic controls, no sealed files. Run python -I tests/test_grade_coverage.py."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import grade_coverage as gc  # noqa: E402
import score  # noqa: E402

F, N, U = "FLAGGED", "NOT FLAGGED", "UNRESOLVED"
C, M, T = "contradiction", "near-miss", "unrelated"
KEY = {"a": C, "b": C, "c": M, "d": M, "e": M, "f": M, "g": T, "h": T, "i": T}
MIX = {"a": F, "b": U, "c": N, "d": U, "e": None, "g": F, "h": N, "i": None}
SHEETS = {"first": {i: N for i in KEY}, "second": {}, "third": MIX,
          "fourth": dict.fromkeys(KEY), "fifth": dict.fromkeys(KEY, U)}


def run():
    rows = []

    def check(label, expected, actual):
        rows.append({"case": label, "expected": expected, "observed": actual,
                     "pass": expected == actual})

    report = gc.coverage(KEY, SHEETS)
    entries = report["per_scorer"]
    check("order", [1, 2, 3, 4, 5], [r["position"] for r in entries])
    check("same unchanged false-alarm rates", [0.0, 0.0],
          [score.score_one(KEY, SHEETS[name])["false_alarm_rate"] for name in ("first", "second")])
    fields = ("n", "flagged", "not_flagged", "explicit_unresolved", "absent",
              "null", "decisions", "decision_fraction", "status")

    def group(name, item, expected):
        check(name, expected, [item[k] for k in fields])

    group("decided", entries[0]["controls"], [7, 0, 7, 0, 0, 0, 7, 1, "complete"])
    group("absent", entries[1]["controls"], [7, 0, 0, 0, 7, 0, 0, 0, "no_decisions"])
    group("mixed", entries[2]["controls"], [7, 1, 2, 1, 1, 2, 3, 3/7, "partial"])
    group("contradictions", entries[2]["by_type"][C], [2, 1, 0, 1, 0, 0, 1, 0.5, "partial"])
    group("near-misses", entries[2]["by_type"][M], [4, 0, 1, 1, 1, 1, 1, 0.25, "partial"])
    group("unrelated", entries[2]["by_type"][T], [3, 1, 1, 0, 0, 1, 2, 2/3, "partial"])
    for kind, n in [(C, 2), (M, 4), (T, 3), ("controls", 7)]:
        for index, label, counts in [(3, "all null", [0, 0, n]), (4, "all unresolved", [n, 0, 0])]:
            entry = entries[index]
            item = entry["controls"] if kind == "controls" else entry["by_type"][kind]
            group(label + " " + kind, item, [n, 0, 0, *counts, 0, 0, "no_decisions"])
    single = gc.coverage({"x": C}, {"one": {"x": F}})["per_scorer"][0]
    group("no controls", single["controls"], [0, 0, 0, 0, 0, 0, 0, None, "no_cases"])

    # Exercise the CLI with in-memory file contents, including the refusal path.
    def cli(key_json, grades_json):
        out, err = StringIO(), StringIO()
        with patch.object(Path, "read_text", side_effect=[key_json, grades_json]):
            with redirect_stdout(out), redirect_stderr(err):
                status = gc.main(["key", "grades"])
        return status, out.getvalue(), err.getvalue()

    packet = {"cases": [{"id": i, "type": t, "statement": "sensitive_text"} for i, t in KEY.items()]}
    status, out, err = cli(json.dumps(packet), json.dumps(SHEETS))
    check("packet CLI equals direct key", True, status == 0 and not err and json.loads(out) == report)
    status, out, err = cli('{"sensitive_case":"near-miss"}', '{"sensitive_name":{}}')
    check("no labels or text", True, status == 0 and "sensitive_" not in out + err)
    valid = '{"a":"contradiction"}'
    sheet = '{"one":{}}'
    for name, k, s in [
        ("invalid type", '{"a":"mistake"}', sheet),
        ("unknown id", valid, '{"one":{"sensitive_id":"FLAGGED"}}'),
        ("invalid grade", valid, '{"one":{"a":"sensitive_grade"}}'),
        ("packet duplicate", json.dumps({"cases": [{"id": "a", "type": C}] * 2}), sheet),
        ("duplicate id", '{"a":"contradiction","a":"near-miss"}', sheet),
        ("duplicate scorer", valid, '{"one":{},"one":{}}'),
        ("duplicate grade", valid, '{"one":{"a":null,"a":"FLAGGED"}}'),
        ("empty key", '{}', sheet), ("empty scorer list", valid, '{}'),
        ("invalid shape", valid, '{"one":[]}'), ("invalid case", '{"cases":[{}]}', sheet),
        ("numeric case", '{"cases":[{"id":1,"type":"near-miss"}]}', sheet),
        ("malformed JSON", valid, '{'),
    ]:
        status, out, err = cli(k, s)
        check(name, [2, "", True], [status, out, bool(err) and "sensitive_" not in err])
    wrong = dict(score.score_one({"a": C}, {}), missing_grades=0)
    with patch.object(score, "score_one", return_value=wrong):
        status, out, err = cli(valid, sheet)
    check("inconsistent scorer", [1, "", True], [status, out, bool(err)])
    return {"group_fields": fields, "key": KEY, "sheets": SHEETS, "rows": rows}


if __name__ == "__main__":
    result = run()
    failures = [row for row in result["rows"] if not row["pass"]]
    total = len(result["rows"])
    if "--json" in sys.argv:
        print(json.dumps(result, separators=(",", ":")))
    else:
        for row in failures:
            print("FAIL", row)
        print(f"{total - len(failures)}/{total} passed")
    raise SystemExit(1 if failures or not total else 0)
