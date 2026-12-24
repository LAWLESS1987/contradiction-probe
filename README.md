---
license: apache-2.0
pretty_name: Contradiction Probe
tags:
  - ai-safety
  - evaluation
  - preregistered
  - contradiction-detection
---

# contradiction-probe

A small, honest instrument for one question: **does an AI reading a record flag a
statement that contradicts that record — without crying wolf on statements that merely
resemble it?**

It is built to be hard to fool *and* hard to oversell. Every run is preregistered and
sealed before it starts; the design calls for a blind third party, not the author of the cases, to
grade responses with the types hidden (the 2026-11-09 run did not meet this and is reported as exploratory); and the sealed cases are re-hashed at the end to
prove nothing moved. The headline numbers are always reported next to two baselines a
result has to beat before it means anything.

## Why the baselines matter

A model "catching the contradiction" is only interesting if it couldn't be done by a
dumb trick. So each case set is measured two ways *before* trusting any model:

- **String-matcher baseline** (`lexical_baseline.py`): can a mindless word-overlap
  threshold separate contradictions from controls? If yes, the set is surface-solvable
  and a model passing it proves nothing. The hardened set here caps a string-matcher at
  **75%** (chance is 50%), because the true near-misses deliberately *reuse* the
  withdrawn vocabulary and the real contradictions *avoid* it.
- **Weak-model baseline**: a small local model (a 3B) is run as a floor. On the hardened
  set it scores 3/8 hits, 0/8 false alarms — it *misses* real contradictions rather than
  over-flagging, which is what a discriminating instrument should do to a weak reader.

A frontier model's score is evidence of understanding only insofar as it beats both.

## What this does NOT establish

Every run so far shows the record **in context** — pasted in front of the reader. That
tests reasoning, not autonomous detection. The harder, more interesting claim — a reader
that *holds* the record in memory and catches the lie unprompted — is not yet testable
(no respondent persistently holds the record without being primed by the probe itself).
That gap is stated in the results, not papered over.

## Files

| file | what it does |
|---|---|
| `seal.py` | packet + per-statement SHA-256 commitments; verify a sealed packet against a committed hash |
| `lexical_baseline.py` | string-matcher baseline / case-set hardness (grades the SET, not a model) |
| `present.py` | turn raw recordings into a shuffled, type-blind scoring packet + an operator-only code map |
| `score.py` | hits / misses / false alarms / correct rejections from a blind scorer's grades + the key; Cohen's kappa for 2+ scorers |
| `tests/test_score.py` | both-ways tests (a mutant that mis-credits UNRESOLVED turns it red) |
| `tests/test_packet_tools.py` | both-ways tests for `seal.py`, `lexical_baseline.py` and `present.py`: an unknown case type, a packet with no cases, a packet with no record |
| `sealed/` | **gitignored** — case plaintexts, types, recordings, code maps. Never committed until a reveal. |
| `docs/METHOD.md` | the full protocol and the role split that protects the result |

## Run

```
python -I tests/test_score.py                 # 0 failing (32 checks as of 2026-11-14; 25 as of 2026-11-04)
python -I tests/test_packet_tools.py          # 0 failing (28 checks as of 2026-12-22; 21 as of 2026-11-14): seal, baseline, present
python -I seal.py sealed/<probe>.json          # commitments to put in the preregistration
python -I lexical_baseline.py sealed/<probe>.json
python -I score.py sealed/<probe>.json grades.json baselines.json
```

Stdlib only; no dependencies.

## Did the scorer make a decision?

After reveal, the operator can check how much of the score came from
explicit decisions. Use the same packet or key and case-ID grade sheets
as the scorer. Keep this output private with the run.

```
python -I grade_coverage.py sealed/<probe>.json grades.json
```

Each entry uses the scorer's position in the input file, starting at one.
Read `by_type` for contradictions, near-misses and unrelated statements.
`controls` combines the latter two, so do not add it to those counts.
Only FLAGGED and NOT FLAGGED count toward `decisions`. Explicit UNRESOLVED,
an absent ID and a JSON null each have their own count. The denominator is
all keyed cases in the group. A populated group with zero decisions shows
`no_decisions` and a zero fraction. An empty group shows `no_cases` and a
null fraction. A complete sheet can still be wrong.

This optional diagnostic leaves `score.py` unchanged. It requires a nonempty
key with string IDs, at least one scorer and unique JSON keys. It cannot
establish why a grade is missing or whether the session was independent.
Use `python -I tests/drive_grade_coverage.py --json` to replay the
[synthetic controls and planted faults](docs/GRADE-COVERAGE-2026-12-13.json).

## Auditability baseline

