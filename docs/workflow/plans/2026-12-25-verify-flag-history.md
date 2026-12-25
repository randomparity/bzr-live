# Plan: repeated flags, same-second history and failed flag clears (issue #103)

Goal: `verify` answers correctly for the three cases in the
[spec](../specs/2026-12-25-verify-flag-history-design.md).
Architecture: `verify/expected.py` folds the declared events into expected flags and changes;
`verify/checks.py` compares them with one history reply. Ownership does not change.
Tech stack: Python 3.11+, standard library only.

Expected implementation size: 350–450 changed lines (M) — `expected.py` ~65, `checks.py` ~95, tests ~260

## Global Constraints

- No runtime dependency. Lines at most 100 characters. Comments state what is not obvious.
- No change to the scenario format or the committed scenarios.
- Branch `feat/verify-flag-history-103`, base `main`. Guardrails: `make test`, `make check`, each
  under the shared suite lock.

## Task 1: fold and compare

Files: `src/bzr_live/verify/expected.py`, `src/bzr_live/verify/checks.py`,
`tests/test_verify_expected.py`, `tests/test_verify_checks.py`,
`docs/adr/0008-semantic-scenario-verifier.md`.

### Verification

Green command for every focused entry:
`uv run --python 3.11 python -m unittest tests.test_verify_expected tests.test_verify_checks`

| Contract | Mode | Test | Expected red |
|---|---|---|---|
| Repeated flag set; changed requestee | focused-test | `NetChangeHistoryTest` | an extra `flagtypes.name` change |
| A clear, a repeated clear and a later set fold to the right flag | focused-test | `NetChangeHistoryTest` | flags hold no `X` entry |
| A change held by a joined record is unverifiable, one held by none diverges | focused-test | `JoinedHistoryTest` | a divergence instead of `unverifiable` |
| Order of a chain field with a joined record | focused-test | `JoinedHistoryTest` | an `unlinked` divergence |
| ADR note and corrected comments | task-test-not-applicable | — | prose; no consumer reads it |

### Steps

1. Write the tests, folding the smoke scenario with extra events and building joined records.
2. `expected.py`: return early from `_flag` on the held flag, keep an `X` entry on a clear, set
   `removed` in `_flag` and `_custom`, and use the count `_link` returns as an edge change's `value`.
3. `checks.py`: `_beside` finds a value next to another in a text, `_in_a_join` applies it to one
   change and `_joined` to the changes that share a value. `_attribution` and `_ordering` use them
   only where they would report a divergence.
4. Correct the comments the issue lists and add the dated ADR 0008 note.

## Task 2: live proof

No file changes. `task-test-not-applicable`: evidence is the run itself, recorded in the PR.

1. Outside the repository, write a scenario with repeated flag sets, rapid pairs of writes by one
   actor to each kind of field, and a clear. Replay it on this worktree's fixture.
2. Run `verify` from the base source, then from the branch, on that same replay. Expect divergences
   from the base and none from the branch.
3. Set the cleared flag again with `bzr`, and edit one joined value in the database. Expect the
   branch to report both as divergences.
4. `CONFIRM_RESET=1 make reset`, `make up`, then `make smoke`. Expect 0 divergences. Then
   `make clean`.

## Task 3: outdated texts

`task-test-not-applicable`: prose. In a separate commit, add `src/bzr_live/` to README.md's
merge-gate list, and name `_names` and `_scalars` where `replay/actions.py` and
`tests/smoke_scenario.sh` cite `verify/checks.py` by line.
