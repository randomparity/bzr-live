# Scheduled smoke run against current bzr: design

Issue #114. Amends [ADR 0010](../../adr/0010-ci-gated-live-scenario-proof.md).

## Problem

The pull-request gate builds one pinned `bzr` revision. A regression on `bzr`'s default branch
goes unnoticed until someone moves the pin or runs the smoke checks by hand.

## Scope

A new workflow, `bzr-head-smoke.yml`: one job on `ubuntu-24.04`, limited to 45 minutes, with a
read-only token.

- Triggers: `schedule`, Mondays at 06:17 UTC, and `workflow_dispatch` with an optional
  `bzr_revision` input, a commit SHA or tag. Nothing else, so it cannot block a pull request.
- It clones `bzr` outside the workspace and resolves the input, or the default branch when it is
  empty, to a full commit SHA. The input reaches the script only through `env`.
- It checks that SHA out and runs `rustup toolchain install`, which reads the revision's own
  `rust-toolchain.toml`, then `cargo install --path . --locked`.
- It logs this repository's SHA, the `bzr` SHA and `bzr --version`.
- `make up`, `make smoke` and `make search-policy-smoke` are separate steps, then `make clean`
  always runs.

The checkout, uv, apt and cleanup steps are copied from `container-lifecycle.yml`, which is not
edited. A failed run is the only signal: a value `bzr` stops returning counts as unverifiable and
stays green. Weekly suits a check nobody waits for. The README says all this. No owner changes.

### Failure model

- Actors and deployments: GitHub's scheduler, or someone with write access dispatching by hand,
  on a hosted x86_64 Linux runner.
- Invariants at stake: a failed check is never a green run; the pull-request gate stays pinned; the
  log names the revision that was tested.
- Accepted failure classes:
  - Unpinned `bzr` code runs in the job, which holds no secrets on a disposable runner.
  - A network failure also turns the run red. The log tells them apart.
  - GitHub disables a schedule after 60 days without repository activity. The README says so.
  - A pull request editing only this workflow runs no tests: `scenario-contract.yml` does not list
    it, and is outside this change. Reported as a follow-up.
- Covered elsewhere: the pinned gate, `container-lifecycle.yml`.

## Success

The frozen criteria in issue #114's `WORK:SCOPE` record. Before merge, the workflow's shell steps
except apt run locally under `bash -e` against current `bzr`; a broken smoke step must stop them
with a nonzero exit. The first hosted run follows the merge.

## Validation

Each test must also fail under one controlled fault.

- Exact triggers and `contents: read`: `focused-test`, `BzrHeadSmoke.test_it_gates_nothing`.
- Locked build, then smoke, then search policy with that binary, no failure tolerated:
  `focused-test`, `BzrHeadSmoke.test_both_checks_run_and_can_fail_the_job`.
- The input is read only through `env`: `focused-test`,
  `BzrHeadSmoke.test_the_revision_input_is_never_inlined`.
- Command: `uv run --python 3.11 python -m unittest tests.test_ci_workflow_gates -v`; first red
  because the workflow is absent. The local run proves resolution, toolchain and logging.
- README and ADR text: `task-test-not-applicable`; prose with no executable reader.