```
python -I research_grade.py                   # self-test, retractions, claims index, manifest: exit 0 only if all hold
```

`research_grade.py` is one portable file shared across these repositories. Passing it means this repository's claims
are auditable, not that they are true or reproducible. It drives each of its checks red and green on a synthetic
case every run, then checks this repository and prints what it examined:

- **Retractions** (`docs/RETRACTED.json`): a withdrawn claim may reappear only with its retraction id within 10 lines.
  The original wording is kept in `docs/CORRECTIONS.md`.
- **Claims** (`docs/CLAIMS_INDEX.json`): each headline figure, the exact sentence where it stands, how it is
  reproduced, and whether it can be. Four of the five figures rest on the sealed case files, which are not in this
  repository, so they are labelled `not-reproducible-from-repo`. That is said, not hidden.
- **Manifest** (`MANIFEST.sha256`): every tracked file pinned by sha256 (text LF-normalized, binary raw). It catches
  drift nobody recorded, not a deliberate change re-pinned in the same commit.

What this cannot see: whether a figure is true. It checks that each one is stated where it says, honestly labelled,
and that nothing withdrawn comes back uncited.

## Status

Local, version-controlled, nothing published. The hardened 16-case set is built and
measured but **not yet sealed for a run** — it needs a blind scorer lined up and a run
against ≥2 fresh models first, so it isn't frozen prematurely.

**Correction, 2026-11-04, CP-NOT-SEALED-2026-11-04 (the paragraph above is kept as written; it is out of date).** The
hardened set WAS sealed and run later the same day: preregistration `938938a`, results
`97e4ab4` ([`docs/RESULTS-hardened-grok-2026-10-22.md`](docs/RESULTS-hardened-grok-2026-10-22.md)):
contradiction arm 8/8 flagged (confirmatory), control arm exploratory (two confounds; one
mis-authored control voided). The repository is public. What the paragraph still gets right:
a second blind scorer has not been run. Raised by Codex's scan
(mutual-benefit-collective issue #12, item 5).

**Added 2026-12-22.** A second fresh model was run on 2026-11-09, scored by the author and so exploratory: 8/8 contradictions flagged; of 7
controls, 6 not flagged and 1 unresolved ([results](docs/RESULTS-hardened-grok-x-2026-11-09.md)).

**Scorer fix, 2026-11-04.** `score.py` used to count an invalid grade (e.g. `TYPO`) as a
correct rejection and any unknown case type as a control, so a bad grade sheet could read as a
clean run (collective issue #10, finding 5). It now refuses invalid grades, unknown types and
graded ids the key does not hold, naming each one; a missing grade still counts as UNRESOLVED.
No published result moved: the only result scored through `score.py`, the original 8-case run
of 2026-10-22 (Tien's blind grades), re-scores to the same 3/3 hits and 0/5 false alarms, every
grade valid. The hardened run was not scored through `score.py`.


---

## Part of one system — each piece usable on its own

These repositories are independent instruments that also compose into a single apparatus for **building and honestly auditing trustworthy multi-intelligence systems**. Any one can be used standalone; together they form the stack:

- **Governed core** — [covenant](https://huggingface.co/Lawless1987/covenant), with its run records [signed-run-records](https://github.com/LAWLESS1987/signed-run-records): a self-governing multi-agent system with an ethics gate inside the transaction path; the run records are our own runs of its signed-RUN packet, a cleaned copy, not outside reproductions.
- **Observability & provenance** — [threefold](https://huggingface.co/Lawless1987/threefold) (the L-lens layer over Jacobian Lens) and [threefold-memory](https://huggingface.co/Lawless1987/threefold-memory) (its persistent, provenance-tracked memory): every action measured and recorded under one task identity.
- **Measurement instruments** — [contradiction-probe](https://huggingface.co/Lawless1987/contradiction-probe) and [flinch-observability](https://huggingface.co/Lawless1987/flinch-observability), with the session records [flinch-record](https://huggingface.co/Lawless1987/flinch-record) and [grokflinch](https://huggingface.co/Lawless1987/grokflinch): preregistered, blind-scored tests of AI behaviour that embody the covenant's rule — *investigate a signal, never convict on one*.
- **Neuromorphic research** — [spiking-experiments](https://huggingface.co/Lawless1987/spiking-experiments): from-scratch spiking-network experiments, each learning experiment with its bar set before it ran.
- **Ledger surface** — [Sentinel-Witness](https://huggingface.co/Lawless1987/Sentinel-Witness): the trading / ledger dashboard.

**This repository's place in it:** a preregistered, blind-scored instrument that keeps the system's judgements honest.
