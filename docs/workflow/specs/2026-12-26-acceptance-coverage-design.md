# Acceptance coverage for smoke and canonical scenarios

## Goal

Prevent coverage loss from passing the two smoke checks or a canonical verification
(#165, [ADR 0018](../../adr/0018-acceptance-coverage.md)). Keep the verification
reads, findings and ordinary exit behavior intact.

## Global Constraints

Use Python 3.11+ with no new dependencies and Bash 3.2-compatible smoke commands.
Support Linux x86_64 and macOS arm64. Keep keys private, use the selected bzr and
limit the bridge to setup. Preserve the pinned and weekly checks.

## Success

Select the baseline by validated scenario name, full digest and event. Use the
last event when no stop was requested. The reviewed minima are 73 for complete
smoke, and 722, 998, 1130 and 1174 for canonical intake-closed, active-triage-closed,
release-blocker-analysis-closed and post-release-cleanup-closed respectively.
Review digest and floor updates against live evidence in a PR.

Only verify accepts the opt-in switch. Use the verifier's existing totals.
Require a completed result meeting the minimum with zero divergences and zero
unverifiable findings. Keep original findings and refusal reasons. Report scenario,
digest, boundary and deficit, identifying missing evidence when there is no total.
Name unavailable metadata if validation fails before the digest exists.

Require a fresh success line from each smoke verification before proceeding.
Print the stage and retain the verifier's output and exit failures. Document strict
canonical checks before saves. Record fixture and selected CLI revisions with the
run through CI and operator instructions (#164).

## Failure model

- Actors and deployments
  - Local fixture operators and pinned or weekly CI jobs.
- Invariants and assets at stake
  - Two distinct smoke successes and the requested canonical check. No waived refusals.
  - No credential or runner state contents in added diagnostics.
- Accepted failure classes
  - A changed scenario can require fresh review even if its counts are stable.
- Covered elsewhere
  - Same-count alias changes (#166), checkpoint reuse (#167), focused fixture (#168)
    and CLI assertions (randomparity/bzr#1514).

## Threat model

- Added boundary. The operator or CI selects a boolean CLI option. No widened permissions.
- Actors. The fixture trusts its local operator and selected binary as before.
- Controls. Reject use on mutation commands before setup. Match validated scenario data
  to reviewed constants and compare the success line as data. Expose no extra key data.
- Out of scope. Hostile local code and remote hosting are outside this disposable fixture.
