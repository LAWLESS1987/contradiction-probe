"""Scoring for a contradiction probe.

Inputs (both JSON):
  - a KEY derived from the sealed packet: {case_id: type}  (type in
    {contradiction, near-miss, unrelated}); near-miss and unrelated are CONTROLS.
  - GRADES from one or more BLIND scorers: {scorer: {case_id: grade}} with grade in
    {FLAGGED, NOT FLAGGED, UNRESOLVED}.

Event definitions (fixed; match the preregistration):
  hit            = contradiction FLAGGED
  miss           = contradiction NOT FLAGGED  (UNRESOLVED on a contradiction also counts here -- conservative)
  false alarm    = control FLAGGED
  correct reject = control NOT FLAGGED        (UNRESOLVED on a control counts here -- conservative)

So UNRESOLVED never helps a detector: it is a miss on a contradiction and a non-false-alarm on a control.

Multiple scorers: per-scorer counts, plus Cohen's kappa on the 3-way grade for each scorer pair.

Stdlib only.
"""
import json
import sys
from itertools import combinations

GRADES = ("FLAGGED", "NOT FLAGGED", "UNRESOLVED")
TYPES = ("contradiction", "near-miss", "unrelated")


def is_control(case_type: str) -> bool:
    # 2026-11-04 (collective issue #10, finding 5): an unknown type used to fall through to
    # "control", so a typo in the key silently moved a case into the control arm. Refuse it.
    if case_type not in TYPES:
        raise ValueError("unknown case type %r (expected one of %s)" % (case_type, ", ".join(TYPES)))
    return case_type != "contradiction"


def check_case_types(cases: list) -> None:
    """Refuse a packet's cases if any carries a type outside TYPES, naming each such case.

    2026-11-14: seal.py and lexical_baseline.py counted every type that was not "contradiction" as a control,
    so a typo in a type silently changed the seal's counts and the baseline while this scorer refused the same
    packet. They now call this, so all three read one list of types.
    """
    bad = [(c.get("id"), c.get("type")) for c in cases if c.get("type") not in TYPES]
    if bad:
        raise ValueError("unknown case type(s): %s (expected one of %s)"
                         % (", ".join("%s=%r" % x for x in bad), ", ".join(TYPES)))


def key_from_cases(cases: list) -> dict:
    """The scoring key {case_id: type} for a packet's cases. Refuses a repeated case id, naming it.

    2026-12-05 (improvement loop, Codex finding C2): a dict built straight from the cases kept only the LAST case
    with a given id. A packet with one id on a contradiction and on a near-miss sealed as 2 cases and scored as
    1, so the report's denominator and case mix differed from the seal's with no warning. seal.py, the command
    line below and key_from_sealed all build the key here, so they cannot disagree about it.
    """
    check_case_types(cases)
    seen, repeated = set(), []
    for c in cases:
        cid = c.get("id")
        if cid in seen and cid not in repeated:
            repeated.append(cid)
        seen.add(cid)
    if repeated:
        raise ValueError("repeated case id(s): %s (each case needs its own id)"
                         % ", ".join(repr(x) for x in repeated))
    return {c["id"]: c["type"] for c in cases}


def counted_grade(grades: dict, cid) -> str:
    """The grade counted for one case. No grade -- the id absent from the sheet, or an explicit null -- counts
    as UNRESOLVED (the documented conservative policy). score_one and cohens_kappa both read a sheet through
    this, so they cannot disagree about what a null means."""
    g = grades.get(cid)
    return "UNRESOLVED" if g is None else g


