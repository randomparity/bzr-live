# 0021. Separate the triage baseline from the attachment experiment

## Status

Accepted (2026-12-26)

## Context

Issue #168 needs a restricted dependency and two kinds of request. Consumers
need to know which state they can reproduce with replay alone.

## Decision

Give triage its own scenario and reviewed end boundary. Keep the attachment
public and unflagged through acceptance. Test the request separately, after
checking reader identities, visibility and bug flag participants.

## Consequences

The experiment needs disposable state. The journal describes only the baseline.
A fresh replay restores the starting point on a fresh fixture.

## Considered & rejected

- **Reuse canonical unchanged.** verified: `scripts/generate-canonical-scenario`
  at d76086e rejects a restricted dependency in `link`.
- **Add an attachment flag event.** verified: #168 requires a post-replay
  action and `src/bzr_live/scenario/loader.py` at d76086e limits flag events to bugs.
- **Use a manual checklist.** judgment: overlooking a matching request with
  the wrong setter would be too easy.
