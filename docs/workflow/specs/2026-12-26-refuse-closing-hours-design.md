# Refuse an update that closes a bug with non-zero remaining hours (issue #158)

## Problem

Bugzilla's `set_bug_status` sets the remaining time to 0 when a bug enters a closed status, and
`set_dup_id` reaches it on a first duplicate marking. Both override a value in the same update. A
scenario that declares non-zero `remaining_hours` there never gets it, with no message. If the
reply is lost, replay sends the update again, the status no longer changes, and Bugzilla stores
the declared value, so `verify` reports a divergence.

## Scope

- `BugUpdateHandler.check_supported` refuses `remaining_hours` that is not zero as a number when
  the update also declares a closed status or a `duplicate_of`. The engine runs it before the
  first write. The message names `set_bug_status` and says 0 would be stored. It cites no finding,
  because this is Bugzilla's model.
- The set of closed statuses moves from `verify/expected.py` to `replay/actions.py` as
  `CLOSED_STATUSES`. `expected.py` already imports from there, and its private set goes.
- The fold stops replacing a declared value with 0 in a closing update. `_zeroes_remaining` stays,
  because a close that declares no hours, or zero hours, still ends at 0.
- ADR 0008 gains a dated amendment in place of the paragraph on this open case.

Excluded: changing how other updates that declare `remaining_hours` are retried (owner: none), and
tracking a bug's earlier state in the replay checks (owner: none).

### Failure model

1. **Actors and deployments:** one operator or CI job replaying a scenario on a local fixture.
2. **Invariants:** a refused scenario writes nothing; the committed scenarios still replay.
3. **Accepted:** the check sees one event, so it also refuses an update that repeats a closed
   status, or a duplicate marking, that the bug already holds, where Bugzilla would keep the
   hours. The author can put them in an update of their own.
4. **Covered elsewhere:** none.

## Success

1. Non-zero hours with `RESOLVED`, `VERIFIED` or a `duplicate_of` are refused before any write.
2. `0`, `0.0` and `0.00` are accepted there. Non-zero hours are accepted with an open status and
   with no status.
3. `verify` expects the same state as before for each update replay accepts.
4. ADR 0008 states the refusal and its limit.

## Validation

- focused-test, criteria 1 and 2: `tests/test_replay.py`, `SupportedPayloadTest`; red: nothing is
  raised.
- focused-test, criterion 3: `tests/test_verify_expected.py`, the remaining-hours fold cases; red:
  a controlled fault that drops the final reset fails the ones that close without declaring hours.
- task-test-not-applicable, criterion 4: only a reader can judge the prose.
- Live: Bugzilla stores 0 for such an update sent through `bzr` directly; replay refuses a scratch
  scenario that declares it, with nothing written; then `make smoke`.
