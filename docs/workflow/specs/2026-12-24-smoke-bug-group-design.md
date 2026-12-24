# Declare a bug group in the smoke scenario (issue #42)

## Problem

No committed scenario declares a bug `groups` value, so no live run drives the group
restriction write or its read-back. The event that did was held back under finding D12
([ADR 0015](../../adr/0015-unreadable-declared-value-fails-the-run.md)). The smoke gate now
pins bzr v0.11.0, where an insider reads a restricted bug's links.

## Scope

Append one `bug.update` to `scenarios/smoke/events.jsonl`: `admin-ops` restricts
`pay-refund-rounding` to `group:restricted`. That actor is the only member, the bug's
product (`checkout`) is mapped to the group, and the bug has no edges, private comment or
time field. The update form is chosen over `bug.create`: it drives the replay's
read-current-membership delta, which the create form does not.

Restore the offline assertion that some bug is restricted, update the digest and counts, and
correct the prose the event makes false. ADR 0015 gets a dated amendment paragraph; its
recorded text stays. D12 gains only what the live run observes at v0.11.0. The D12 refusal
code is unchanged.

Excluded: the estimated-hours waiver (#59), reconciliation over a restricted bug (#60),
restricted link-graph neighbours (#67).

### Failure model

1. **Actors and deployments:** a local operator or CI job against the loopback fixture, with
   the bzr revision CI pins.
2. **Invariants:** the value is written and read through bzr with no waiver or transport
   change; an offline guard fails when a restricted bug is mis-authored.
3. **Accepted:** an older bzr without the #719 fix stops `verify` with the existing D12
   refusal; README states that the scenario now needs that fix.
4. **Covered elsewhere:** the three exclusions above.

## Success

1. The smoke scenario leaves exactly `pay-refund-rounding` restricted to `restricted`.
2. At bzr v0.11.0, provision, replay and verify report 0 divergences; `make smoke` and
   `make checkpoint-smoke` pass.
3. Each of the three group guards fails under a matching controlled fault.
4. README, the two `src/` comment blocks, the two test files' docstrings and comments, and
   D12's present-tense disposition agree that a smoke bug is restricted and verifies at
   v0.11.0. ADRs and past specs and plans are dated records.

## Validation

- Mode: focused-test. Contract: the declaration, digest and fold (Success 1).
  `tests/test_smoke_scenario.py`, `tests/test_verify_expected.py`; red: assertions expecting
  one restricted bug fail before the event. Green:
  `uv run --python 3.11 python -m unittest tests.test_smoke_scenario tests.test_verify_expected`.
- Mode: focused-test. Contract: guards bite (Success 3). `tests/test_smoke_scenario.py`; red:
  temporary scenario faults, reverted.
- Mode: task-test-not-applicable. Surface: prose and comments (Success 4); their one
  executable reader, `tests/test_ci_workflow_gates.py`'s README revision check, runs
  unchanged in `make test`.
- Live (Success 2): `BZR_LIVE_BZR=<v0.11.0> make smoke`, then `make checkpoint-smoke`.
