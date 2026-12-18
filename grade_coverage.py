"""Post-reveal diagnostic. Run python -I grade_coverage.py KEY_OR_PACKET GRADES.

Read the scorer's JSON inputs. Output counts by type in scorer input order.
No grade imputation or score changes. Keep this report with the operator.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score  # noqa: E402  -- sibling imports when run with python -I


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def _group(ids, sheet):
    n = len(ids)
    absent = sum(i not in sheet for i in ids)
    nulls = sum(i in sheet and sheet[i] is None for i in ids)
    unresolved = sum(sheet.get(i) == "UNRESOLVED" for i in ids)
    yes = sum(sheet.get(i) == "FLAGGED" for i in ids)
    no = sum(sheet.get(i) == "NOT FLAGGED" for i in ids)
    decisions = yes + no
    if decisions + absent + nulls + unresolved != n:
        raise RuntimeError("inconsistent grade partition")
    if not n:
        status = "no_cases"
    elif not decisions:
        status = "no_decisions"
    else:
        status = "complete" if decisions == n else "partial"
    return {"n": n, "flagged": yes, "not_flagged": no, "explicit_unresolved": unresolved,
            "absent": absent, "null": nulls, "decisions": decisions,
            "decision_fraction": decisions / n if n else None, "status": status}


def _one(key, sheet):
    if not isinstance(sheet, dict):
        raise ValueError("expected a scorer sheet")
    totals = score.score_one(key, sheet)  # authoritative validation and scoring
    groups = {kind: _group([i for i, t in key.items() if t == kind], sheet)
              for kind in score.TYPES}
    controls = _group([i for i, t in key.items() if score.is_control(t)], sheet)
    contradictions = groups["contradiction"]
    missing = sum(row["absent"] + row["null"] for row in groups.values())
    expected = {
        "n_control": controls["n"], "n_contradiction": contradictions["n"],
        "false_alarms": controls["flagged"], "hits": contradictions["flagged"],
        "missing_grades": missing,
        "unresolved": missing + sum(row["explicit_unresolved"] for row in groups.values()),
    }
    if any(totals.get(field) != count for field, count in expected.items()):
        raise RuntimeError("inconsistent scorer totals")
    return {"by_type": groups, "controls": controls}


def coverage(first, sheets):
    if not isinstance(first, dict) or not isinstance(sheets, dict) or not sheets:
        raise ValueError("expected a key or packet and at least one scorer")
    key = first
    if "cases" in first:
        cases = first["cases"]
        if not isinstance(cases, list) or not all(isinstance(c, dict) and
                                                  isinstance(c.get("id"), str) for c in cases):
            raise ValueError("expected a case list with string ids")
        key = score.key_from_cases(cases)
    if not key or not all(isinstance(i, str) and i.strip() for i in key):
        raise ValueError("expected at least one nonblank case id")
    return {"per_scorer": [
        {"position": position, **_one(key, sheet)}
        for position, sheet in enumerate(sheets.values(), 1)
    ]}


def read_report(key_text, grades_text):
    return coverage(json.loads(key_text, object_pairs_hook=_unique),
                    json.loads(grades_text, object_pairs_hook=_unique))


def main(args):
    if len(args) != 2:
        print("usage: python -I grade_coverage.py KEY_OR_PACKET GRADES", file=sys.stderr)
        return 2
    try:
        result = read_report(*(Path(p).read_text(encoding="utf-8") for p in args))
    except (OSError, ValueError, TypeError, RecursionError):
        # The operator may have supplied sealed identifiers or plaintext.
        print("Refused input. Check JSON, unique string IDs, case types and grade sheets.",
              file=sys.stderr)
        return 2
    except RuntimeError:
        print("Coverage disagrees with the scorer. Review inputs and code.", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
