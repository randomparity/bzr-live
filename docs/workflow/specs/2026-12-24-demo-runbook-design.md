# Canonical demo runbook (issue #71)

## Problem

No runbook takes an operator to a named point in the canonical history and demonstrates
`bzr` there. Some story text also claims more than the scenario leaves, and plain `verify`
of a partial replay suggests only `resume`, which moves the fixture forward.

## Scope

- New `docs/demo-runbook.md`: a table of the four boundary events; one recipe per boundary
  (replay or resume `--through`, `verify --through`, checkpoint save, restore) with a demo
  (search; history; links; history, links and search after closure); one mutation demo at
  intake ending in restore and a clean re-verify; first run, authoring, secrets, checkpoint
  recovery, cleanup, measured durations and the unrun arm64 macOS proof. It links to
  `README.md` rather than repeating it. `README.md` links to it.
- `tests/test_canonical_scenario.py` parses the table and every `--through` in the runbook.
- `resolve_ids` suggests `verify --through <event>` before `resume`. Message only.
- Generator: rewrite the triage and final closing comments and the revised-patch
  attachment description; regenerate. Events, names, order and field values are unchanged.
- No ownership moves; no runner feature or format change. A `bzr` gap met live is recorded
  in `docs/bzr-findings.md`, not worked around.

### Failure model

- **Actors and deployments**
  - A local operator running the disposable fixture on loopback.
- **Invariants and assets at stake**
  - Published commands run as written and leave the fixture matching the scenario.
  - Actor keys and checkpoint bundles stay owner-only and out of public text.
- **Accepted failure classes**
  - Published durations vary by host; they are observations.
  - Bug ids are not stable; recipes look them up.
  - Journals and checkpoints from the old scenario digest go stale (ADR 0006).
- **Covered elsewhere**
  - Lifecycle and checkpoint failures: ADR 0005 and `README.md`.

## Success

- The test fails if a table event is missing, out of order, or if a `--through` in the
  runbook names no boundary.
- Every command in the runbook's fenced blocks ran as written, from this checkout, on the
  committed scenario.
- Each boundary's `verify --through` reports zero divergences.
- Old and new event streams differ only in the named text values.

## Validation

- Contract: boundary names. `Mode: focused-test`;
  `tests.test_canonical_scenario`, red with the runbook absent; green
  `uv run --python 3.11 python -m unittest tests.test_canonical_scenario`.
- Contract: verify refusal message. `Mode: focused-test`; `tests.test_verify_journal`, red
  on the missing `verify --through` text; green with the same runner.
- Contract: story text. `Mode: focused-test`; the byte-identical regeneration test plus a
  one-off diff of old and new events.
- Contract: runbook recipes. `Mode: task-test-not-applicable`; they need a live fixture and
  an operator, so the proof is one recorded live run, not a suite test.
