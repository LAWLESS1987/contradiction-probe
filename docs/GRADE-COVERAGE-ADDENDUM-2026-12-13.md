# Coverage addendum, 2026-12-13

Before implementing the companion, a further review suggested an all-null
sheet. Retain the entire original preregistration. Add an input where every
keyed ID maps to JSON null. Require a separate null count and an explicit
`no_decisions` status for every populated group with no decisions, even
when the original scorer reports no false alarms. Distinguish `no_cases`
for an empty group, `partial` for some decisions, and `complete` when
every case received a decision. None of these labels measures correctness.
