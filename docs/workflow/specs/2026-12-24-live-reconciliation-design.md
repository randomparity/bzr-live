# Reconcile one event in the live smoke run (issue #60)

## Problem

Every live run executes all 48 smoke events and reconciles none. A float reaches the journal
only through a reconciliation's read-back, so its admission there
([ADR 0014](../../adr/0014-journal-handler-output-json-numbers.md)) has unit coverage only.

## Scope

`tests/smoke_scenario.sh` passes `replay` a generated wrapper as `--bzr`. The wrapper runs
the real `bzr` with the arguments it was given. When they include `--groups-add=restricted`
and `bzr` succeeded, it discards the reply and exits non-zero; otherwise it passes the reply and
status through. One smoke event sends that argument, so one reply is lost. The engine then settles
it from an authenticated `bug view`.

A check after `replay` reopens the journal through `JournalStore`. It requires that one record
was settled by reconciliation, that its output shows the bug in `restricted`, and that
`estimated_time` and `remaining_time` are both floats. It prints both.
All later stages use the real `bzr`.

The README smoke section describes the new stage. ADR 0009 gets a dated note answering its two
grounds against a live proof: this script gates PRs that touch its
workflow's paths, and it interrupts no process.

Excluded: a live resume after a killed runner, a changed scenario digest, and a report of each
read's auth mode. Nothing under `src/` or `scenarios/` changes.

### Failure model

1. **Actors and deployments:** a local operator on Linux or macOS (bash 3.2) and the CI job,
   against the loopback fixture.
2. **Invariants:** the wrapper alters no argument or payload; a real `bzr` failure keeps its own
   status and message; the run fails if no reply was lost; the state root is still removed.
3. **Accepted:** the float values are Bugzilla's `0.0` defaults, because the restricted bug
   declares no estimate; the type is what the journal admits. An unrelated `bzr` failure that
   happens to reconcile on another event fails the check, which is a loud stop.
4. **Covered elsewhere:** recovery through `resume`, for the five actions ADR 0009 names, in
   `tests/test_fault_injection.py`.

## Success

1. The run prints `47 executed, 1 reconciled` and the check prints both float fields.
2. `verify` reports 0 divergences, before and after the checkpoint restore, and `resume` reports
   48 already complete.
3. With the injected loss disabled, the run stops at the check with a message naming the cause.
4. README and the ADR 0009 note match the script.

## Validation

- Mode: focused-test. Contract: the check (Success 1, 3). `tests/smoke_scenario.sh`; red: a live
  run with the wrapper's match disabled exits non-zero at the check. Green:
  `BZR_LIVE_BZR=<v0.11.0> make smoke` on a reset fixture.
- Mode: focused-test. Contract: later stages (Success 2); same green run.
- Mode: focused-test. Contract: wrapper pass-through (failure model 2). A one-off run of the
  extracted wrapper over a stub `bzr`, under bash 5 and 3.2, recorded in the PR; red: a copy that
  drops a failing status.
- Mode: task-test-not-applicable. Surface: README and ADR prose (Success 4); no executable reads it
  except the README revision check, which runs unchanged in `make test`.
