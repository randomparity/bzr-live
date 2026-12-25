# Restate the findings register at bzr v0.11.0 (issue #53)

## Problem

`docs/bzr-findings.md` cites `bzr` revisions older than v0.11.0 (`5137b98f`), the revision CI
builds. Several entries describe defects that are fixed there, and none says plainly whether
it was run again. The `bug links` refusal says the read works once bzr#719 is fixed, but not
in which release that happened.

## Scope

- Each of the 20 sections gets a **Last reproduced** line under its headline: the revision,
  *observed* or *read*, and whether it was re-run at v0.11.0. Issue #53 names v0.9.0; epic #35
  moved the target to v0.11.0.
- D5 is recorded as resolved, with its breaking surfaces. Fixed entries name the first
  release with the fix.
- Statements the evidence contradicts are corrected in place. Dated measurements stay, with
  their revision.
- One new section, "Surface changes up to v0.11.0", states each change and what it does to
  this repository.
- The header and summary table agree with the entries.
- `LINKS_RESTRICTED` in `src/bzr_live/verify/runner.py` names v0.10.0, and one docstring in
  that file is corrected about private attachments.

IDs and anchors stay: code messages cite them. Ownership does not move.

Excluded: dropping the D1, G1 and G2 refusals or the REST custom-field route (#85), and
filing anything upstream (no owner).

### Failure model

1. **Actors and deployments:** a maintainer reading the register, or an operator reading a
   refusal.
2. **Invariants:** no finding is attributed to a revision nobody tested; every existing ID
   and anchor resolves.
3. **Accepted:** line numbers cited at an older revision stay as written, because the entry
   names that revision. Observations come from one fixture on one x86_64 host.
4. **Covered elsewhere:** whether `--field` reaches G1 to G4 on a live server (#85); README
   and ADR restamps (#51, #52).

## Success

1. The 20 sections carry a **Last reproduced** line that meets the first Scope item.
2. D5 cites `f6696714` / PR 655 and names the five breaking surfaces.
3. The new section covers the schema version, `component update`, `groups` presence,
   `--field`/`--field-json` and `bug update --platform`, each with its effect here.
4. The table's class and upstream cells match the entries.
5. The refusal names v0.10.0.
6. `make test` and `make check` pass.

## Validation

- Mode: focused-test. Contract: the refusal names the first fixed release (Success 5).
  `tests/test_verify_journal.py`, the restricted-links case; red: `v0.10.0` missing from the
  message. Green: `uv run --python 3.11 python -m unittest tests.test_verify_journal`.
- Mode: task-test-not-applicable. Surface: the register and the docstring (Success 1 to 4).
  No program reads either, so only a reader can judge the wording. Section count, anchors and
  links are checked once by hand.
- Evidence for the v0.11.0 observations: a live run on a fresh fixture replaying
  `scenarios/smoke`, plus one probe per finding.
