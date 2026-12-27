# Triage fixture for CLI acceptance

## Problem and scope

A restricted dependency can disappear from a partial read. Two requests on
one bug can make an unrelated request look relevant. Issue #168 needs known
examples for both cases. [ADR 0021](../../adr/0021-triage-fixture.md) separates
the reproducible baseline from the disposable write.

## Global constraints

Use Python 3.11+ via uv, the standard library, Docker Compose and the selected
bzr on Linux x86_64 or macOS arm64. Use the existing bridge only for setup.
Keep smoke, canonical, ordinary verification and the CI pins unchanged.

## Success

- Load standalone triage declarations. On fresh state, provision and replay.
  Check the full digest and measured floor under ADR 0018. Resolve aliases
  from that completed journal. Record both revisions, stage, digest and outcome.
- Authenticate member and nonmember. Both can read the public root and
  genuinely clear control. The sole dependency is open and restricted.
  Check group membership and exclude incidental access. Require the member
  to read the blocker and the nonmember to get explicit inaccessible.
- Require two distinct pending bug flags on root with exact setter and
  requestee pairs, one between readers and one involving neither. Request
  and clear a control flag. Check the public attachment starts unflagged.
- Only then request its flag with bzr, in reverse reader direction. Check
  the attachment and parent IDs and the exact flag and participants on
  readback. Document roles for bzr issues 1506 and 1507.
- Use existing loader, verifier and journal code. Only the reviewed floor
  extends production logic. No caller migration is needed.

## Failure model

- Actors and deployments
  - Local operator on a fresh, dedicated loopback fixture. CI runs offline tests.
- Invariants and assets at stake
  - Actor keys stay private. A failed read cannot count as denied access.
  - A stale journal or incorrect participant invalidates the proof.
- Accepted failure classes
  - Interrupted experiments can leave disposable data. Recreate the fixture.
- Covered elsewhere
  - Product assertions and adoption belong to bzr issues 1506, 1507 and 1522.
  - Checkpoint automation belongs to #167.

## Threat model

- Added boundaries are the live test's selected CLI results and actor reads.
  No existing grants widen. Provision and replay keep their existing boundaries.
- Trust the local operator, checkout, selected binary and Docker. Treat
  responses and group membership as evidence requiring checks.
- Keep keys in owner-only temporary state via KeyStore. Use actor-specific
  clients and a numeric loopback port. Check identity and matching IDs,
  require inaccessible code 102, and fail on malformed or failed reads.
  Report the failed check without printing credentials.
- Hostile local users and remote deployment are outside this disposable fixture.
