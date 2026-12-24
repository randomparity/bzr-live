# Canonical scenario implementation plan

**Goal:** commit a generated `scenarios/canonical/` and prove it live (issue #69,
[spec](../specs/2026-12-24-canonical-scenario-design.md),
[ADR 0016](../../adr/0016-generated-canonical-scenario.md)).

**Architecture:** one stdlib-only script with narrative tables writes the scenario; offline
tests load it with the existing loader and reuse the smoke guards through a mixin.

**Tech stack:** Python 3.11, `unittest`, `uv`.

## Global constraints

- No change to `containers/`, the scenario contract or CI. No new dependency. `src/` changes
  only for a small defect the live run at scale exposes.
- Fabricated people only, addresses at `@harborline.test`.
- Deterministic: no `random`, clock or environment input in the generator.
- Every authoring rule in the spec's Scope holds.
- Guardrails: `flock <base checkout>/.agent/suite.lock make test`, `make check`.

Expected implementation size: 1300-1900 changed lines (L) — narrative tables of about 310 bugs
at 3 lines each, plus the scheduler, guards and tests; generated files excluded.

## File map

| File | Change | Owns |
|---|---|---|
| `tests/scenario_guards.py` | new | guards shared by both scenario tests |
| `tests/test_smoke_scenario.py` | modify | smoke-only assertions; guards move out |
| `scripts/generate-canonical-scenario` | new | narrative tables and scheduling |
| `scenarios/canonical/**` | new, generated | the scenario |
| `tests/test_canonical_scenario.py` | new | counts, content, determinism, guards |
| `README.md` | modify | canonical scenario section |
| `docs/bzr-findings.md` | modify if the work finds a limit | findings |

## Task 1: share the guards

Interfaces: `tests/scenario_guards.py` exports `blocks_graph(scenario) -> set[tuple[str,str]]`,
`paths(edges, start, end) -> list[tuple[str,...]]` and class `ScenarioGuards`, a mixin that
expects a `scenario` class attribute loaded in `setUpClass` through
`ScenarioGuards.load(path)` and contributes the six guard tests.

- Move `_blocks_graph`, `_paths`, `_groups`, `_touched_bug`, `_declared_groups`,
  `_restrictions`, `_restricted_bugs` and the six guard tests, with their docstrings, from
  `tests/test_smoke_scenario.py`; import with `from tests.scenario_guards import ...`.
- `_touched_bug` becomes an alias lookup that also follows `attachment.update` through the
  attachment registered by its `bug.attach`.
- Verification: `Mode: focused-test`; contract: the six guards still run on smoke;
  `uv run --python 3.11 python -m unittest tests.test_smoke_scenario -v` passes with the same
  test count as before; red: a fault restricting a bug an outsider later touches.

## Task 2: generator, scenario and canonical tests

- Write `tests/test_canonical_scenario.py` first (red: no `scenarios/canonical`): counts;
  each content kind of spec Success 1; `HANDLERS[...].check_supported` over every event;
  `check_link_bound(fold(scenario))`; acyclic `blocks_graph`; the four boundary names in
  order with the last one final and the state each leaves, from `fold()` of the events up to
  it; every declared change moves state (compare `fold()` before and after each event, no
  second state model); status moves follow the spec's workflow; duplicates are not changed
  again; multi-select sorted and written once per bug; no `cc` addition of a server-added
  duplicate reporter; restricted bugs carry no edge and no time field, and their flag
  requestees are members; private attachments come from insiders;
  regeneration into a `TemporaryDirectory` is byte-identical and has the same file set.
- Write the generator: narrative tables (one block per component: summary, symptom, cause),
  duplicate reports, release trackers, hand-listed dependency clusters and restricted bugs;
  a per-bug list of steps tagged with a phase; a scheduler that emits each phase round-robin
  over bugs so one bug's events spread out; a closing comment per phase.
- Run it, run the tests green, commit script, output and tests together.
- Verification: `Mode: focused-test`; command
  `uv run --python 3.11 python -m unittest tests.test_canonical_scenario`, expected OK;
  red before generation and after a one-byte edit to `events.jsonl`.

## Task 3: README

- Add a "Canonical scenario" section: what it holds, the regenerate command, the provision,
  replay and verify commands with `--through` and the four names. No runbook (#71).
- Verification: `Mode: task-test-not-applicable`; surface: prose; `make test` runs the
  existing README revision gate.

## Task 4: live proof

- Use `BZR_LIVE_BZR` (v0.11.0) and pass it as `--bzr`; check `--version` first.
- Shake out with `replay --through` / `verify --through`. A generator edit changes the digest
  and invalidates journals, so restore the post-provision checkpoint (none if
  `resources.json` changed), remove the journal directory and replay from the start.
  A `resume` from a checkpoint is only for a transient failure on unchanged files.
- Fix authoring mistakes in the generator, regenerate, rerun tests. A `bzr` gap is recorded
  and stops the run per spec Success 6.
- On the final committed files: `CONFIRM_RESET=1 make reset && make up`, then provision,
  replay, verify, timed. Expected: `0 divergences`. Record durations, host facts and
  `bzr --version` in the PR body.
- Cleanup: `CONFIRM_CLEAN=1 make clean`.
- Verification: `Mode: focused-test`; contract: spec Success 5; command: the three
  `python -m bzr_live.*` runs; red: any non-zero exit or divergence.