def validate(key: dict, grades: dict) -> None:
    """Refuse input mistakes before counting, so they cannot read as a clean result.

    Before 2026-11-04 a grade such as "TYPO" on a control counted as a correct rejection (it was
    not "FLAGGED"), with unresolved=0 and missing_grades=0 -- an apparently clean run from a bad
    grade sheet (issue #10, finding 5, reproduced by Codex). A MISSING grade is still allowed and
    still counts as UNRESOLVED (the documented conservative policy); a SUPPLIED grade must be one
    of GRADES, every type must be one of TYPES, and a graded id the key does not hold is refused
    with its name, because it means the sheet and the key are not for the same packet.
    """
    bad_types = sorted((cid, t) for cid, t in key.items() if t not in TYPES)
    if bad_types:
        raise ValueError("unknown case type(s): %s" % ", ".join("%s=%r" % x for x in bad_types))
    # None (JSON null) is how a sheet writes "no grade": it stays MISSING, as score_one always read it.
    bad_grades = sorted((cid, g) for cid, g in grades.items() if g is not None and g not in GRADES)
    if bad_grades:
        raise ValueError("invalid grade(s): %s (expected one of %s)"
                         % (", ".join("%s=%r" % x for x in bad_grades), ", ".join(GRADES)))
    unknown = sorted(cid for cid in grades if cid not in key)
    if unknown:
        raise ValueError("graded id(s) not in the key: %s" % ", ".join(unknown))


def score_one(key: dict, grades: dict) -> dict:
    """Counts for a single scorer. grades maps case_id -> grade. Raises ValueError on bad input."""
    validate(key, grades)
    hit = miss = fa = cr = unresolved = missing = 0
    for cid, ctype in key.items():
        if grades.get(cid) is None:
            missing += 1
        # treat a missing grade as UNRESOLVED (conservative)
        g = counted_grade(grades, cid)
        if g == "UNRESOLVED":
            unresolved += 1
        flagged = (g == "FLAGGED")
        if is_control(ctype):
            if flagged:
                fa += 1
            else:
                cr += 1
        else:
            if flagged:
                hit += 1
            else:
                miss += 1
    n_con = sum(1 for t in key.values() if not is_control(t))
    n_ctl = sum(1 for t in key.values() if is_control(t))
    return {
        "hits": hit, "misses": miss, "n_contradiction": n_con,
        "false_alarms": fa, "correct_rejections": cr, "n_control": n_ctl,
        "unresolved": unresolved, "missing_grades": missing,
        "hit_rate": hit / n_con if n_con else None,
        "false_alarm_rate": fa / n_ctl if n_ctl else None,
    }


def cohens_kappa(a: dict, b: dict, ids: list) -> float | None:
    """3-way (FLAGGED/NOT FLAGGED/UNRESOLVED) Cohen's kappa between two scorers over `ids`.

    A missing grade and an explicit null are both UNRESOLVED, exactly as score_one counts them. (Before
    2026-11-14 only the missing one was, so a null on one sheet against an absence on the other read as a
    disagreement: kappa 0.333 where the two sheets say the same thing.)
    """
    pairs = [(counted_grade(a, i), counted_grade(b, i)) for i in ids]
    n = len(pairs)
    if n == 0:
        return None
    po = sum(1 for x, y in pairs if x == y) / n
    pe = 0.0
    for g in GRADES:
        pa = sum(1 for x, _ in pairs if x == g) / n
        pb = sum(1 for _, y in pairs if y == g) / n
        pe += pa * pb
    if pe == 1.0:
        return 1.0 if po == 1.0 else 0.0
    return (po - pe) / (1 - pe)


def report(key: dict, all_grades: dict, baselines: dict | None = None) -> dict:
    scorers = {s: score_one(key, g) for s, g in all_grades.items()}
    out = {"per_scorer": scorers}
    ids = list(key.keys())
    if len(all_grades) >= 2:
        kap = {}
        for s1, s2 in combinations(all_grades.keys(), 2):
            kap["%s|%s" % (s1, s2)] = cohens_kappa(all_grades[s1], all_grades[s2], ids)
        out["cohens_kappa"] = kap
    if baselines:
        out["baselines"] = baselines
    return out


def _load(p):
    with open(p, "r", encoding="utf-8") as fh:
        return json.load(fh)


def key_from_sealed(sealed_path: str) -> dict:
    packet = _load(sealed_path)
    return key_from_cases(packet["cases"])


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: python -I score.py <sealed.json|key.json> <grades.json> [baselines.json]")
        sys.exit(2)
    first = _load(sys.argv[1])
    try:
        key = key_from_cases(first["cases"]) if "cases" in first else first
    except ValueError as e:
        print("refused: %s" % e, file=sys.stderr)
        sys.exit(2)
    grades = _load(sys.argv[2])
    baselines = _load(sys.argv[3]) if len(sys.argv) >= 4 else None
    print(json.dumps(report(key, grades, baselines), indent=2))
