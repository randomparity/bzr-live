# 0019. Resolve reviewed release aliases from the replay journal

## Status

Accepted (2026-12-26)

## Context

A payments query can return the right number of bugs with one wrong member.
Server IDs depend on the run. The CLI team needs an independent comparison (#166).

## Decision

Keep reviewed aliases in the pinned checkout. Test them against the existing
scenario fold. After strict acceptance, resolve IDs using the completed journal
for the same digest and exact boundary. Refuse incomplete or ambiguous mappings.

## Consequences

A scenario change requires reviewing membership alongside [coverage](0018-acceptance-coverage.md).
The operator must keep the state root with its database and start fresh after a reset.

## Considered & rejected

- **Keep counts alone.** verified: [ADR 0018](0018-acceptance-coverage.md)
  leaves equal-count substitutions uncovered.
- **Discover IDs via CLI queries.** verified: #164 requires independent expectations.
- **Publish another format.** judgment: a second schema adds maintenance for
  consumers already running a pinned checkout.
