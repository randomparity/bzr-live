# Send refused payloads and custom fields through `bzr --field-json` (issue #85)

## Problem

Replay refuses hyphenated flag names (D1), create-time hours and custom fields (G1, G4), a
version update (G2) and a cleared milestone (G3), and writes custom fields over REST. Live
probes at `bzr` v0.11.0 (`5137b98f`) stored each of these through `bzr`, with one exception:
`Bug.create` overwrites `remaining_time` with a non-zero estimate.

## Scope

- `bug.create`: hours and `custom_fields` go in `--field-json` beside `--from-json`, in one
  request. Remaining hours that a different estimate would overwrite stay refused, on
  Bugzilla's grounds. The null-`version` refusal drops the premise G9 retracted.
- `bug.update`: `version`, and a null `milestone` as JSON null, go in `--field-json`, and
  reconcile compares both. Bugzilla stores the cleared milestone as `---`, also a new bug's
  default. A null `version` stays refused, on Bugzilla's grounds.
- `bug.flag`: the name check goes.
- `bug.custom-field-set`: `bzr bug update --field-json`, owned by `BugCustomFieldHandler`
  instead of the REST helper in `provision/adapters.py`. The helper goes, with its one caller,
  `ReplayContext.rest`, its exports, the HTTP opener and the journal's
  `bugzilla-rest-custom-field` value. No compatibility path stays.
- `verify` folds the released values: create-time custom fields; `version` on update, with its
  history row but no ordering claim; a cleared milestone as `---`. Create-time remaining hours
  are reported unverifiable, as on update.
- Records: the register, dated notes in ADRs 0002, 0004, 0006, 0008 and 0009, and the
  README's `bzr` version list.

Excluded: upstream filing, scenario format or committed scenario changes, `AGENTS.md`.

### Failure model

1. **Actors and deployments:** one operator replaying a scenario on a local fixture.
2. **Invariants:** a refused payload stops before any mutation; one event is one `bzr` write;
   the API key stays out of argv and the journal.
3. **Accepted:** a journal written by the old route no longer loads; reset and replay. An
   actor outside `timetrackinggroup` would lose a create-time estimate silently; stock
   `editbugs` covers each fixture account, and `verify` reports the difference. `bzr` older
   than v0.10.0 has no `--field-json` and fails with a usage error.
4. **Covered elsewhere:** reconciling `estimated_hours` (#104); the smoke script's
   unprobed-findings list (#107).

## Success

1. Each released payload builds the arguments above and is stored live.
2. The overwritten-hours and null-`version`-on-update refusals name Bugzilla.
3. `verify` asserts the released values, or says it does not check them.
4. No REST write path is left in `src/`.
5. D1 and G1 to G4 record the live results.

## Validation

- focused-test, criteria 1 and 2: `tests/test_replay.py` build, reconcile and refusal cases;
  red: the refusals raise, and an unapplied version update advances.
- focused-test, criterion 3: `tests/test_verify_expected.py` fold cases; red: values absent.
- focused-test, criterion 4: `tests/test_journal.py` rejects the old boundary value; red: it
  is accepted.
- task-test-not-applicable, criterion 5: only a reader can judge the prose.
- Live: a scratch scenario with each released payload, replayed and verified, then
  `make smoke` at v0.11.0 on a fresh fixture.
