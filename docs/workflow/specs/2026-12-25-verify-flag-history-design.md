# Repeated flags, same-second history and failed flag clears (issue #103)

Amends [ADR 0008](../../adr/0008-semantic-scenario-verifier.md) with a dated note.

## Problem

`verify` gives a wrong answer in three cases a valid scenario can declare: it expects a history
row for a flag set to the status it already holds, it expects two rows where Bugzilla joined two
same-second writes into one, and it never checks that a cleared flag is gone.

## What Bugzilla does

Read from Bugzilla at `644c66f4`, the fixture's pinned revision.

- `Bug::get_activity` reads rows `ORDER BY bug_when, comment_id`, so same-second rows have no fixed
  order. It joins a row to the previous one when both have the same actor, second, field, comment
  and attachment. A row of another field between them keeps them apart.
- `Util::join_activity_entries` joins the removed values and the added values separately. An empty
  first value vanishes. Otherwise the separator is `, ` for `dependson` and `blocked`, and a space
  for the other fields compared here, so `review+` then an empty value gives `review+ `.
- `Flag::_validate` keeps the setter when neither status nor requestee changes, so the flag
  snapshots are equal and no row is written, whoever repeats the set. The requestee joins the CC
  list only when the requestee changed.

## Design

**Fold (`expected.py`).**

- A flag set to its held status and requestee changes nothing: no history row, no CC addition.
- A clear leaves an `ExpectedFlag` with status `X`, which `checks._matches` already compares. A
  later set replaces it. A clear of a flag that is not set expects no row and still expects absence.
- `ExpectedChange` gains two fields:
  - `removed`: the text a flag or custom field write, or a cleared resolution, took away. An empty
    added value can vanish when Bugzilla joins it, so the old value is the only evidence of it.
  - `implied`: a row Bugzilla may write beside a declared one. It can explain part of a joined
    record, is never asserted and may be absent. The fold records five: the requestee's CC row; the
    resolution cleared by a status change; the status and resolution a duplicate marking drives; the
    CC row for the duplicate's reporter on the bug it duplicates, when the reporters differ; and a
    removal-only `cc`, `keywords` or `groups` write.
- For `depends_on` and `blocks`, whose ids are generated, `value` is the number of ids added.
- A bug whose history holds only implied changes folds to an empty history, so it causes no read.

**Check (`checks.py`).** For each actor and field, the expected changes are one sequence in
declaration order. The records are grouped by second. A run of consecutive changes accounts for one
second in either of two ways:

1. Each declared change has its own record there, compared as today. A clear's record must also
   show the cleared text as its old value.
2. The run has two or more changes and the second's records, taken together, hold every declared
   change's words and `removed` words. Added words beyond those must belong to the run's implied
   changes. Words are split on spaces and commas, so neither row order nor the separator matters. An
   id count, or a value the fold leaves open, stands for that many (or one) unknown words.

The assignment that leaves the fewest declared changes unexplained is chosen, and each one left is a
divergence with today's message, counting the unexplained ones as not observed.

**Order.** A joined record breaks the `old_value` to `new_value` chain of `status`, `resolution`,
`assigned_to`, `target_milestone` and `summary`. When the chain does not link, or links without
showing every declared actor, and one actor's records of one second are fewer than the writes whose
words they hold, the order is reported `unverifiable` with the reason `joined`. Every added and
`removed` word of those writes must be present, the implied ones included, and the text must show
a join: a value that is not one of the writes' own. The records of the other seconds must still
link to each other, and share their words with the join beside them. Otherwise it stays a
divergence. The values and the actor of the joined writes are still asserted.

**Comments.** The two citations of `actions.py:618-621` name `BugFlagHandler.reconcile` instead, and
the note on `BUG_VIEW_1` says its `estimated_time` comes from the 2026-12-24 read.

## Failure model

1. **Actors and deployments:** a local operator or CI job running `verify` against the loopback
   fixture after a replay by the same tool, one event at a time in declaration order.
2. **Invariants:** a history row that is missing, credited to another actor, or holds a value the
   declared writes do not explain fails the run. A run with no joined record answers as
   before, except for the repeated flag and the failed clear. When a row is missing from a second
   that holds other writes of the same actor and field, those may be named beside it.
3. **Accepted:**
   - Inside one joined second, a record with the right words in the wrong order passes. Bugzilla
     does not fix that order.
   - A clear's missing row passes if the same text was also removed by an undeclared write in that
     second.
   - For edges, a joined second is checked by id count. The edges are asserted by `bug links`.
   - A value over 254 characters that Bugzilla splits into rows. Existing limit, unchanged.
   - Two bugs' rows never mix, because history is read per bug.
   - Repeating an unchanged value of a field other than a flag still expects a row. Existing limit
     with no owner; reported as a follow-up candidate.
4. **Covered elsewhere:** fields `verify` does not compare, #104.

## Success

1. A repeated flag set with the same status and requestee expects no row. A changed requestee does.
2. A history whose same-second writes were joined, in any row order, gives no divergence for flags,
   custom fields, attachment obsolescence, name sets, edges and the five chain fields.
3. A joined record holding a value no declared write explains is a divergence, and so is a missing
   clear row that no old value shows.
4. A joined record in a chain field is `unverifiable` for order; a broken chain without one still
   diverges.
5. A declared clear with the flag still on the bug is a divergence.
6. Live: a throwaway scenario covering the three cases reports wrong results on the base and right
   ones on the branch, a clear undone behind the verifier is reported, and `make smoke` passes.
