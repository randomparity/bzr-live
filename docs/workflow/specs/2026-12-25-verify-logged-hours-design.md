# Verify logged hours, estimates and remaining hours (issue #104)

## Problem

`verify` waives logged and remaining hours, and replay retries every update that declares
`estimated_hours`. `bzr` v0.11.0 (`5137b98f`) reads them all back. Live probes:

- Rows: `work_time` `""` to `2.50`, `estimated_time` `8.00` to `10.5`, `remaining_time` `8.00`
  to `5.5`. One subtraction gave `0.0100000000093132`.
- Bugzilla joins one actor's same-second rows for a field, in no fixed order: `0.00 10.50` to
  `12 0`. Nine quick logs read back as two rows holding all nine values.
- Logging hours lowers the remaining time, down to 0. Closing a bug, changing its closed status
  or first marking it a duplicate zeroes it, over a value in the same update. Creation writes no row
  and copies a non-zero estimate to it.
- Only members of `timetrackinggroup` read these rows and fields.

## Scope

- The fold tracks each bug's estimate and remaining time by those rules, from 0. It expects one
  row per change, by the event's actor, and one `work_time` row per non-zero log. Both
  waivers go.
- `verify` compares the final remaining time on a bug that declares either value at creation,
  declares remaining hours later, or logs hours.
- History compares hours as numbers. Each number in a record counts as one written value,
  rounded to the column's two decimals, so joins change nothing.
- The refusal for a missing estimate also covers a missing remaining time. The history read uses
  the same actor, and each expected hours row implies one of those two checks.
- Replay compares a declared estimate with `estimated_time` as a number. Remaining hours stay on
  retry.
- Records: ADRs 0006, 0008 and 0015, the register, README and demo runbook.

No ownership moves. Excluded: the scenario format and committed scenarios.

### Failure model

1. **Actors and deployments:** one operator or CI job, on a local fixture.
2. **Invariants:** timing and row order never make a correct replay diverge; an unreadable
   value never counts as a match.
3. **Accepted:** an extra hours row alone is not reported (ADR 0008's containment). An update
   that closes a bug and declares non-zero remaining hours, retried after a lost reply, stores
   those hours instead of 0; `verify` reports that real difference. No committed scenario
   declares one.
4. **Covered elsewhere:** the canonical live run (#107).

## Success

1. Correct hours pass, joined or not; a wrong value or actor, or a missing row, diverges.
2. A withheld estimate or remaining time stops the run.
3. Replay advances on an equal estimate and retries on a different or missing one.
4. The records state the measured behaviour; the canonical counts say they are computed.

## Validation

- focused-test, criterion 1: `tests/test_verify_expected.py` and `tests/test_verify_checks.py`;
  red: no change is expected.
- focused-test, criterion 2: `tests/test_verify_journal.py`; red: no refusal.
- focused-test, criterion 3: `tests/test_replay.py`; red: an equal estimate retries.
- task-test-not-applicable, criterion 4: a reader judges the prose.
- Live: a scratch scenario with a deliberate mismatch, then `make smoke`. Folding the canonical
  scenario with the final code gives its counts.
