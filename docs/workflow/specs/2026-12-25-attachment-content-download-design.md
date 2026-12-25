# Check attachment bytes by downloading them (#129)

## Problem

`verify` hashes the base64 `data` in the `bzr attachment list` reply. `bzr` `26982e74` removed
`data` from that reply. On a `bzr` with that change, `verify` reports every declared checksum as
unverifiable and still passes. Measured: 3 unverifiable at v0.11.0, 5 at `0381ad21`; the extra
two are the smoke scenario's two attachments.

## Scope

- `BzrClient.read_bytes` runs a command and returns its stdout unchanged. A nonzero exit raises
  `ProvisionError` with `bzr`'s stderr, including for a missing object.
- `ServerReader.attachment_bytes(id)` runs `attachment download --out=- -- <id>` as the reader.
  A failure becomes a `VerifyError` naming the attachment, the actor and `bzr`'s message.
- `check_attachments` takes that read as a function and calls it once for each attachment it
  located, with the id from the list reply. It compares the SHA-256 with the declared one. The
  base64 path and its `unverifiable` result are removed.
- The list read drops `--api hybrid`, which it needed only for `data`. `comment list` keeps it.
- ADR 0008 (amended), findings D8 and D9, `README.md` and the affected comments are corrected. A
  new register entry records randomparity/bzr#1494.

`BzrClient` stays the only subprocess owner. There is no ownership transition, and the runner is
the only caller to change.

### Failure model

- Actors and deployments: an operator or a CI job, against the loopback fixture, with `bzr`
  v0.11.0 or later.
- Invariants: a lost or failed read never passes as checked; the API key never
  enters argv.
- Accepted: an older `bzr` that reads anonymously reports a private attachment as absent, because
  README.md requires v0.11.0. One more process runs per declared attachment. A download is held
  in memory, bounded by the server's upload limit.
- Accepted: with no insider declared, a private attachment is a divergence, as before.
- Covered elsewhere: undeclared attachments and the pinned revision are excluded by the issue.

## Success

1. At v0.11.0 and `0381ad21`, `make smoke` reports 70 checks, 0 divergences, 3 unverifiable.
2. Wrong bytes on the server are one divergence naming both digests, at both revisions.
3. A failed download stops the run with `bzr`'s message.
4. Empty output and output that is not UTF-8 are hashed as they are.
5. A private or obsolete attachment is read by the insider at both revisions.

## Validation

- `read_bytes` (3, 4): `focused-test`, `tests/test_provision.py`; red because the method is
  absent.
- `attachment_bytes` and its transport (3, 5): `focused-test`, `tests/test_verify_journal.py`;
  red because no download is issued.
- Digest comparison (2, 4): `focused-test`, `tests/test_verify_checks.py`; red because the bytes
  come from `data`.
- Documents: `task-test-not-applicable`; prose that no program reads.
- Live (1, 2, 5): `make smoke` at both revisions, then changed bytes in the fixture database, and
  a private obsolete attachment read by each actor.
