# Restamp the bzr citations at v0.11.0 (issue #51)

## Problem

CI builds and proves `bzr` v0.11.0 (`5137b98f`), but README, source comments and test comments
still cite `63abb94e` or `b80303b7`, or give line numbers with no revision. Lines have moved,
and some of the claims are no longer true. `tests/test_ci_workflow_gates.py` carries a
temporary exception for the disagreement.

## Scope

- Present-tense claims in README, `src/bzr_live/replay/actions.py`, `src/bzr_live/verify/` and
  `tests/`: check each against v0.11.0, correct the false ones, and cite file and symbol
  without a line number.
- ADRs 0006, 0008, 0010 and 0013: keep the recorded line numbers and name the revision they
  were read at. No decision text changes.
- README: `make smoke` is proven at `5137b98f` by CI on x86_64 Linux and has not been run there
  on arm64. One revision replaces two: `b80303b7` was a second, lower minimum that no run ever
  established, so it is dropped.
- Delete the pin test's temporary exception.

Excluded: measured claims (#52), the findings register (#53), existing `docs/workflow` files,
and the refusal messages (#85). Where a measured claim also says README pins `63abb94e`, only
that clause goes; the measurement and its revision stay.

### Failure model

1. **Actors and deployments:** a maintainer reading the text; the CI job that compares its pin
   with README.
2. **Invariants:** no measurement is credited to a revision it was not taken at; a cited
   construct exists at the revision named; no runtime behaviour changes.
3. **Accepted:** a symbol may be renamed in a later `bzr`; the revision beside it still
   resolves.
4. **Covered elsewhere:** the exclusions above, by their owners.

## Success

1. Each of the ten citations the issue lists resolves, at the revision it names, to the
   construct it names.
2. Outside `docs/workflow` and the register, `63abb94e` and `b80303b7` appear only as history or
   in a claim #52 owns.
3. The pin test passes, and fails when README or the workflow names another revision.
4. Live comments no longer use `rep_platform` for the current field.
5. The parsed syntax trees of the changed `src/` files are the same without docstrings.

## Validation

- Mode: focused-test. Contract: README and the CI pin agree (Success 3).
  `tests/test_ci_workflow_gates.py`; red: with the exception deleted and README unchanged, the
  test fails. Green: `uv run --python 3.11 python -m unittest tests.test_ci_workflow_gates`.
- Mode: focused-test. Contract: a create document carries no undeclared platform value.
  `tests/test_replay.py`; the guard names the current key, `platform`; red: a temporary fault
  adds that key.
- Mode: task-test-not-applicable. Surface: prose, comments and ADR citations (Success 1, 2, 4);
  nothing executes them. Each is resolved by reading `git show <revision>:<path>`, and Success 5
  by a one-off `ast` comparison.
