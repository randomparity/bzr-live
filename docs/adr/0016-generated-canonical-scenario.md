# ADR 0016: The canonical scenario is generated, and its output is committed

## Status

Accepted

## Context

Issue #69 asks for a scenario of at least 300 bugs and 1,200 events. ADR 0007 committed the
smoke scenario hand-authored and rejected a generator, on the judgment that "a 47-event
stream is small enough to read". At 1,200 events it is not: the file cannot be reviewed line
by line, and keeping it consistent by hand (every update must change something, every
reference must resolve backward, the dependency graph must stay bounded) is not practical.

## Decision

`scripts/generate-canonical-scenario` writes `scenarios/canonical/`, and the output is
committed. The script holds the narrative (products, people, bugs, their causes) as fixed
tables and derives the event stream from them by index arithmetic: standard library only, no
randomness, no clock, no environment input. A test regenerates into a temporary directory and
requires every file to be byte-identical to the committed one.

The committed files remain the scenario: the loader, replay and verify read them and never
run the script. The reviewable artifact is the script; a change to the scenario is a change
to the script followed by regeneration, never a hand edit.

This does not revise ADR 0007 for the smoke scenario, which stays hand-authored.

## Consequences

- Reviewing what the scenario declares means reading the script, or querying the output.
- A hand edit to `scenarios/canonical/` fails `make test`.
- The CI path filters of `scenario-contract.yml` name the generator alongside `scenarios/**`
  and `tests/**`, so a pull request that edits only the generator runs that test in CI.
- Any change to the script that moves the output changes the scenario digest, so journals and
  checkpoints written against the old content are stale (ADR 0006), and the recorded live
  proof no longer describes the committed scenario.
- The committed JSONL is large and its diffs are noisy.

## Considered & rejected

- **Hand-author the canonical scenario, as ADR 0007 did for smoke.** judgment: cost; 1,200
  interdependent events cannot be kept consistent or reviewed by hand.
- **Commit only the generator and build the scenario when needed.** judgment: fit; issue #69
  asks for a committed `scenarios/canonical/`, and ADR 0007's operator-facing tree is data an
  operator loads by path.
- **Generate from a seeded random source.** judgment: complexity; index arithmetic over fixed
  tables is deterministic without depending on the `random` module's sequence staying stable.
