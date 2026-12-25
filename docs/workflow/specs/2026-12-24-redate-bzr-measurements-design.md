# Re-measure or re-date the old `bzr` measurements (issue #52)

## Problem

README, two ADRs and several comments publish results measured at `bzr` `63abb94e` or `b80303b7`.
CI now proves v0.11.0 (`5137b98f`). Changing only the revision would claim a measurement nobody
took. ADR 0008 also covers all its observations with one sentence that is no longer true.

## Scope

A live session on 2026-12-24 at v0.11.0 repeated most of the reads. Each site takes one form:

- **Measured again:** the text gives v0.11.0 and 2026-12-24. ADRs keep the old reading as history
  and gain a dated note; comments state the current reading.
- **Not repeated:** the text gives the old revision and date and says so.
- **Retired:** README's timing figures. They describe one arm64 host and an older scenario, and
  nothing checks them.

Sites, whether or not they name a revision:

- README's smoke section; ADR 0006: `groups` readback, float read (with #60's reading), masked refusal, create/update
  table, reporter's read, `replay_smoke.sh` run, raw `PUT`;
- ADR 0008: scope statement, estimate waiver, transport comparison, bug 9 history. The default for
  an unlabelled observation is `63abb94e`, 2026-09-02; the D3 warning is `ae39fbd8` and the
  `xmlrpc.cgi` refusal is older;
- comments in `actions.py`, `expected.py`, `observed.py`, `test_replay.py` and
  `test_verify_checks.py`, including `HISTORY_9` and `--depth=11`.

Statements v0.11.0 contradicts, corrected here:

- logged hours are unreadable: the insider's `bug history` has `work_time` rows. The printed waiver
  will say that this verifier does not compare them;
- four reads are byte-identical across transports: same-second `bug history` rows move even between
  identical reads, and `comment list` differs in a duplicate notice's leading newlines;
- a refused `groups` write reports 410: it reports 120;
- an estimate's history row is unmeasured.

Excluded: `docs/bzr-findings.md` (#53), any change to what the code asserts or retries, and the
comment at `tests/test_verify_expected.py:75`, which the PR lists as a leftover.

### Failure model

1. **Actors and deployments:** a maintainer or operator reading the text or `verify` output.
2. **Invariants:** no measurement credited to a revision it was not taken at; no check changes.
3. **Accepted:** the session's raw output is not committed; the readings are in the PR.
4. **Covered elsewhere:** the register, by #53.

## Success

1. Each site above gives a revision and date, and either a v0.11.0 reading or "not repeated".
2. README has no timing figure and no reference to one; the PR says why, and lists each site.
3. The changed Python files keep their syntax trees, apart from the work-time waiver text.

## Validation

- Mode: focused-test. Contract: README and the CI pin name one revision.
  `tests/test_ci_workflow_gates.py`, existing; red: a temporary wrong revision in README. Green:
  `uv run --python 3.11 python -m unittest tests.test_ci_workflow_gates`.
- Mode: task-test-not-applicable. Surface: prose, comments and one printed reason; no test reads
  their wording. Check the sites one by one; compare `ast` once; run `make test` and `make check`.
