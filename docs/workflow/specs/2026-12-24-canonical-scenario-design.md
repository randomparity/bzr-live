# Generated canonical scenario (issue #69)

Written 2026-12-24. It describes replay and verify as they were then; #59, #67, #78 and #79 have
since changed some of the limits it works around.

## Problem

`scenarios/` holds only `smoke` (48 events, 20 bugs), so `bzr` cannot be exercised against a
realistically sized population (issue #69, first piece of #8).

## Scope

A generator, its committed output, offline tests, one ADR
([0016](../../adr/0016-generated-canonical-scenario.md)) and a README section. The scenario
contract, loader, replay, verifier and containers do not change.

Units:

- `scripts/generate-canonical-scenario [OUTPUT_DIR]` (default `scenarios/canonical/`): fixed
  narrative tables plus a scheduler that writes `scenario.json`, `resources.json`,
  `events.jsonl` and `assets/`.
- `tests/scenario_guards.py`: the guards now private to `tests/test_smoke_scenario.py`, as a
  mixin both scenario tests use.
- `tests/test_canonical_scenario.py`: counts, content, determinism, guards.

Population: one company's platform around a 4.0 release. 6 products with 4 components each,
at least 30 users, at least 300 bugs, at least 1,200 and fewer than 1,400 events (the upper
bound keeps the live run near the issue's estimate).

Event order has four phases, each closed by a release-manager comment whose event name is the
stopping point (`replay --through` / `verify --through`): `intake-closed`,
`active-triage-closed`, `release-blocker-analysis-closed`, `post-release-cleanup-closed` (the
last event).

Authoring rules the generator follows, because replay or verify fails otherwise (no private
comment on a restricted bug: the outsider read; no edge: #67; no time field: #59; no
milestone clear: finding G3):

- Creates declare a version and no estimate, remaining hours, duplicate or custom field.
- Status follows Bugzilla's stock workflow: CONFIRMED to IN_PROGRESS or RESOLVED;
  IN_PROGRESS to CONFIRMED or RESOLVED; RESOLVED to CONFIRMED or VERIFIED; VERIFIED to
  CONFIRMED. Every move to RESOLVED declares a resolution; no other move does.
- A duplicate is never reopened or changed in status again: the verifier's fold keeps its
  duplicate target.
- Multi-select values are declared in sorted order, which the history comparison expects.
- A private comment or attachment is written by an insider. A flag requestee on a restricted
  bug is a member of its groups. An `attachment.update` declares no description: when
  this was written, replay sent it as the whole summary while the verifier expected the marked
  form. Since #78 replay sends the marked form too.
- Every declared update value differs from the current one. A new bug is already `CONFIRMED`
  (observed on the fixture), so that status is declared only as a reopening.
- A multi-select custom field is written once per bug: Bugzilla's history records only the
  added values. Flags are never cleared with `X`. No milestone or assignee is cleared.
- Marking a duplicate adds its reporter to the target's CC on the server, so no later `cc`
  declaration on that target adds that user.
- Dependency components hold at most 9 bugs, so no walk exceeds bzr's 10-hop bound.
- A restricted bug: every later actor is a member, no private comment, no time field, no
  dependency or duplicate edge. The first insider actor, which the verifier reads as, is a
  member of every bug group.

Estimated, remaining and work hours are declared and stay `unverifiable` (issue #59); the
change does not claim they are asserted.

### Failure model

1. **Actors and deployments:** an operator or CI job running offline tests; an operator
   loading the scenario into the loopback fixture with bzr v0.11.0 (the `bzr` on PATH may be
   older and stops `verify` at the restricted bug, finding D12).
2. **Invariants:** committed files equal the generator's output; the live replay and verify
   complete with 0 divergences; a payload `bzr` cannot express is recorded, never rewritten.
3. **Accepted:** the scenario declares no `attachment.update` description, no second write
   of a multi-select field and no flag clear, because the fixture's replay and verify cannot
   confirm them (follow-up candidates, not `bzr` findings); the live canonical run is not in CI, so a later change to replay, verify or
   the containers can break it unnoticed (approved exclusion); the offline tests model only
   the server behaviours listed above, so the live run is the proof; chain-ordering ties can
   report `unverifiable` without failing.
4. **Covered elsewhere:** time-field waivers (#59), restricted link neighbours (#67), demo
   runbook (#71).

## Success

1. The scenario loads, passes every handler's `check_supported` and `check_link_bound`
   offline, and an offline test asserts the minimum counts and each content kind: a
   cross-product chain of at least 4 bugs, cross-product diamonds, duplicates, status changes
   and reopenings, assignee changes, CC lists, group-restricted bugs, private comments,
   attachments with obsolescence, flags, estimates and work time, keywords, milestones, and
   text, single-select and multi-select custom field writes.
2. Regenerating into an empty directory gives the same file set with identical bytes.
3. ADR 0016 records why this scenario is generated.
4. A restricted bug is written by `bzr` and read back by the verifier.
5. One full provision, replay and verify of the committed files on a fresh fixture with bzr
   v0.11.0 reports 0 divergences; the PR states durations, host facts and the bzr revision.
6. Any new limit of `bzr` met while authoring is recorded in `docs/bzr-findings.md`. If one
   makes a declared value fail at replay or verify, the change stops and reports Success 5 as
   unmet; the declaration is not dropped or weakened to pass.
7. The four stopping points above exist in that order and the last one is the last event.

## Validation

- Mode: focused-test. Contract: counts, content, order (Success 1, 4, 7).
  `tests/test_canonical_scenario.py`; red: the scenario directory does not exist.
- Mode: focused-test. Contract: byte-identical regeneration (Success 2). Same file; red: a
  one-byte edit to a committed file.
- Mode: focused-test. Contract: authoring rules (Scope). `tests/scenario_guards.py` and the
  canonical tests; red: a controlled fault in a loaded scenario.
- Mode: task-test-not-applicable. Surface: ADR and README prose (Success 3); no executable
  reader beyond the existing README revision check.
- Live (Success 4, 5): provision, replay, verify with `scripts/` unchanged afterwards.
