# Canonical demo runbook (issue #71)

## Problem

No runbook takes an operator to a named point in the canonical history and demonstrates
`bzr` there. Some story text claims more than the scenario leaves, and plain `verify` of a
partial replay suggests only `resume`, which moves the fixture forward.

## Scope

- New `docs/demo-runbook.md`, linked from `README.md`:
  - prerequisites (the README list, uv, Python 3.11, `bzr` v0.11.0+), secrets, authoring,
    checkpoint recovery and its preconditions, cleanup, links to `README.md`;
  - one setup block naming `bzr`, canonical state and store paths, and a `bz` helper that
    passes `rosa-marin`'s key by environment variable to `--server-url`;
  - blocks that paste into bash 3.2 or zsh;
  - a four-event table; per boundary: replay or resume, verify, save, restore, and a demo
    with a stated observation (search; history; links; history and search after closure);
  - one mutation demo at intake, ending in restore and a clean re-verify;
  - measured durations, host facts, `bzr` revision, the unrun arm64 macOS proof.
- `resolve_ids`: when the failing event has no journal record and has a predecessor,
  suggest `verify --through <predecessor>` before `resume`. Message only.
- Generator: rewrite the triage and final closing comments and the revised-patch
  description; regenerate. Correct the matching README stopping-point rows.
- No ownership, feature or format change. A `bzr` gap goes to `docs/bzr-findings.md`.

### Failure model

- **Actors and deployments:** a local operator on the disposable loopback fixture.
- **Invariants and assets at stake**
  - Published commands run as written and end matching the scenario.
  - Keys and checkpoint bundles stay owner-only and out of public text.
- **Accepted failure classes**
  - Durations vary by host.
  - Bug ids are not stable; recipes look them up.
  - A new scenario digest or checkout commit stales journals or checkpoints.
- **Covered elsewhere:** checkpoint failure handling, ADR 0005.

## Success

- The parsed table names, and the set of `--through` arguments, each equal the four
  boundaries; the table is in event order.
- The runbook's shell blocks ran, in order, in one shell, on the committed scenario, with
  each stated observation met.
- Each boundary's `verify --through` reports zero divergences.
- Old and new event streams differ only in the named text, and each new sentence matches
  the folded state at its boundary.

## Validation

- Contract: boundary names. `Mode: focused-test`; `tests.test_canonical_scenario`, red with
  the runbook absent; green `uv run --python 3.11 python -m unittest` on that module.
- Contract: refusal message. `Mode: focused-test`; `tests.test_verify_journal`, red on the
  missing suggestion; green with the same runner.
- Contract: regenerated output. `Mode: focused-test`; byte-identical regeneration and
  attachment-limit guards, red on stale files.
- Contract: story truth. `Mode: task-test-not-applicable`; prose meaning has no executable
  consumer, so fold the state once and diff old and new events.
- Contract: recipes. `Mode: task-test-not-applicable`; they need a live fixture, so the
  proof is one recorded live run.
