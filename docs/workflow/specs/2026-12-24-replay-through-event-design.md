# Replay through a named event (issue #17)

## Problem

`replay` and `resume` always run a scenario to its end, so the fixture cannot be stood up part
way through without editing the scenario, which changes its digest.

## Scope

`replay` and `resume` take an optional `--through <event>`; absent, behaviour is unchanged.
`verify --through` is a usage error (argparse, exit 2), never ignored.

`ReplayEngine.replay` and `resume` take `through: str | None = None`. The loop runs events in
declared order and stops after the named one, through the same `_advance` as a full run.
Preconditions still cover all events: supported payloads, stray records, digests and, for
`replay`, the empty journal and pristine alias sweep.

Two new local preconditions, raised as `ReplayError` before any mutation or server read:

- `through` is not `None` and names no event (the empty string included). The message quotes
  the name and lists the declared events; above 50 events it gives the count, first, last and
  closest matches instead.
- `resume` only: any event declared after `through` already has a journal record. The fixture
  is past the requested point. When `through` is complete and nothing later is journalled,
  the run only skips.

No ownership change; no journal, scenario or checkpoint format change. Continuing a partial
`replay` is `resume`, because `replay` refuses a non-empty journal. `verify` refuses a partial
run. README says both.

### Failure model

1. **Actors and deployments:** a local operator or CI job against the loopback fixture.
2. **Invariants:** no event after `through` is sent or journalled; a partial run plus `resume`
   matches an uninterrupted run; omitting the flag changes nothing.
3. **Accepted:** a fixture reset under a kept journal is undetected (existing, README);
   per-run argv paths differ between runs, so "same journal" excludes them.
4. **Covered elsewhere:** demo boundaries and partial verification, #8.

## Success

1. `replay --through E` executes the events up to and including E and journals no others.
2. `resume --through E` does the same, then a plain `resume` finishes the scenario.
3. An unknown or empty name is refused with no server call and no journal write.
4. `resume --through E` refuses when a later event is journalled; with E complete and nothing
   later it skips without a server call.
5. For each event E of the replay fixture, `replay --through E` then `resume` sends the same
   boundary requests in the same order as a plain `replay`, and journals equal records,
   ignoring workspace paths.

## Validation

- Mode: focused-test. Contract: engine stop and continuation (Success 1, 2, 5).
  `tests/test_replay.py::ThroughTest`; red: `replay()` rejects the `through` argument. Green:
  `uv run --python 3.11 python -m unittest tests.test_replay`.
- Mode: focused-test. Contract: unknown-name and later-record refusals (Success 3, 4). Same
  class and command; red: same rejection.
- Mode: focused-test. Contract: CLI flag wiring and `verify --through` rejection.
  `tests/test_replay.py::MainTest`; red: argparse rejects `--through` for `replay`. Same
  command.
- Mode: task-test-not-applicable. Surface: README usage prose; no executable consumer reads it.
- Live: on the fixture, a partial `replay` then `resume` of `scenarios/smoke` passes `verify`.
