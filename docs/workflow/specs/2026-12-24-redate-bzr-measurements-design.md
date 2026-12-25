# Re-measure or re-date the old `bzr` measurements (issue #52)

## Problem

README, two ADRs and several comments publish results measured at `bzr` `63abb94e` or `b80303b7`.
CI now proves v0.11.0 (`5137b98f`). Changing only the revision would claim a measurement nobody
took. ADR 0008 also covers all its observations with one sentence that is no longer true.

## Scope

A live session on 2026-12-24 at v0.11.0, on fresh fixtures, repeated the reads below. Each site
then takes one form:

- **Measured again:** the text gives v0.11.0 and 2026-12-24. ADRs keep the old reading as history
  and gain a dated note; comments state the current reading.
- **Not repeated:** the text gives the old revision and date and says so.
- **Retired:** README's timing figures go, with the paragraphs that explain them. They were taken
  on one arm64 host, on a scenario that has since changed, and nothing checks them.

Sites: README's smoke section; ADR 0006 (the `groups` readback, the float read, the masked
refusal, the create/update difference, the `replay_smoke.sh` run); ADR 0008 (scope statement,
`estimated_hours` waiver, transport comparison, bug 9 history); `actions.py`, `expected.py`,
`observed.py`; `test_replay.py`, `test_verify_checks.py`.

The float read uses #60's measurement. ADR 0008's scope statement gives a default revision.

Three statements were wrong at v0.11.0 and are corrected:

- logged hours are readable: the insider's `bug history` returns `work_time` rows. The printed
  waiver changes its reason; the claim stays waived;
- `bug history` is not byte-identical, even between identical reads: same-second rows move;
- the history row for an estimate has now been measured.

Excluded: `docs/bzr-findings.md` (#53), existing `docs/workflow` files, and any change to what the
code asserts or retries.

### Failure model

1. **Actors and deployments:** a maintainer or operator reading the text or `verify` output.
2. **Invariants:** no measurement credited to a revision it was not taken at; no check changes.
3. **Accepted:** the session's raw output is not committed; the readings are in the PR.
4. **Covered elsewhere:** the register, by #53.

## Success

1. In the named files, each measurement naming `63abb94e`, `b80303b7` or `ae39fbd8` also gives its
   date, and says it was not repeated or gives the v0.11.0 reading.
2. ADR 0006 carries #60's reading beside the old one.
3. ADR 0008's scope statement no longer credits the whole record to one revision.
4. README has no timing figure and no reference to one.
5. Apart from the work-time waiver text, the syntax trees of the changed Python files are the same
   without docstrings.

## Validation

- Mode: focused-test. Contract: README and the CI pin name one revision.
  `tests/test_ci_workflow_gates.py`, existing; red: a temporary wrong revision in README. Green:
  `uv run --python 3.11 python -m unittest tests.test_ci_workflow_gates`.
- Mode: task-test-not-applicable. Surface: prose, comments and one printed reason (Success 1 to
  5); nothing executes them. A search for the three revisions finds each site; Success 5 is a
  one-off `ast` comparison.
