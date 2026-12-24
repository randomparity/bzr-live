# Move the proven `bzr` floor to v0.11.0 (issue #50)

## Problem

CI builds `bzr` `63abb94e`. The floor moves to v0.11.0
(`5137b98f34f5222d001e8fa9fc6d5a507602c4c8`); `tests/test_ci_workflow_gates.py`
requires CI's pin to start with the revision `README.md` names, but restamping
`README.md` belongs to #51. Both cannot hold without changing the test.

## Scope

- `.github/workflows/container-lifecycle.yml`: change the `--rev` SHA and the
  comment sentence saying the revision is the one `README.md` states.
- `tests/test_ci_workflow_gates.py`: besides the existing prefix rule, accept
  exactly the pair (new SHA pinned, `63abb94e` in README). Any other divergence
  still fails. The PR body hands #51 the exception's deletion.
- No ownership transition, fixture, verifier or record edits: the tiers pass
  unchanged. Changed behaviour (stale `estimated_hours` waiver, D12 retired) is
  reported in the PR for #59, #52, #53.

### Failure model

1. **Actors and deployments**
   - CI job and local operator, loopback fixture.
2. **Invariants and assets at stake**
   - CI builds the revision the tiers were proven at.
   - A later pin change must not pass unnoticed against README.
3. **Accepted failure classes**
   - README names the old floor until #51: ordering set by the issue.
4. **Covered elsewhere**
   - Restamps and measurements: #51, #52, #53. Waiver: #59.

### Threat model

- No boundary added or widened; the existing third-party build moves revision.
- Actor: whoever can change `randomparity/bzr`. Trust rests on that repository.
- Control: full SHA and `--locked`. Out of scope: auditing `bzr`'s dependencies.

## Success

1. `make smoke`, `tests/replay_smoke.sh`, `make checkpoint-smoke` green;
   `$BZR_LIVE_BZR --version` reads `bzr 0.11.0 (5137b98f)`; smoke and replay
   smoke each start from a reset fixture; the PR body carries timings and host
   facts. `checkpoint-smoke` never runs `bzr`.
2. CI pins the full SHA and the Container lifecycle job passes.
3. `make check` and `make test` green.
4. `README.md`, `docs/adr/`, `docs/bzr-findings.md` and `src/` unchanged.

## Validation

- Contract: CI pin and README agree, or form the one named pair.
  `Mode: focused-test`: `tests/test_ci_workflow_gates.py`
  `PinnedBzrRevision`. Red: after changing the workflow pin alone, the existing
  assertion fails. A small predicate also rejects (other SHA, `63abb94e`) and
  (new SHA, other README revision). Green:
  `uv run --python 3.11 python -m unittest tests.test_ci_workflow_gates`.
- Contract: the live tiers work at v0.11.0. `Mode: focused-test`: the three
  tier commands above; red is a non-zero exit.
- Contract: the workflow comment. `Mode: task-test-not-applicable`: prose in a
  YAML comment that no program reads.
