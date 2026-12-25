# Require bzr's JSON success envelope (#116)

## Problem

`bzr --json` wraps each success reply as `{"schema_version": ..., "data": ...}`. `_payload`
in `src/bzr_live/provision/adapters.py` unwraps `data` when present and otherwise returns the
reply as it is; `BzrClient.write` also turns empty output into `{}`. Two smoke probes copy that
tolerance. A client that loses its envelope therefore passes unnoticed.

## Scope

- `_payload` raises `ProvisionError` unless the reply is an object holding both fields. The
  message names the command and each missing field. Extra fields such as `meta` are ignored.
- `write` drops its empty-output case, so an empty reply fails as "reply was not JSON".
- The checkpoint probe (`tests/smoke_scenario.sh`) and alias probe (`tests/replay_smoke.sh`)
  apply the same rule inline, with no shared shell library.
- Test doubles that answer without the envelope gain it.
- README.md says what the check after the smoke replay has required since #115.

`_payload` stays the one owner for provision, replay and verify; no caller changes.
At v0.11.0 (`5137b98f`) and main (`41d552e8`), the bzr commands these three send write their
`--json` success reply through the `JsonEnvelope` writers in `src/output/formatting.rs`, which
emit both fields. Main can add `meta`.

### Failure model

- Actors and deployments: an operator or the live CI job, running a chosen bzr against the
  loopback fixture.
- Invariants: a malformed read stops before a mutation that depends on it; errors never carry
  an API key.
- Accepted: field types and version values are not checked, because the issue excludes pinning
  a version. After a malformed reply to a replay write, the engine settles the event from a
  read, as ADR 0006 decides for unparseable replies, and reports `reconciled` without the
  cause; `make smoke` fails on any reconciled event but its own, `make replay-smoke` does not.
  A malformed `whoami` keeps the executor's advice to remove the admin key.
- Covered elsewhere: bzr's error replies (`_structured_error`), and Bugzilla's REST and bridge
  replies (their own parsers).

## Success

1. A read or write whose exit-zero reply lacks `schema_version`, `data` or both raises, naming
   the command and the missing fields; an empty one raises "reply was not JSON".
2. A malformed read while provisioning classifies resources stops it before it creates any.
3. Envelopes from both revisions, with or without `meta`, yield their `data`.
4. Both probes fail on a reply missing either field and name it.

## Validation

- `BzrClient` envelope rule (1, 3): `focused-test`, `tests/test_provision.py`, for read and
  write; red because the bare payload, or `{}` for an empty write, is returned.
- Malformed classification (2): `focused-test`, `tests/test_provision.py`; red because
  provisioning goes on to create the absent resources.
- Alias probe (4): `focused-test`, `tests/test_replay_smoke_alias.py`; red because the script
  passes.
- Checkpoint probe (4): `focused-test`, `tests/test_smoke_reply_loss.py`, extended past verify
  with `scripts/checkpoint` stubbed; red because the bug id is accepted.
- README sentence: `task-test-not-applicable`; prose that no program reads.
- Real envelopes (3): `make smoke` and `make replay-smoke` against bzr v0.11.0.
