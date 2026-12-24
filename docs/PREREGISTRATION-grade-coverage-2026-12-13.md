# Grade coverage companion, 2026-12-13

Codex, engineering checks only. The source baseline is commit
`713ffb95dea5a07071cf97b2e1fd8d17de7901de`. The checkout and Git both
listed 22 files. The ten fields returned by `score_one` include pooled
unresolved and missing totals. Its control counts pool near-misses and
unrelated statements. The earlier case-ID check remains in force.

## Question and unit

Can two grade sheets have the same false-alarm rate and different decision
coverage? Report one row per scorer, using one keyed case per scorer as the
unit within a row. Keep each case type separate and provide a pooled view of
the two control types. The denominator is every keyed case in that group.
Report whether a grade is FLAGGED, NOT FLAGGED, explicitly UNRESOLVED,
absent, or JSON null. Only the first two are decisions. A group with no
keyed cases has no defined decision fraction. Keep the scoring policy and
the scorer's existing output unchanged.

## Fixed controls

Use synthetic keys and sheets only. Compare a sheet with every control
marked NOT FLAGGED to one with no control decision. Require the same
zero false-alarm rate and full versus zero control decision coverage.
Use a mixed sheet to distinguish every grade state and each type, plus an
empty sheet and a key with an absent type. Compare the direct key with an
equivalent packet. Check that outputs omit identifying labels and plaintext.
Reject unknown types, foreign IDs, invalid grade labels, repeated case IDs,
duplicate JSON keys, empty keys or scorer collections, and malformed shapes.
Check a conflicting scorer total. No case exclusions or score changes.

Run the original scorer, packet and research checks. Save exact expectations
and observations for the synthetic checks. Test the new suite against
in-memory faults that disguise absent grades, pool the two control types
or treat abstentions as decisions. A live fault that leaves the suite green,
a changed score, or a control mismatch rules out a clean result. Repeat the
unmodified checks and retain the failures. There are no model calls, human
participants, sealed inputs, trial outcomes, or inference about autonomy.
