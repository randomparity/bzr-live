# Cover the payloads released by issue #85 in the smoke scenario (issue #151)

## Problem

Issue #85 made replay send payloads it used to refuse. No committed scenario declares them, so
`make smoke` and CI would not notice a later `bzr` that breaks one.

## Scope

Declare each payload in `scenarios/smoke`, on a bug that carries no other claim it could disturb:

| Payload | Where | Actor |
|---|---|---|
| `estimated_hours` on create | `cart-slow-render`, 4.5 | developer |
| `remaining_hours` on create, no estimate | `cart-stale-total`, 1.5 | triager |
| `custom_fields` on create, all three types | `inv-late-post` | releaser |
| `version` on update, v2 to v1 | `cart-quantity-reset` | triager |
| null `milestone` on update | `cart-empty-crash`, created with `checkout-m1` | triager |
| flag type `needs-info`, requested | `pay-timeout-3ds`, asking the reporter | developer |
| `needs-info`, cleared | `pay-timeout-3ds` | reporter |

- The scenario stays at 20 bugs and grows from 48 to 52 events. The four new events go before
  `restrict-refund-rounding`, which stays last and keeps its discarded reply.
- `cart-empty-crash` gains a milestone on its create, so that clearing it changes something.
- The estimate and the remaining time are on separate bugs, because Bugzilla overwrites the
  remaining time when both are given and differ.
- One offline test names the payloads, so that removing one fails without a server.
- Counts and the pinned digest follow: `README.md`, the header of `tests/smoke_scenario.sh`,
  `tests/test_smoke_scenario.py`.

A clean extension; no ownership changes and nothing under `src/`. Excluded: scenario format
changes, `scenarios/canonical`, new verifier checks.

### Failure model

1. **Actors and deployments:** an operator or a CI job running `make smoke` on a fresh fixture.
2. **Invariants:** exactly one reconciled event, the one whose reply is discarded; the first
   `bug.create`, which the checkpoint probe mutates, is unchanged; no result depends on timing.
   Bugzilla joins one actor's same-second rows for one field on one bug. Each new history row is
   the only one for its bug and field, except the flag's two, which have different actors.
3. **Accepted:** a journal written against the old digest no longer loads; reset and replay.
   A denied hyphenated flag and one without a requestee stay uncovered; the issue asks for one
   request and one clear.
4. **Covered elsewhere:** the runbook's figures (issue #107).

## Success

1. `scenarios/smoke` declares the seven table rows, with 20 bugs.
2. `make smoke` at `bzr` v0.11.0 on a fresh fixture reports 0 divergences, 0 unverifiable and one
   reconciled event.
3. A `bzr` that drops `--field-json` fails the smoke run.
4. The published counts and the digest match.

## Validation

- focused-test, criteria 1 and 4 (digest): `tests/test_smoke_scenario.py`; red: the payload test
  finds none and the digest differs; green: `python -m unittest tests.test_smoke_scenario`.
- focused-test, criteria 2 and 3: `make smoke` live; red: through an uncommitted wrapper that
  drops `--field-json`; green: the real `bzr`.
- task-test-not-applicable, criterion 4 (prose counts): only a reader compares `README.md` with
  the live run's output.
