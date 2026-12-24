# Verify through a named event (issue #70)

## Problem

`verify` accepts only a completely replayed scenario, so the fixture left by
`replay --through` cannot be checked.

## Scope

`verify` takes the existing `--through <event>`. `Verifier` then sees the event list cut after
the named event: the expected-state fold and identity resolution read that list, so bugs,
attachments and comments declared later are not expected. The scenario digest still covers the
whole scenario. Without the flag, behaviour is unchanged.

The engine's event-name check becomes a module function shared by replay, resume and verify,
with the same wording, raised before any server read.

A journal record, in any state, for an event declared after the named one is a `VerifyError`
before any server read: the fixture may hold state past that point. Events up to the named one
keep today's demands: completed, same digest, `advance`. The later-record refusal names that
event and the ways out (verify at a later point, or reset and `replay --through`); the
missing-record refusal also names `resume`, with or without the flag (text only; it still refuses).

Stray-record handling and the journal and scenario formats are unchanged.

### Failure model

1. **Actors and deployments:** a local operator or CI job against the loopback fixture.
2. **Invariants:** no expectation comes from a later event; a fixture journalled past the point
   is refused, not reported as divergent.
3. **Accepted:** a fixture changed outside the journal shows as divergences, or is missed
   where a check is containment (existing `verify` behaviour).
4. **Covered elsewhere:** demo boundaries, #71.

## Success

1. After `replay --through E`, `verify --through E` reports 0 divergences (live, smoke).
2. The expected state equals the fold of the events up to and including E.
3. An unknown or empty name is refused with no server call.
4. A record for any later event refuses with no server call.
5. Without the flag, a partly replayed scenario is still refused.

## Validation

- Mode: focused-test. Contract: cut fold, refusals, unchanged default (Success 2-5).
  `tests/test_verify_journal.py`; red: `Verifier` rejects `through`. Green:
  `uv run --python 3.11 python -m unittest tests.test_verify_journal`.
- Mode: focused-test. Contract: CLI wiring. `tests/test_replay.py::MainTest`; red: argparse
  rejects `verify --through`. Green: `uv run --python 3.11 python -m unittest tests.test_replay`.
- Mode: task-test-not-applicable. Surface: README prose; no executable consumer.
- Live (Success 1): on `scenarios/smoke`, verify after `replay --through resolve-decline-copy`
  and after `resume --through reopen-decline-copy`.
