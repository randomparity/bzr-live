# Repeated flags, same-second history and failed flag clears (issue #103)

Amends [ADR 0008](../../adr/0008-semantic-scenario-verifier.md) with a dated note.

## Problem

`verify` gives a wrong answer in three cases a valid scenario can declare: it expects a history
row for a flag set to the status it already holds, it expects two rows where Bugzilla joined two
same-second writes into one, and it never checks that a cleared flag is gone.

## What Bugzilla does

Read from Bugzilla at `644c66f4`, the fixture's pinned revision.

- `Bug::get_activity` joins neighbouring rows with the same actor, second, field, comment and
  attachment. Same-second rows have no fixed order.
- `Util::join_activity_entries` joins the old values and the new values separately. An empty first
  value vanishes. Otherwise the separator is a comma and a space for `depends_on` and `blocks`, and
  a space for the other fields compared here, so `review+` then an empty value gives `review+ `.
- `Flag::_validate` changes nothing when neither status nor requestee changes, so no row is written.

## Design

**Fold (`expected.py`).**

- A flag set to its held status and requestee changes nothing.
- A clear leaves an `ExpectedFlag` with status `X`, which `checks._matches` already compares. A
  later set replaces it. A clear of a flag that is not set expects no row and still expects absence.
- `ExpectedChange.removed` holds what a flag or custom field write took away.
- For `depends_on` and `blocks`, whose ids are generated, `value` is the number of ids added.

**Attribution (`checks.py`).** Exact matching is unchanged. Only when a declared change has no
matching record are that actor's records for that field searched for one that joins it:

| Declared value | Found when |
|---|---|
| text or a set of names | the new value holds it beside other text |
| nothing (a clear, or a write that only removes) | the old value holds the removed text beside other text, or is that text while the new value ends with a space. Such writes look alike, so each needs this or a record of its own that removes its text |
| ids | all the records together hold at least as many ids as the changes added |
| the default assignee | the new value holds more than one value |

A space that does not follow a comma separates two writes. A comma and a space separate the members
of one write. A change found this way is `unverifiable`, with a detail that starts `joined`. One
that is not found is a divergence, as before.

**Order.** When a chain field's records do not link, or link without showing the declared actors,
and one of them holds a declared value, or the field's current one, beside other text, the order is
`unverifiable` with the reason `joined`. Any other such chain is a divergence, as before.

**Comments.** The two citations of `actions.py:618-621` name `BugFlagHandler.reconcile` instead, and
the note on `BUG_VIEW_1` says its `estimated_time` comes from the 2026-12-24 read.

## Failure model

1. **Actors and deployments:** a local operator or CI job running `verify` against the loopback
   fixture after a replay by the same tool, one event at a time in declaration order.
2. **Invariants:** a declared change that leaves no trace in an old or new value of its actor and
   field is a divergence. A history with no joined record gives the same answer as before, except
   for the repeated flag and the failed clear. An unverifiable change is always printed.
3. **Accepted:** `verify` does not work out which writes a joined record holds, so:
   - a joined record can excuse a missing write of a value that another write in it shares;
   - one joined record makes the order of its whole field unverifiable;
   - a free-text value that holds a declared value between spaces looks like a join. The final
     value is still compared with `bug view`;
   - joined ids look like the ids of one write. The edges are asserted by `bug links`;
   - a set of names is not found in a join when one of its names contains a space, and text is not
     found beside a comma that ends or begins another value. Both stay divergences.
4. **Covered elsewhere:** fields `verify` does not compare, #104. The CC entry of a duplicate's
   reporter, a reopened duplicate and a write that repeats an unchanged value have their own issues.

## Success

1. A repeated flag set with the same status and requestee expects no row. A changed requestee does.
2. Same-second writes give a match or `unverifiable`, never a divergence, for flags, custom fields,
   attachment obsolescence, name sets, edges and the five chain fields.
3. A declared value that no record of its actor and field holds is a divergence, and so is a clear
   with no trace.
4. A declared clear with the flag still on the bug is a divergence.
5. Live: a throwaway scenario covering these cases reports wrong results on the base and right ones
   on the branch, a clear undone and a value altered behind the verifier are reported, and
   `make smoke` passes.
