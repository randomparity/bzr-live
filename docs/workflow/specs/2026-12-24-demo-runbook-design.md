# Canonical demo runbook (issue #71)

## Problem

No runbook demonstrates `bzr` at named points in the canonical history. Some story text
overstates the result, plain `verify` of a partial replay suggests only `resume`, and on a
btrfs state root replay fails at its first event on a stale directory listing.

## Scope

- New `docs/demo-runbook.md`, linked from `README.md`:
  - prerequisites (README's, uv, Python 3.11, `bzr` v0.11.0+), secrets, authoring,
    recovery, cleanup, links to `README.md`;
  - one setup block naming `bzr`, canonical state and store paths, and a `bz` helper that
    passes `rosa-marin`'s key by environment variable to `--server-url`;
  - blocks that paste into bash or zsh, the run naming which;
  - a four-event table; per boundary: replay or resume, verify, save, restore, and a demo
    with a stated observation (search; history; links; history and search after closure);
  - one mutation demo at intake, ending in restore and a clean re-verify;
  - measured durations, host facts, `bzr` revision, the unrun arm64 macOS proof.
- `resolve_ids`: when the failing event has no journal record and has a predecessor,
  suggest `verify --through <predecessor>` before `resume`. Message only.
- Generator: rewrite the triage and final closing comments, the revised-patch description
  and the renamed blocker's quoted title; regenerate. Correct the matching README stopping-point rows.
- `JournalStore._records` rewinds its retained descriptor before listing.
- No ownership, feature or format change. A `bzr` gap goes to `docs/bzr-findings.md`.

### Failure model

- **Actors and deployments:** a local operator on the disposable loopback fixture.
- **Invariants and assets at stake**
  - Published commands run as written and end matching the scenario.
  - Keys and checkpoint bundles stay owner-only and out of public text.
- **Accepted failure classes:** durations vary by host; bug ids differ, so recipes look
  them up; a new digest or commit stales journals and checkpoints.
- **Covered elsewhere:** checkpoint failure handling, ADR 0005.

## Success

- The parsed table names, and the set of `--through` arguments, each equal the four
  boundaries; the table is in event order.
- The runbook's shell blocks ran, in order, in one shell, on the committed scenario, with
  each stated observation met.
- Each boundary's `verify --through` reports zero divergences, state root on btrfs.
- Old and new event streams differ only in the named text, and each new sentence matches
  the folded state at its boundary.

## Validation

- Contract: boundary names. `Mode: focused-test`; `tests.test_canonical_scenario`, red with
  the runbook absent; green `uv run --python 3.11 python -m unittest` on that module.
- Contract: refusal message. `Mode: focused-test`; `tests.test_verify_journal`, red on the
  missing suggestion; green with the same runner.
- Contract: regenerated output. `Mode: focused-test`; regeneration and limit guards.
- Contract: story truth. `Mode: task-test-not-applicable`; prose meaning has no executable
  consumer, so fold the state once and diff old and new events.
- Contract: journal listing. `Mode: focused-test`; `tests.test_journal` models the stale
  listing, red without the rewind; with `test_replay`, green on btrfs and default `TMPDIR`.
- Contract: recipes. `Mode: task-test-not-applicable`; they need a live fixture, so the
  proof is one recorded live run.
