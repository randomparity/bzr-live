# Scheduled smoke run against current bzr: design

Issue #114. Amends [ADR 0010](../../adr/0010-ci-gated-live-scenario-proof.md).

## Problem

The pull-request gate builds one pinned `bzr` revision. A regression on `bzr`'s default branch
goes unnoticed until someone moves the pin or runs the smoke checks by hand.

## Scope

A new workflow, `bzr-head-smoke.yml`, with one job on `ubuntu-24.04`:

- Triggers: `schedule`, Mondays at 06:17 UTC, and `workflow_dispatch` with an optional
  `bzr_revision` input. No `pull_request` or `push`, so it cannot block a pull request.
- It clones `bzr` once, outside the workspace, and resolves the input, or the default branch when
  the input is empty, to a full commit SHA. The input reaches the script only through `env`.
- It checks that SHA out and runs `rustup toolchain install`, which reads the revision's own
  `rust-toolchain.toml`, then `cargo install --path . --locked`.
- It logs this repository's SHA, the `bzr` SHA and `bzr --version`.
- `make up`, `make smoke`, `make search-policy-smoke`, each as its own step, then `make clean`
  whatever happened.

The checkout, uv, apt and cleanup steps are copied from `container-lifecycle.yml`, which is not
edited. A failed run is the only signal: no issue is filed and nobody is notified by this code.
Weekly suits a check nobody waits for. The README says how to dispatch it. No ownership changes.

### Failure model

- Actors and deployments: GitHub's scheduler, and someone with write access dispatching by hand,
  on a hosted x86_64 Linux runner.
- Invariants at stake: a failed check is never a green run; the pull-request gate stays pinned; the
  log names the revision that was tested.
- Accepted failure classes:
  - Unpinned `bzr` code and its build scripts run in the job. The job has a read-only token, no
    secrets, and a disposable runner.
  - A network or crates.io failure also turns the run red. The failed step's name tells them apart.
  - GitHub disables a schedule after 60 days without repository activity. The README says so.
  - A revision not reachable from `bzr`'s branches or tags is refused.
- Covered elsewhere: the pinned gate, `container-lifecycle.yml`.

## Success

The frozen criteria in issue #114's `WORK:SCOPE` record. Before merge, the workflow's own steps are
run locally, in order, against `bzr`'s current default branch; then with a broken smoke step, to
show the job fails. The first hosted run follows the merge.

## Validation

- Triggers exclude pull requests and pushes: `focused-test`,
  `BzrHeadSmoke.test_it_never_runs_for_a_pull_request_or_push`; red because the file is absent.
- Smoke, then search policy, on one fixture with the built binary, and no step tolerates failure:
  `focused-test`, `BzrHeadSmoke.test_both_checks_run_in_order_and_can_fail_the_job`; same red.
- The dispatch input is only read through `env`: `focused-test`,
  `BzrHeadSmoke.test_the_revision_input_never_reaches_a_script_inline`; same red.
- Green for all three: `uv run --python 3.11 python -m unittest tests.test_ci_workflow_gates -v`.
- README passage and ADR amendment: `task-test-not-applicable`; prose with no executable reader.
