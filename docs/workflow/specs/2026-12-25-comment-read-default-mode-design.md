# Read comments with bzr's default API mode (#145)

## Problem

`verify` runs `bzr --api hybrid comment list`. Only a `bzr` older than v0.10.0 needs that, and v0.11.0
is the oldest supported. It skips the read `bzr` uses by default and hides a defect. With
a stand-in `bzr` whose default comment read returns the outsider's thread, `verify` still reported
70 checks, 0 divergences.

Measured 2026-12-25 over the 20 smoke bugs, as the insider and the outsider, at v0.11.0 and
`0381ad21`, at the default, `rest`, `hybrid` and `xmlrpc`:

- The insider got all 31 comments, the one private mark and all 7 markers every time.
- The outsider got 29 and no private comment, and was refused bug 11, which is restricted.
- One text differs: at the default and `rest`, bug 5's duplicate notice starts with two newlines.

## Scope

- `ServerReader.comments` drops `--api hybrid`. `HYBRID_API` is removed.
- `check_comment_transport` still refuses. Its message names the one likely cause left, an anonymous
  read (finding D8), and no longer mentions the image.
- `containers/bugzilla/Dockerfile` keeps `libxmlrpc-lite-perl` and says why: the findings register is
  measured by running `bzr` at `xmlrpc` and `hybrid`. With the module hidden, `xmlrpc` failed and
  `hybrid` silently used REST. `libsoap-lite-perl` only recommends the package, and the image
  installs no recommended packages.
- ADRs 0008 and 0015 get dated amendments. 0015's covers both outdated statements: what exposes an
  anonymous read, and which reads ask for `hybrid`. Findings D8 and D9 and the affected comments are
  corrected. `README.md` lists the comment read among the refusing reads.

### Failure model

- Actors and deployments: an operator or a CI job, against the loopback fixture, with `bzr` v0.11.0
  or later.
- Invariants: a declared private comment missing from the insider's read stops the run and is never a
  divergence.
- Accepted: a scenario with none of the data that exposes an anonymous read still passes silently, as
  README.md says. A private comment removed or made public on the server after the replay gets the
  anonymous-read message or a divergence.
- Covered elsewhere: older `bzr` versions, and which reads `verify` makes, are excluded by the issue.

## Success

1. The comment read passes no `--api` option.
2. With the stand-in, `verify` stops and names the bug, the marker, finding D8 and v0.11.0, at both
   revisions.
3. `make smoke` on a fresh fixture reports 70 checks, 0 divergences, 3 unverifiable at both revisions.
4. In the files in scope, each mention of `hybrid` and XML-RPC is true or is dated history.

## Validation

- Comment read arguments (1): `focused-test`, `tests/test_verify_journal.py`, the conditional-reads
  test; red because `--api hybrid` is sent.
- Refusal message (2): `focused-test`, `tests/test_verify_journal.py`, `CommentTransportTest`; red
  because the message names `libxmlrpc-lite-perl`. Green for both:
  `uv run --python 3.11 python -m unittest tests.test_verify_journal`.
- Dockerfile comment and documents (4): `task-test-not-applicable`; the text changes no behaviour or
  installed package.
- Live (2, 3): the stand-in and `make smoke`, each at both revisions.
