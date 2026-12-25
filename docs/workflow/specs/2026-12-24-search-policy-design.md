# Search policy: design

Issue #14. Decision record: [ADR 0017](../../adr/0017-search-policy-through-bugzilla-parameter.md).

## Problem

The fixture accepts a bug search with no criteria. Production installations refuse one with code
1000, so the fixture cannot show how `bzr` handles that refusal.

## Measured before design

Bugzilla `644c66f4`, `bzr` v0.11.0, with the parameter changed on a running fixture:

- 40 of 40 requests sent right after the change were refused, so no Apache restart is needed.
  `Bugzilla->params` reads the file once per request.
- The parameters file kept owner `www-data` and mode 0660. Restoring the string `"1"` gave back
  the same bytes.
- Refused with 400 and code 1000: no parameters at all, or only `limit` (with or without `offset`),
  `include_fields`, `order`, an unknown field or an empty `product`; also `quicksearch=ALL`.
  Accepted: `/rest/bug/1`, `id=1`, `creation_time`.
- `bzr bug list` and `bzr bug list --limit 1` exit 4 with `type: api` and `api_code: 1000`. `bzr`
  adds no criteria of its own. `whoami`, `bug view 1` and `bug list --id 1` still work, so auth
  detection is unaffected. Nothing here is a `bzr` finding.

## Design

- `bridge.pl`: `set-search-policy` takes `{"policy": "permissive"|"restrictive"}`. Any other value
  is an error and changes nothing. It writes the parameter, reads the file back, and replies with
  the policy.
- `BridgeClient.set_search_policy(policy)`: refuses an unknown name before running anything and
  raises if the reply does not name the requested policy.
- `tests/search_policy_smoke.sh`, run by `make search-policy-smoke`: takes a bug and its product
  from the unfiltered search, so it needs a loaded scenario but does not care which one.
  1. The bridge refuses an unknown policy. Then, without any policy having been set, the unfiltered
     search succeeds, raw and through `bzr`.
  2. Restrictive: it is refused, raw and through `bzr`, and so is one carrying only `limit` and
     `include_fields`. Reading the bug, and searching its product with a limit, work both ways.
  3. Permissive again: the raw unfiltered search succeeds.
- The exit trap always sets the policy to permissive. A run that finds the fixture restrictive
  fails at step 1 and repairs it, so the next run passes.
- CI runs it after `make smoke`, which leaves a scenario loaded, and before `make
  checkpoint-smoke`.

The bridge remains the owner of setup writes; no caller moves.

## Failure model

- Actors and deployments: one operator, or one CI job, on a loopback fixture.
- Invariants at stake: the fixture is permissive when the test ends; a refusal that did not come
  from Bugzilla is never reported as a pass.
- Accepted failure classes:
  - `SIGKILL` or a stopped container during the test leaves the policy restrictive. The README
    gives the command that restores it.
  - Another client using the fixture during the test sees the restrictive policy. The fixture has
    one user.
  - Each run adds one administrator API key to the fixture. All its data is throwaway.
- Covered elsewhere: response shapes, #13 (closed as not planned).

## Success

Issue #14's criteria as frozen in its `WORK:SCOPE` record. The live test must also fail when the
switch to restrictive is skipped.
