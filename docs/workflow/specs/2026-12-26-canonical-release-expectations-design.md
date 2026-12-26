# Canonical release expectations (#166)

## Scope

[ADR 0019](../../adr/0019-canonical-release-expectations.md) keeps reviewed aliases
beside verification. A pinned Python consumer combines those constants with a
map of bug aliases to server IDs after strict acceptance at each stop. Extract
the verifier's prefix split for reuse with the original digest, journal guards
and fold. Leave ordinary verification, coverage policy and CLI writes intact.

## Global Constraints

Python 3.11+ via uv, standard library only. Support Linux x86_64 and macOS arm64.
Use the selected bzr v0.11.0 or later and keep both CI tracks. Keep local state
directories 0700 and key files 0600. Do not print keys.

## Success

Offline checks compare the reviewed expectations with the declared state for
Rosa Marin (#166 and the runbook). Intake pins the list-price report. Triage
pins the guest cart assigned to Priya, in progress with data loss and milestone
4.0. Blocker analysis reaches the export filename bug at depth three from the
storefront tracker. Cleanup has six trackers signed off before resolution.

Pin payments including closed bugs. The 27 retained and ten moving aliases
form 37/0 before cleanup and 27/10 afterward. Reject equal-size substitution.
Exercise those identities against one live four-stage replay after strict
verification at each stop, recording both revisions, stage and digest.

## Failure model

- Actors and deployments
  - Local fixture operator and pinned checkout consumer on the two supported hosts.
  - Offline tests also run in Linux CI.
- Invariants and assets at stake
  - Independent membership, exact boundary, completed matching journal and distinct IDs.
  - Private fabricated credentials and state.
- Accepted failure classes
  - An old journal cannot identify a database reset. Require fresh state after reset.
  - Operator edits or replay between acceptance and resolution invalidate the evidence.
    Repeat verification on stable state. The fixture has one operator.
- Covered elsewhere
  - ADR 0018 owns coverage. #167 owns checkpoint automation, #168 visibility
    and requests, and randomparity/bzr#1514 CLI product assertions and pin adoption.

## Threat model

- Added boundary: the consumer selects a local journal and event. No widened boundaries.
- Actor: trusted local operator who can select stale or incomplete state by mistake.
- Controls: load the pinned scenario, require a reviewed canonical digest and event,
  use JournalStore and verifier guards for completion, digest and later work.
  Refuse a missing or repeated bug ID. Report mismatches without reading keys.
- Out of scope: hostile local tampering and remote access under the fixture threat model.
