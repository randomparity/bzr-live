# Stop verify when a declared private attachment cannot be read back (#157)

## Problem

Bugzilla leaves a private attachment out of the list, while still answering 200, for a caller outside
the insider group. A `bzr` that reads anonymously (finding D8, `bzr#713`) therefore gets a list
without it. `verify` reports that as a divergence, "declared once, observed 0 times", which says the
replay wrote the wrong thing. The journal already shows the attachment was written. For a private
comment, an estimate or a remaining time missing for the same reason, `verify` stops and explains.

## Scope

- `check_attachment_transport` in `src/bzr_live/verify/runner.py`, beside `check_comment_transport`,
  raises `VerifyError` when a declared private attachment's marker is in no summary of the insider's
  `attachment list` reply. The message names the bug, the attachment, finding D8 and `bzr#713`.
- `Verifier._one_bug` calls it before `check_attachments`, only when the scenario declares an insider.
- The two sentences about D8 and the `bzr` to use, already in two messages, become one constant that
  the three messages share.
- `check_attachments` does not change.
- ADR 0015 gets a dated amendment. Finding D8, the section on refusing reads in `README.md` and the
  docstring of `check_hours_readable` are corrected.
- No ownership moves; this extends the existing pattern.

### Failure model

- Actors and deployments: an operator or a CI job, against the loopback fixture.
- Invariants: a declared private attachment missing from the insider's reply stops the run and is
  never a divergence. A missing public attachment, and one observed twice, stay divergences.
- Accepted: a private attachment removed or made public on the server after the replay gets the
  anonymous-read message or a divergence, as a private comment does. With no insider declared the
  result is unchanged; Bugzilla accepts a private attachment only from an insider.
- Covered elsewhere: `scenarios/smoke` still declares no private attachment, and nothing checks that
  an outsider cannot read one; the issue excludes both.

## Success

1. A declared private attachment missing from the insider's reply stops `verify`, and the message
   names the bug, the attachment, finding D8 and `bzr#713`.
2. A missing public attachment, and an attachment observed twice, are still divergences.
3. A private attachment that is in the reply passes, offline and on a live fixture.
4. The four documents in Scope describe the new behaviour.

## Validation

- The check (1, 2, 3): `focused-test`, `AttachmentTransportTest` in `tests/test_verify_journal.py`;
  red because the function does not exist.
- The call from `verify` (1): `focused-test`, a `VerifierRunTest` case in the same file; red because
  the run ends with a divergence. Green for both:
  `uv run --python 3.11 python -m unittest tests.test_verify_journal`.
- The shared sentences: `focused-test`, the existing message tests for comments and hours in the same
  file, which stay green.
- Documents (4): `task-test-not-applicable`; prose that no program reads.
- Live (1, 3): on a scratch scenario with a private attachment, `verify` passes with `bzr` v0.11.0 and
  is refused with a stand-in that drops the attachment from the list. Then `make smoke` once.
