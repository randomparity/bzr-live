# Restate the findings register at bzr v0.11.0 (issue #53)

## Problem

`docs/bzr-findings.md` cites `bzr` revisions older than v0.11.0 (`5137b98f`), the revision CI
builds. Several entries describe defects fixed there, and none says plainly whether it was
run again. The `bug links` refusal does not name the release that fixes bzr#719.

## Scope

- Each of the 20 sections gets a **Last reproduced** line: the revision, *observed* or
  *read*, whether it was re-run at v0.11.0, and what that showed. (Epic #35 moved #53's
  target from v0.9.0.)
- Fixed entries name the fixing change and its first release. D5 credits `cbf48b93` / PR 649
  with the fix and `f6696714` / PR 655 with the breaking removal.
- Where `bzr` changed but the fixture still refuses (D1, G1 to G4), the entry says so and
  points to #85.
- Statements the evidence contradicts are corrected. Dated measurements keep their revision.
- A new section lists the surface changes up to v0.11.0 and their effect here.
- `runner.py`: `LINKS_RESTRICTED` names v0.10.0 as fixed and v0.11.0 as checked. The
  `check_estimate_readable` docstring, like D8, lists what exposes an anonymous read; both
  gain the private attachment case.

IDs and anchors stay: code messages cite them. Ownership does not move. Excluded: dropping
refusals or the REST custom-field route (#85); upstream filing (no owner).

### Failure model

1. **Actors and deployments:** a maintainer reading the register; an operator reading a
   refusal.
2. **Invariants:** no entry claims a revision at which nobody ran or read it; the 20 IDs and
   anchors resolve.
3. **Accepted:** line numbers in dated passages stay, with the revision named beside them or
   by the header's default. Observations come from one fixture on one x86_64 host.
4. **Covered elsewhere:** `--field` on a live server (#85). #51 and #52 also list register
   lines; the dispatch gives the register to this change and other files to them.

## Success

1. The 20 sections carry the line described first in Scope.
2. D5 cites both changes and names the five breaking surfaces.
3. The new section covers the schema version, `component update`, `groups` presence,
   `--field`/`--field-json` and `bug update --platform`.
4. The header and the table's cells match the entries.
5. The refusal names v0.10.0, and the docstring is corrected.
6. `make test` and `make check` pass.

## Validation

- Mode: focused-test. Contract: the refusal names the first fixed release.
  `tests/test_verify_journal.py`, the restricted-links case; red: `v0.10.0` missing from the
  message. Green: `uv run --python 3.11 python -m unittest tests.test_verify_journal`.
- Mode: task-test-not-applicable. Surface: the register and the docstring. No program reads
  either, so only a reader can judge the wording.
- Evidence: a live run of `scenarios/smoke` at v0.11.0 on a fresh fixture, plus one probe per
  finding, none of them using `--field`.
