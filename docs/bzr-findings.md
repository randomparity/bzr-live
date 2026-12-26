# bzr findings

Limitations and defects in `bzr` that this fixture has surfaced. Recording them is the
point of the fixture (`AGENTS.md`, "Purpose: prove `bzr`"), so a gap belongs here rather
than being routed around in the runner.

Every entry names the `bzr` source that establishes it, at a commit, and says whether the
behaviour was **observed** against a running fixture or **read** from source. An entry that
has only been read is marked so. The evidence comes from two places. `make replay-smoke`
probes D1 and prints the exit code and message for a maintainer to transcribe here. It also
prints a list of entries it does not probe; that says only that the script did not exercise
them. The other entries were probed by hand or read from source, and their notes say which.
The script does not edit this file — the class of an entry is a judgement call, as D2 becoming
G7 and the withdrawal of G8 both show.

Each entry starts with a **Last reproduced** line: the revision its behaviour was last seen
at, whether that was observed or read, and what a run at v0.11.0 (`5137b98f`) showed. "The
v0.11.0 run" there means one run on 2026-12-24: Bugzilla 5.2+ on a fresh fixture, x86_64
Linux, `scenarios/smoke` provisioned and replayed, then each finding probed by hand. That run
did not use `--field` or `--field-json`. "The issue #85 run" means a second one, on 2026-12-25 at
the same revision and platform on a fresh fixture, which tried both and a hyphenated flag type.

The rest of an entry describes the finding as it was found. Its source citations are against
`randomparity/bzr` at `b80303b7` unless it names another revision, and a dated measurement
belongs to the revision beside it, not to v0.11.0. Before filing anything upstream, check it
against `bzr`'s own `docs/adr/` and its open issues: two entries here started as defects and
turned out to be an accepted decision (G7) and an already-filed one (D5).

[Surface changes up to v0.11.0](#surface-changes-up-to-v0110) lists what else moved in `bzr`
and what that does to this repository.

| ID | Class | Summary | Upstream |
|---|---|---|---|
| [D1](#d1) | defect, **fixed** | A flag type name containing `-` was unparseable by `--flag` | [bzr#640](https://github.com/randomparity/bzr/issues/640), fixed in v0.9.0 |
| [G7](#g7) | design choice | An absent bug exits 4 with an API code, not 2 — `bzr` ADR 0015 forbids masking a server error | n/a |
| [D3](#d3) | defect, **fixed** | `bug view` omitted `groups`, `estimated_time` and `remaining_time` that Bugzilla returns | [bzr#641](https://github.com/randomparity/bzr/issues/641), fixed in v0.9.0 |
| [D4](#d4) | defect (unverified) | `bug create --from-json` `alias` silently no-ops where aliases are disabled; the round trip works here | hold: unverified |
| [D5](#d5) | defect, **fixed** | `rep_platform` was the wrong wire name; the field is `platform` | [bzr#621](https://github.com/randomparity/bzr/issues/621), fixed in v0.9.0 |
| [G1](#g1) | gap, **closed** by `--field-json` | The `bug create --from-json` document has no `estimated_time` / `remaining_time` | — |
| [G2](#g2) | gap, **closed** by `--field` | `bug update` has no `--version` | — |
| [G3](#g3) | gap, **closed** by `--field-json` | No `--reset-target-milestone`, though `--reset-assigned-to` exists | — |
| [G4](#g4) | design choice | `cf_*` fields are excluded from the create and update documents; since v0.10.0 `--field-json` sets them | — |
| [G5](#g5) | design choice | `--dupe-of` conflicts with `--status` and `--resolution` | — |
| [G6](#g6) | gap | `--permissive` is rejected for a single bug ID | — |
| [G9](#g9) | design choice | `bug create --from-json` silently defaults an omitted `version` to `unspecified` | — |
| [G10](#g10) | gap | `bug update` addresses bugs by numeric id only, where `bug view` accepts aliases too | — |
| [D6](#d6) | defect, **fixed** | `component view` reported `default_assignee: null` for a component Bugzilla says has one | fixed in v0.9.0 by `5fb99362` |
| [D7](#d7) | defect | `bug history` attributes a `comment_id` to a change that carried no comment | hold: recording only, filing declined |
| [D8](#d8) | defect, **fixed** | The auth probe concluded header auth works when it does not, so REST reads ran effectively unauthenticated | [bzr#713](https://github.com/randomparity/bzr/issues/713), fixed in v0.10.0 |
| [D9](#d9) | comments: defect, **fixed**; attachment `data`: design choice | On Bugzilla >= 5.1 the default `rest` mode lost private comments, and `attachment list` returned no `data`; after v0.11.0 no mode returns it | [bzr#714](https://github.com/randomparity/bzr/issues/714), closed in v0.10.0 |
| [G11](#g11) | gap | No command makes a bug group settable on a product, because Bugzilla's WebService does not expose group controls at all | — |
| [D11](#d11) | defect, **fixed** | The alternate-auth retry was judged by HTTP status alone, so a policy refusal that is also 401 surfaced as `410 "You must log in"` | [bzr#715](https://github.com/randomparity/bzr/issues/715), fixed in v0.10.0 |
| [D12](#d12) | defect, **fixed** | `bug links` reported a group-restricted bug as not found to a member who can read it through `bug view` | [bzr#719](https://github.com/randomparity/bzr/issues/719), fixed in v0.10.0 |
| [D13](#d13) | defect | A server failure during sign-in detection is reported as a rejected API key | [bzr#1494](https://github.com/randomparity/bzr/issues/1494), open |
| [D14](#d14) | defect (help text), **fixed** | `--flag` help said `name?,!` clears a flag; that form is refused, and `nameX` clears it | fixed after v0.11.0 by [bzr PR #1174](https://github.com/randomparity/bzr/pull/1174) |

## Surface changes up to v0.11.0

Changes to what `bzr` accepts or prints, from `b80303b7` to v0.11.0, that touch something an
entry or this repository mentions. *Read from source, except where marked observed.*

| Change | Commit, first release | Effect here |
|---|---|---|
| Output schema `2.0.0` at `b80303b7`, `2.0.1` at `63abb94e`, `2.1.0`, then `3.0.0` in v0.9.0, `3.0.8` in v0.10.0 and `3.0.10` in v0.11.0 (the last observed). The major bump is the removal of `rep_platform` ([D5](#d5)). | `f6696714`, v0.9.0 | None. Nothing in `src/` or `scripts/` reads the version, and no code reads `rep_platform`. |
| `component update` removed, then restored for servers that advertise the `RedHat` extension. Against this fixture it is refused with exit 15 (observed). | removed `3abd56b5`, v0.9.0; restored `055f8dc1`, v0.10.0 | None. The provisioner calls only `component view` and `component create`. |
| The create document tells an omitted `groups` from an empty one: `[]` is now sent, where it used to be dropped (a dry run at v0.11.0 shows the key). | `7c11fd9e`, v0.9.0 | None. Replay writes `groups` only when the scenario declares at least one. |
| `--field KEY=VALUE` and `--field-json` on `bug create` and `bug update`. Names `bzr` models, which include those in [G1](#g1) to [G3](#g3), are accepted without a lookup; others, including `cf_*`, are checked against the server's field catalogue. | `a668f7f9`, v0.10.0 | Replay uses `--field-json` for [G1](#g1) to [G4](#g4) (issue #85). |
| `bug update --platform`. | `cbf48b93`, v0.9.0 | None. The scenario contract has no platform field. |
| `bug links` on a missing or unreadable bug exits 4 with API code 101 or 102, not 2 (observed). | `2c138d5a`, v0.10.0 | None. The verifier refuses on either; see [G7](#g7) and [D12](#d12). |

---

## D1

**Last reproduced:** `b80303b7`, observed. Fixed in v0.9.0. In the issue #85 run at v0.11.0, a
declared `needs-info` flag type was requested with and without a requestee, granted, denied and
cleared. Each value read back as sent.

**A flag type name containing `-`, `+`, `?` or `X` could not be addressed.** *Observed against
the running fixture by `make replay-smoke` (Bugzilla 5.2+, bzr `b80303b7`): `--flag=needs-info?`
exits 7 with `invalid flag 'needs-info?': requestee must be in parentheses`, the message this
entry predicted from source verbatim.*

`parse_single_flag` locates the status character with
`s.find(['+', '-', '?', 'X'])` — the **first** occurrence anywhere in the argument
(`src/commands/runtime/input/flags.rs`). A flag type named `needs-info` therefore renders
as `--flag=needs-info?` and parses as name `needs`, status "deny", trailing `info?`,
rejected with `invalid flag 'needs-info?': requestee must be in parentheses` (exit 7).

Bugzilla permits hyphens in flag type names, and this repository's resource slugs match
`[a-z][a-z0-9-]{0,62}` (`src/bzr_live/scenario/loader.py`), so a hyphenated flag type is
both legal upstream and legal in a scenario. Affects `bug update --flag`,
`attachment upload --flag` and `attachment update --flag` alike.

A name is unambiguous if the status character is taken from the **end** rather than the
start, since the status is always the last character or immediately precedes `(`.

**Upstream. Fixed.** [bzr#640](https://github.com/randomparity/bzr/issues/640), closed by
PR #643 (`dbeb0e36`), which takes the status from the end as suggested above. It is an
ancestor of `63abb94e` and first released in v0.9.0. The exit 7 above therefore belongs to
`b80303b7` only: the same probe exits 4 at `63abb94e` and at v0.11.0, with `api_code` 51,
"There is no flagtype named 'needs-info'", which is Bugzilla's answer for a name it received
whole.

**What the fixture does.** Sends the flag. The refusal that named this entry was dropped by issue
#85. `tests/replay_smoke.sh` still probes an undeclared `needs-info` and prints the exit code and
message.

## G7

**Last reproduced:** v0.11.0, observed: `bug view 999999999` exits 4 with `api_code` 101, and
an unknown alias exits 4 with `api_code` 100.

**An absent bug exits 4 with an API code rather than 2.** *Observed, in `bzr`'s own
functional suite. Deliberate — see below.*

`bzr --json bug view 999999999` exits **4** with `api_code` 101, asserted against a live
Bugzilla at `tests/functional/phases/08e-bugs-restricted-access.sh:289-292` (`:525-527` at
v0.11.0). The alias form answers `api_code` 100. From v0.10.0 `bug links` does the same:
at v0.11.0 a missing bug exits 4 with `api_code` 101 there too, where older revisions
exited 2. Exit 2 with a structured `not_found` still comes from reads such as `product view`.

`bzr` defines `EXIT_CODE_NOT_FOUND = 2` and produces `BzrError::NotFound` only when a request
succeeds and `data.bugs` comes back empty (`src/client/resources/bug.rs`). A 404 carrying a
Bugzilla error body becomes `BzrError::Api { code }` → exit 4 (`src/client/response.rs`,
`src/error.rs`). The taxonomy to do better already exists in the same tree: `src/error.rs`
names 100/101/102 as the `Bug.get` per-resource codes, and `src/client/response.rs:549-550`
(`:591-592` at v0.11.0) maps `100 if !numeric => NotFoundAlias` and `101 if numeric =>
NotFoundId` — but only on the adjacency path, not on `bug view`.

The consequence for a caller is that "this bug does not exist" and "the server rejected the
request" are the same exit code, distinguishable only by parsing `api_code` out of stderr.
Note that 102 (Access Denied) must stay distinct from both: an invisible bug is not an
absent one.

**This is by design, and the fixture was wrong to call it a defect.** `bzr`'s accepted
ADR 0015, "A server error is never masked by an empty result" (issue #504), settles it: `bzr`
relays what the server said and never substitutes not-found for a stated error. Exit 2 is
reachable only when a request *succeeds* and the `bugs` array is empty. Reporting
`api_code` 100 as exit 4 is that decision working correctly, and the adjacency path maps
100/101 to not-found because a per-row result in a batch is not a masking situation.

Recorded here because it still constrains a caller — "does not exist" and "the server
rejected this" share an exit code, separable only by reading `api_code` off stderr, and
[G6](#g6) removes the obvious alternative. No issue filed.

**What the fixture does.** Passes an explicit `absent_codes={100, 101}` to its own
`BzrClient.read`, leaving 102 to raise. See ADR 0006.

## D3

**Last reproduced:** `0.8.2`, read. Fixed in v0.9.0. Run at v0.11.0: `bug view` of an
unrestricted bug returned all three fields.

**`bug view` did not serialize `groups`, `estimated_time` or `remaining_time`.**
*Read from source. Fixed upstream in `a7f6ab70`; the description below is of the defect as
found, on `0.8.2`.*

The `Bug` serializer (`src/types/bug.rs`) emits `id`, `summary`, `status`, `resolution`,
`dupe_of`, `deadline`, `product`, `component`, `version`, `assigned_to`, `priority`,
`severity`, `creation_time`, `last_change_time`, `creator`, `url`, `whiteboard`, `keywords`,
`blocks`, `depends_on`, `cc`, `op_sys`, `rep_platform`, `target_milestone`, `flags` and any
`cf_*`. Bugzilla's `Bug.get` returns `groups`, `estimated_time` and `remaining_time` as
well.

All three are writable through `bzr` — `groups` on create and via `--groups-add/-remove`,
the two time fields via `--estimated-time`/`--remaining-time` — so each is a **set-only**
field: no caller can read back what it wrote, and no caller can compute an add/remove delta
for `groups` from server state.

**Upstream. Fixed.** [bzr#641](https://github.com/randomparity/bzr/issues/641), filed as part
of the conformance epic [bzr#616], is closed by `a7f6ab70` (*fix(bug): expose group and time
fields in bug views*, PR #646), first released in v0.9.0. It adds `Groups`, `EstimatedTime`
and `RemainingTime` to `BugField` (`src/types/bug/fields.rs`) and to the `Bug` serializer, so
all three are readable through `bug view --fields` from that commit on. `a7f6ab70` is an
ancestor of v0.11.0 (`5137b98f`), the oldest revision `README.md` supports, so the defect does
not reproduce at any revision this repository supports.

**What still depends on the defect — nothing, for `groups`.** `src/bzr_live/verify/`
asserts `groups` and both time fields rather than waiving them, because it runs at the
supported revision. `src/bzr_live/replay/actions.py` **has now been revisited**, under
issue #27: the refusal is gone and a declared `groups` set on `bug.update` is executed as
an add/remove delta and confirmed by set comparison. A declared `estimated_hours` is confirmed
by reading it back since issue #104. `remaining_hours` still never confirms, but not on this
entry's grounds: Bugzilla itself changes `remaining_time` when work is logged or the bug closes. See ADR 0006.

**The `groups` half is now observed, not read from source.** Measured at `63abb94e`
against a freshly installed fixture provisioned from `scenarios/smoke`, as `admin-ops`:
`bug update --groups-add=restricted` exits 0, `bug view --fields=id,groups` returns
`{"id":1,"groups":["restricted"]}` on the **default** transport, and `bug_group_map`
carries the row; `--groups-remove=restricted` exits 0 and both revert. A group-restricted
read draws HTTP 401 and `bzr`'s alternate-auth retry recovers it, which is the mechanism —
`bug_access_denied` maps to `STATUS_NOT_AUTHORIZED`
(`Bugzilla/WebService/Constants.pm:270`).

**At `63abb94e` the fix was sufficient for `groups` and not for the time fields**, which is the
correction issue #20's first live run forced. `bzr` does serialize `estimated_time` from
`a7f6ab70` on; Bugzilla withheld it, gating the time-tracking fields on
`timetrackinggroup` and omitting them from an otherwise-**successful 200** for a caller
that has not cleared it. No error status, so nothing fires the retry that rescues
`groups`. The one exception is worth stating because this repository can now reach it: on
a *group-restricted* bug the 401 is raised for the whole read, the retry authenticates,
and the time fields return with everything else. `verify` waived `estimated_hours` on these
grounds until issue #59; `bzr` v0.11.0 returns it, and it is now asserted (see [D8](#d8)).

Related but distinct from that epic's own entries: entry 10 (bzr#623) covers
`groups: []` being unexpressible on *create*, and [bzr#621](https://github.com/randomparity/bzr/issues/621)
covers the `platform` naming on read and write. Neither covers the read-side omission of
these three fields.

**What the fixture does.** Executes a declared `groups` set on `bug.update` as an add/remove
delta against observed state and confirms it by set comparison, exactly as it does `cc` and
`keywords`. Confirms a declared `estimated_hours` by comparing it with `estimated_time` as a
number. Always re-applies `remaining_hours`, because Bugzilla changes `remaining_time` itself.
`verify` asserts both, with the logged hours and their history rows. See ADRs 0006 and 0008.

## D5

**Last reproduced:** `b80303b7`, read. Fixed in v0.9.0. Run at v0.11.0: `bug view` returns
`platform`, and `rep_platform` is refused or ignored on each surface probed below.

**`rep_platform` was the wrong wire name; Bugzilla calls the field `platform`.** *Read from
source.*

`bzr` named the hardware field `rep_platform` throughout, while Bugzilla emits and accepts
`platform`. On the read path a non-empty `include_fields` list containing `rep_platform`
did not merely fail to match: it suppressed the `platform` key the server would otherwise
return. `JsonCreateBug` (`src/commands/bug/create_json.rs`) carried the same `rep_platform`
name on the create path.

**Upstream. Fixed.** [bzr#621](https://github.com/randomparity/bzr/issues/621), part of the
conformance epic [bzr#616], is closed by PR #649 (`cbf48b93`), which renamed the field and
kept the old name as an alias. PR #655 (`f6696714`) then removed the alias. Both are first
released in v0.9.0. The removal is breaking, on five surfaces:

- `--rep-platform` on `bug create` and `bug clone`; only `--platform` is left. At v0.11.0 the
  old flag is a usage error on `bug create`, exit 2 (observed).
- `rep_platform` in `schemas/bug-create-input.json` and `schemas/bug.json`. A create document
  carrying it is refused as an unknown field, exit 7 (observed at v0.11.0).
- `rep_platform` as a field name (`BugField::Platform`, `src/types/bug/fields.rs`).
  `--fields=id,rep_platform` warns "ignoring unknown field(s)", drops it and exits 0 (observed
  at v0.11.0).
- The `rep_platform` key in `bug view` output. The serializer now emits `platform` only.
- The output schema major version, `2.1.0` to `3.0.0`.

Nothing here depended on the old name: replay sends no platform value
(`tests/test_replay.py` asserts that), and the verifier requests neither name.

**Why this matters here.** An earlier draft of ADR 0006 had replay inject a fixed
`op_sys`/`rep_platform` pair into every create document, to satisfy an installation that
declares no defaults. That would have sent a field name bzr already had an open defect
about, to make a run appear to succeed. The fixture now sets `defaultplatform` and
`defaultopsys` in `containers/bugzilla/checksetup_answers.txt` instead, and the create
document carries only what the scenario declared.

[bzr#616]: https://github.com/randomparity/bzr/issues/616

## D4

**Last reproduced:** never; the upstream claim is read only. Run at v0.11.0, with aliases
enabled: the round trip works, so the discarded alias does not occur on this fixture.

**A declared `alias` may be silently discarded rather than reported.** *Unverified:
the claim is about a server with aliases disabled, which this fixture is not.*

`bzr`'s own functional suite records, in the header comment of
`tests/functional/phases/08c-bugs-create-fields.sh`, that "`--alias` is intentionally not
asserted: bug aliases are disabled on these default-config containers, so the field silently
no-ops." A declared field that is accepted, ignored, and reported as success is
indistinguishable from one that was applied.

This fixture enables aliases (`containers/bugzilla/checksetup_answers.txt` sets
`$answer{'usebugaliases'} = 1`), and the round trip works: at v0.11.0 a bug created with a
declared alias is returned by `bug view <alias>`, and a second create declaring the same alias
exits 4 with `api_code` 103, "Bug 1 has already taken the alias". If that ever stopped being
true, the failure would be a duplicate bug on resume rather than a refusal.

**What the fixture does.** `tests/replay_smoke.sh` asserts the round-trip against the live
fixture. If it fails, ADR 0006 records the fallback: reconcile creates by a namespaced
marker in the description.

## G1

**Last reproduced:** v0.11.0, observed: a create document carrying either field exits 7 with
"unknown field", before any request. `--field-json` beside the document sets them (below).

**The `bug create --from-json` document has no `estimated_time` or `remaining_time`.**

`JsonCreateBug` (`src/commands/bug/create_json.rs`) sets `#[serde(deny_unknown_fields)]` and
declares neither, so a document carrying them is rejected outright. Bugzilla's `Bug.create`
accepts both, and `bzr bug update` offers `--estimated-time` and `--remaining-time`, so the
capability was missing only from the path that would set it at creation time.

**Closed since v0.10.0.** `bug create` also takes `--field` and `--field-json`, and
`src/types/bug/fields.rs` lists both names among those it accepts. In the issue #85 run,
`--from-json` with `--field-json` stored a declared estimate, and a declared remaining time with
no estimate, in one request.

Two limits are Bugzilla's, not `bzr`'s:

- A new bug's remaining time is set to its estimate whenever the estimate is not zero
  (`Bugzilla/Bug.pm:870-871`). Estimate 8.5 with remaining 6 exited 0 and stored 8.5 for both.
  The same create over raw REST did the same.
- An actor outside `timetrackinggroup` gets a bug with an estimate of 0 and exit 0, not an error.
  This fixture sets that group to `editbugs`, which every account it creates is in.

**What the fixture does.** Sends both. It refuses a declared remaining time that a different
estimate would overwrite, naming Bugzilla. `verify` compares both.

## G2

**Last reproduced:** v0.11.0, observed: `bug update 1 --version=v1` exits 2 with "unexpected
argument", and an update document carrying `version` exits 7 with "unknown field". `--field` and
`--field-json` set it (below).

**`bug update` has no `--version`.**

`UpdateArgs` (`src/cli/bug/update.rs`) declares `--target-milestone` but no version flag,
while Bugzilla's `Bug.update` accepts `version`. At `b80303b7` a bug's version could be set at
creation and never changed thereafter.

**Closed since v0.10.0.** `version` is among the names `src/types/bug/fields.rs` lists for
`--field`. In the issue #85 run `bug update --field=version=v2` stored the new version, with a
history row. A name the product does not have exits 4 with `api_code` 51. A null or empty version
exits 4 with `api_code` 50: Bugzilla requires one.

**What the fixture does.** Sends a declared `version` in `--field-json`. A null one is refused,
naming Bugzilla's rule. `verify` compares the version and its history row.

## G3

**Last reproduced:** v0.11.0, observed: `--reset-target-milestone` exits 2 with "unexpected
argument", and an update document with `"target_milestone": null` exits 7 with "no fields to
update". The same null in `--field-json` works (below).

**No `--reset-target-milestone`, though the reset pattern exists.**

`UpdateArgs` offers `--reset-assigned-to` and `--reset-qa-contact` but no equivalent for the
target milestone, so a milestone can be set and changed but not cleared that way.

**Closed since v0.10.0, by one of two forms.** Both were run for issue #85:

| Command | Result |
|---|---|
| `bug update --field-json` with `{"target_milestone": null}` | exit 0; the bug holds `---`, with a history row |
| `bug update --field=target_milestone=` | exit 4, `api_code` 50, "You must select/enter a milestone" |

The second is Bugzilla's answer. It takes a null as the product's default milestone, which is
`---` here, and refuses an empty string (`_check_target_milestone` in `Bugzilla/Bug.pm`). So the
empty value that `bzr` documents as clearing a field does not clear this one.

**What the fixture does.** Sends a declared null `milestone` as a null in `--field-json`. `verify`
expects `---`.

## G4

**Last reproduced:** v0.11.0, observed: the create document exits 7 with "unknown field" for
`cf_risk`. `--field-json` sets it on create and on update (below).

**`cf_*` fields are excluded from the create and update documents by design.**

At `b80303b7` `JsonCreateBug`'s doc comment states that `deny_unknown_fields` "keeps
undesigned `cf_*` custom-field writes (issue #283) out of this path". This is a deliberate
choice upstream, not a defect. Epic #1 authorized a workaround for it, a single stock-REST route
for per-bug custom-field assignment.

The documents still exclude them, but the commands no longer do. `a668f7f9` (v0.10.0) added
`--field` and `--field-json` to `bug create` and `bug update` for `cf_*` fields, checked
against the server's own field catalogue (`bzr` ADR 0053). In the issue #85 run `--field-json`
set text, single-select and multi-select fields on create and on update, changed them, and cleared
the text and multi-select ones. Text came back the same as when raw REST wrote it. A field name
the server does not have exits 7 before the write; an unknown option exits 4 with `api_code` 51.

`--field-json` is needed rather than `--field`, which sends every value as a string and so cannot
send a multi-select list.

**What the fixture does.** Sends custom fields through `bzr`, both for `bug.custom-field-set` and
inside a `bug.create`. The REST route is gone (issue #85).

## G5

**Last reproduced:** v0.11.0, observed: either pairing exits 2 as a usage error. An update
document pairing `dupe_of` with `status` exits 7.

**`--dupe-of` conflicts with `--status` and `--resolution`.**

Both flags carry `#[arg(long, conflicts_with = "dupe_of")]` (`src/cli/bug/update.rs`), and
`--dupe-of`'s own documentation explains why: "Bugzilla handles the status/resolution
transition to RESOLVED/DUPLICATE." The conflict is deliberate and correct; it is recorded
here because it constrains what a single scenario event can express, not because it is
wrong.

**What the fixture does.** Refuses either pairing as a precondition, naming this entry.

## G6

**Last reproduced:** v0.11.0, observed: `bug view --permissive 1` exits 7 with the message
below.

**`--permissive` is rejected for a single bug ID.**

`bug view` errors with "--permissive only meaningful with multiple IDs"
(`src/commands/bug/view.rs`), and a single ID short-circuits to `view_single` before the
permissive mode is even computed. So the one mode that turns a per-bug failure into a
structured row with a `faultCode` — Bugzilla's own `permissive` parameter — is unavailable
for the single-bug existence check a caller most often wants.

Combined with [G7](#g7), there is no way to ask "does this bug exist?" and get a non-error
answer for one bug.

**What the fixture does.** Uses [G7](#g7)'s `absent_codes` mapping instead.

## G9

**Last reproduced:** v0.11.0, observed: a create document with no `version` exited 0, and the
new bug's version is `unspecified`.

**`bug create --from-json` silently defaults an omitted `version` to `"unspecified"`.**
*Deliberate.*

`JsonCreateBug::into_params` (`:131`, `:176` at v0.11.0) renders `version:
self.version.unwrap_or_else(|| "unspecified".to_string())`
(`src/commands/bug/create_json.rs:150`, `:196` at v0.11.0), and the struct's own doc comment
declares the behaviour: "`component`, and `summary` are required; `version` defaults to
`\"unspecified\"`" (`:129-130`, `:174-175` at v0.11.0). It is documented, so it is a design
choice rather than a defect, and no issue is filed.

It is recorded anyway, because it is the one place where **bzr itself** does what `AGENTS.md`
forbids this fixture from doing: it sends the server a value the caller never declared.

An earlier version of this entry said the fixture's products have no `unspecified` version, so
the create would be rejected. That was wrong. `bzr product create` makes the same substitution
when `--version` is omitted (`src/commands/product/create.rs:76` at v0.11.0), and the
provisioner omits it, so each product it creates has an `unspecified` version that no scenario
declared. The create is accepted, and the bug carries a version nobody stated.

**What the fixture does.** Refuses a declared null `version` on `bug.create` as a
precondition, naming this entry. An omitted `version` is a scenario-contract question rather
than a bzr one and is settled by the loader.

## G10

**Last reproduced:** v0.11.0, observed: `bug update` with an alias exits 2 with "invalid digit
found in string", while `bug view` with one succeeds. An update document with an alias as `id`
exits 7.

**`bug update` addresses bugs by numeric id only, where `bug view` accepts aliases too.**
*Read from source, at `63abb94e`.*

`UpdateArgs` declares `pub ids: Vec<u64>` (`src/cli/bug/update.rs:79`), so an alias fails
clap's own parse before any request is built. `ViewArgs` declares `pub ids: Vec<String>` with
the doc comment "Bug ID(s) or alias(es). Aliases and numeric IDs may be mixed."
(`src/cli/bug/view.rs:60-62`). Bugzilla's `Bug.update` itself accepts either form in `ids`,
so the narrowing is `bzr`'s.

It is a **gap** rather than a defect: `bug update --help` documents the argument as
`[IDS]... Bug ID(s)`, so the CLI does not claim alias support and then drop it — the way
[D4](#d4) does. Nothing is silently substituted; the command refuses. It is recorded because
the asymmetry is invisible from either command's help alone: a caller who learns from
`bug view` that aliases work has no reason to expect `bug update` to differ.

**What the fixture does.** The replay engine never met this, because
`BugUpdateHandler.build` (`src/bzr_live/replay/actions.py`) already resolves the
target to a numeric id from the journal. `tests/smoke_scenario.sh`'s checkpoint probe reads
the id back from a `bug view` addressed by the declared alias and then mutates by that id,
rather than addressing `bug update` by alias.

## D6

**Last reproduced:** `ae39fbd8` (0.8.2), observed. Fixed in v0.9.0. Run at v0.11.0:
`component view -- checkout cart` returned `"default_assignee": "triager@example.test"`, and
provisioning read every component back.

**`component view` reports `default_assignee: null` for a component Bugzilla says has one.**
*Observed against a running fixture.*

`Component` (`src/types/component.rs` at `ae39fbd8`) declares
`#[serde(default)] pub default_assignee: Option<String>`. Bugzilla's `Product.get` returns the
field as `default_assigned_to`, so serde finds no matching key and leaves the value `None`.
`bzr component view` reads the component out of `get_product`'s nested `components`
(`src/commands/component/view.rs`), so the omission reaches every caller of that command.

The write path is unaffected: `component create --default-assignee=` stores the value
correctly. Observed on the smoke fixture — `bzr component view -- checkout cart` returned
`"default_assignee": null` while stock REST `GET /rest/product/checkout` returned
`"default_assigned_to": "triager@example.test"` for the same component, in the same run.

So this is a **read-side wire-name mismatch**, the same shape as [D5](#d5) and closely related
to [D3](#d3): a value that can be written but not read back, which makes a declared component
default assignee unverifiable through `bzr` alone.

**Upstream. Fixed**, first released in v0.9.0. `5fb99362` ("fix(component): accept Bugzilla
default assignee key") adds `alias = "default_assigned_to"` to the field; the alias is present
at `b9d779ef` and absent at `ae39fbd8`. Nothing to file.

**What the fixture does.** Nothing — the scenario keeps declaring `default_assignee` on all
four components, because the field is honest and the defect is the finding. On a `bzr` without
the fix the provisioner refuses the readback with `component:cart differs in declared field
'default_assignee': declared '…', observed None`, which is correct behaviour: it cannot
confirm what it wrote. `5fb99362` is where this defect stops; it was never a proven floor for
`make smoke`. When this entry was written the reason was the output schema: that revision
declares `0.6.1`, and `src/bzr_live/replay/actions.py` was then written against `b80303b7`, which
declares `2.0.0`. `README.md` now asks for v0.11.0 or later and lists this fix among those
the smoke scenario needs. This entry is why `tests/smoke_scenario.sh` prints the
`bzr` revision as its first line: the same scenario passes or fails on that revision alone,
and an entry recorded against the wrong one would be a false report.

## D9

**Last reproduced:** missing private comments: `63abb94e`, observed; fixed in v0.10.0 with
[D8](#d8). Run at v0.11.0 and `0381ad21`: every smoke bug's thread came back complete at every
mode.
Missing attachment `data`: v0.11.0, observed at the default mode; `0381ad21`, observed at every
mode. It is a documented design choice.

**On Bugzilla 5.1 and above, `bzr`'s auto-detected `rest` mode never takes the XML-RPC path
its own source documented as the only one that returns a full comment thread or an attachment
body.** The dispatch is unchanged at v0.11.0; what changed is described under *Upstream*.
*Read from source and confirmed live at `bzr 0.8.3-dev (63abb94e)` against this fixture
(Bugzilla `5.2+`), 2026-09-02.*

`get_comments_since` (`src/client/resources/comment.rs:62`) and `get_attachments`
(`attachment.rs:151`) both call `dispatch_xmlrpc_first`, and both carry a doc comment saying
XML-RPC is preferred because "Bugzilla 5.0.x REST silently filters private comments under
API-key auth (issue #125), and the truncation is not reliably detectable from the REST
response — XML-RPC is the only path that returns the full thread", with the same wording for
attachments and issue #133.

But `dispatch_xmlrpc_first` (`src/client/mod.rs:262-280`) does not consult `xmlrpc.cgi` at
all. It branches on the detected `api_mode`:

```rust
match self.api_mode {
    ApiMode::Rest => rest().await,
    ApiMode::XmlRpc => xmlrpc().await,
    ApiMode::Hybrid => match xmlrpc().await { /* fall back to REST on transport failure */ },
}
```

and `version_to_api_mode` (`src/client/version.rs:119-140`) maps `< 5.0` to `xmlrpc`,
`>= 5.0 < 5.1` to `hybrid`, and **`>= 5.1` to `rest`**. This fixture answers `5.2+`, so the
mode is `rest` and the XML-RPC arm is unreachable — the preference those doc comments
describe is disabled on exactly the versions where the REST reply is still lossy.

**Observed.** `bzr --json attachment list 1` returns an entry whose keys are `id`, `bug_id`,
`file_name`, `summary`, `content_type`, `creator`, `creation_time`, `last_change_time`,
`size`, `is_obsolete`, `is_private`, `is_patch`, `flags` — and **no `data`**, because the
REST arm requests `exclude_fields=data` (`attachment.rs:163`). The same command with
`--api hybrid` returns the identical key set **plus `data`**, whose base64 body decodes to
622 bytes matching the attachment's reported `size` and hashing to the declared
`asset_sha256`.

At `63abb94e`, `bug view`, `bug history` and `bug links` were byte-identical across the two
modes on this fixture. `comment list` was byte-identical **only on a thread carrying no private
comment** — bug 1's five-entry thread was, byte for byte. On a thread that did carry one the two
modes differed, and that was [D8](#d8) compounding this entry rather than a second observation
of it: reading bug 7 as the insider `admin-ops@example.test` with that actor's own valid
key, the default `rest` mode omitted the declared private comment, while `--api hybrid`
returned it with `is_private: true`. So the divergence was not confined to `attachment list`;
it was confined to the two reads whose doc comments named XML-RPC as their only correct path,
which is exactly the pair this entry is about.

At v0.11.0, on 2026-12-24, two of those comparisons came out differently. The row order of
`bug history` varied between two identical reads, so its bytes can differ without a change of
mode. `comment list` on bug 5 differed between the modes by two leading newlines.

On 2026-12-25 `comment list` was compared over the 20 smoke bugs at the default mode, `rest`,
`hybrid` and `xmlrpc`, at v0.11.0 and `0381ad21`. The insider got the same 31 comments each time,
with the one private comment marked private. An actor outside the insider group got 29, none
private, and was refused the restricted bug each time. The only difference in what was returned
was again bug 5: at the default and `rest`, Bugzilla's duplicate notice starts with two newlines
that the other two modes leave out. `verify` finds comments by marker, so that does not affect it.

**Classed as a defect when found.** The version mapping is deliberate and reasonable on its own;
what makes this a defect is that the two call sites document XML-RPC as the *only* correct
path for their data and then dispatch through a gate that silently excludes it. A caller
gets a reply that is well-formed, successful, and quietly missing the field it asked about.
`bzr`'s own `ATTACHMENT_FIELDS` doc comment states the consequence independently: "`data` is
only populated by `attachment download`; selecting it on `attachment list` yields empty
objects."

**What the fixture does.** From 2026-09-02 the verifier passed `--api hybrid` on its `comment
list` and `attachment list` reads and on no others (`src/bzr_live/verify/observed.py`), under an
operator decision taken on 2026-09-02. This is not a workaround and not a substitution: `--api
hybrid` is `bzr`'s own documented setting for this case. Its `--api` help text says that under
`hybrid` "comments and attachments use XML-RPC first to preserve private-data behavior", and
that the auto-detected default is "`hybrid` for 5.0.x, `rest` for >= 5.1". At v0.11.0 the help
gives a different reason, that XML-RPC "carries the API key in the request body", and still
names those two reads. The flag configures the client for the data being read; it injects no
value the scenario did not declare and swaps no command for another. At `63abb94e` the
chartered comment-visibility and attachment-checksum criteria are both unreachable without it.
At v0.11.0 only the attachment checksum still needed it.

**Since 2026-12-25 no read passes the flag** (issues #129 and #145). `comment list` needed it only
on a `bzr` without the [D8](#d8) fix. Keeping it also hid that defect: with a stand-in `bzr` whose
default comment read returned the outsider's thread, `verify` reported 70 checks, 0 divergences
while it passed the flag, and stops without it. The verifier reads each declared attachment's
content with `bzr attachment download <id> --out -` and hashes that, so it no longer uses the
list's `data`. At v0.11.0 and `0381ad21` the insider's `attachment list`
returned a private attachment, and one both private and obsolete, at `rest`, `hybrid`, `xmlrpc`
and the default. The download wrote the uploaded bytes unchanged at each, for a file that is not
text and for one that starts and ends with whitespace. To an actor outside the insider group the
same download exits 4 with API code 304.

`bug view`, `bug history` and `bug links` keep the default because they were byte-identical
across the two modes at `63abb94e`, as measured above — the records should not be read as saying
every read changed. `attachment list` keeps it because the verifier does not read its `data`. The varying order of `bug history` at v0.11.0 is no reason to move it: two reads in the
same mode show it too.

**On a `bzr` older than v0.10.0 the package and the flag are both necessary and neither is
sufficient** for the full thread. `--api hybrid` makes `bzr` *attempt* XML-RPC, and the package
makes the fixture *answer* it. From v0.10.0 the default mode returns the full thread.

**`containers/bugzilla/Dockerfile` still installs `libxmlrpc-lite-perl`, for this register.** No
`verify` read needs it, but the entries here compare `bzr`'s modes against this fixture, and two of
the modes depend on it. With `XMLRPC::Lite` hidden, at v0.11.0 and `0381ad21`, `--api xmlrpc comment
list` exits 4 with an XML parse error. `--api hybrid` falls back to REST and says so only in its
log, so a comparison would measure REST twice. `verify` passed unchanged.

**Upstream. Closed**, first released in v0.10.0, by two changes:

- Comments: the real cause was the auth method, not the transport. REST returns private
  comments whenever the server honours the credential, so the [D8](#d8) fix (PR #731) restored
  them. PR #732 (`dcaf259f`) changed no behaviour; it corrected the doc comments quoted above
  (`bzr` ADR 0059).
- Attachment `data`: the corrected comment on `get_attachments` says the REST arm omits it "by
  design (`exclude_fields`) — a payload optimisation, not filtering". The old comment
  contradicting the code was the ground for calling this a defect, so this half is now a
  **design choice**. `26982e74`, after v0.11.0, removed `data` from the XML-RPC arm too, so
  `attachment list` returns it in no mode, and `attachment download` is the way to read content.
  `verify` at that point reported both smoke checksums as unverifiable and still passed.

[bzr#714](https://github.com/randomparity/bzr/issues/714) was filed 2026-09-06 on
the operator's authorization. The issue puts the contradiction as this entry does: the two call
sites document XML-RPC as their only complete source, and the dispatch gate excludes it on every
Bugzilla the fixture targets.

## D7

**Last reproduced:** v0.11.0, observed on the same bug: its `cf_subsystem` and `cf_risk` rows
both carry `comment_id` 31, the `worktime-inv-tax` comment. It needs a comment and a separate
field change by one actor in the same second, so a run without that coincidence does not show it.

**`bug history` attributes a `comment_id` to a change that carried no comment.**
*Observed against the running fixture, 2026-09-02, with `bzr 0.8.3-dev (63abb94e)` — the
revision `README.md` then proved `make smoke` at. Originally observed at `0.8.2 (ae39fbd8)`,
which was below that floor, and re-verified here because a citation taken at an untested
revision does not support the claim.*

`flatten_history` (`src/commands/bug/history.rs:68-71`) documents that its comment
correlation "can miss (→ null) but never produces a wrong id", correlating on exact `who`
plus a canonical timestamp key. It does produce a wrong id.

Observed on `scenarios/smoke/` bug 12 (`inv-tax-mismatch`), `bzr --json bug history 12`:

```
2026-09-02T14:20:03Z | triager@example.test | cf_subsystem | '' -> 'invoicing'   | comment_id: 31
2026-09-02T14:20:03Z | triager@example.test | cf_risk      | '---' -> 'medium'   | comment_id: 31
```

Comment 31 is the `worktime-inv-tax` comment, posted by the same actor in the same second
through a different call — confirmed by `bzr --json comment list 12`, where id 31 at
`2026-09-02T14:20:03Z` by `triager@example.test` carries the
`[bzr-live:smoke:worktime-inv-tax]` marker. The custom-field write was a stock-REST `PUT`
(replay uses `bzr` for it since issue #85) that posts no comment at all, so the correct
`comment_id` for both rows is null. The three earlier records on the same bug correlate correctly to null.

The correlation key is `who` plus a second-resolution timestamp, which is not unique: a
comment and any other change by one actor in the same second collide, and how often that happens is a
property of how fast the replay ran rather than of the data.

**Class: defect.** The doc comment states a guarantee the implementation does not provide. Both
are unchanged at v0.11.0 (`src/commands/bug/history.rs:70-75`).

**Upstream.** Not filed. The operator declined filing this on `randomparity/bzr` on
2026-09-02 and authorized recording only.

**What the fixture does.** Nothing: the verifier never asserts `comment_id`, which is why
this is a recorded finding rather than a blocker.

## D8

**Last reproduced:** `63abb94e`, observed. [D12](#d12), which depends on it, was still observed
at v0.9.0. Fixed in v0.10.0. Run at v0.11.0: the probe keeps query-parameter auth, and `bug view` and `comment list` return
what the reader may see.

**`bzr`'s auth probe concludes header auth works when it does not, so its REST reads run
effectively unauthenticated.**
*Observed against the running fixture, 2026-09-02, with `bzr 0.8.3-dev (63abb94e)`.
Originally observed at `0.8.2 (ae39fbd8)`, below `README.md`'s floor at the time, and re-verified
here.*

`bzr` probes authentication, finds `rest/whoami` unavailable, falls back to
`rest/valid_login`, is rejected, then probes `rest/bug` and concludes the rejection was
wrong. Verbatim from `RUST_LOG=debug` at `63abb94e`:

```
DEBUG bzr::client::auth::whoami: rest/whoami not available on this server
 INFO bzr::client::auth: falling back to rest/valid_login for older Bugzilla
DEBUG bzr::client::auth::valid_login: valid_login returned false method=header
DEBUG bzr::client::auth::valid_login: header auth probe on rest/bug succeeded
 INFO bzr::client::auth: header auth works on API endpoints despite valid_login rejecting
      it; preferring header
 INFO bzr::client::auth: detected server settings method=header api_mode=rest version="5.2+"
DEBUG bzr::client: created Bugzilla client auth_method=Some(Header) api_mode=rest
```

`valid_login` was right and the probe was wrong. Against this fixture, with a valid API key
for `admin-ops@example.test`:

- `GET /rest/valid_login?login=...` with an `X-BUGZILLA-API-KEY` header returns
  `{"result":false}`;
- the same call with `Bugzilla_api_key` as a **query parameter** returns `{"result":true}`.

The probe cannot tell, because the 200 it reads from `rest/bug` is exactly what an anonymous
caller gets — an unauthenticated read of a public bug succeeds. The success signal does not
discriminate between "authenticated" and "readable anyway".

**The rejection is a property of stock Bugzilla 5.2, not of this install.** *Read
2026-12-24 in `bugzilla/bugzilla` at `644c66f4`, a commit of its `5.2` branch and the one
`containers/bugzilla/Dockerfile` pins.* That version has no API-key-header code path:

- `git grep -i` over the whole tree for `x.bugzilla.api.key`, `X_BUGZILLA_API_KEY`,
  `HTTP_X_BUGZILLA` and `API_AUTH_HEADERS` returns nothing;
- `Bugzilla::Auth::Login::APIKey::get_login_info` reads only `Bugzilla_api_key` from
  `Bugzilla->input_params`, the request's parameters;
- `Bugzilla::WebService::Util::fix_credentials` renames the `login`/`password`, `api_key`
  and `token` parameters and then calls the `webservice_fix_credentials` extension hook. The
  one extension in that tree that implements the hook, `extensions/Example`, ships disabled.

So this is not an install-configuration gap for `containers/` to close, and the old probe was
wrong to conclude that the header worked. The measurements issue #58 reports from 2026-09-06,
with the header answering exactly as no auth does, were not repeated for this paragraph.

**Observed consequence, demonstrated rather than inferred.** Reading bug 7's thread as the
insider `admin-ops@example.test`, with that actor's own valid key:

| Path | Declared private comment |
|---|---|
| `bzr comment list 7` (default: header auth, REST) | **absent** |
| `GET /rest/bug/7/comment?Bugzilla_api_key=...` | present, `is_private: true` |
| `bzr --api hybrid comment list 7` (XML-RPC) | present, `is_private: true` |

So the comment is on the server and visible to a properly authenticated insider, and `bzr`'s
preferred transport is the one that does not see it. Writes are unaffected *while the retry
succeeds*: they draw a 401, which triggers `bzr`'s alternate-auth retry, which is why the replay
works at all. Where the server refuses the retried write on policy grounds the retry is also a
401, and `bzr` discards it and reports the first attempt's error instead — see [D11](#d11).

**Second observed consequence: `bug view` withholds the time-tracking fields.** Found by the
first live run of the verify stage (`make smoke`, 2026-09-02, `bzr 0.8.3-dev (63abb94e)`),
which reported `cart-double-charge: estimated_time: declared 8, observed (absent)`. Bugzilla
gates `estimated_time` and `remaining_time` on the `timetrackinggroup` parameter, which this
image sets to `editbugs` (read back from the container). `admin-ops` holds `editbugs`, but
the read is anonymous, so the fields are withheld. With that actor's own valid key:

| Path | `estimated_time` |
|---|---|
| `bzr bug view 1 --fields=id,estimated_time` (default) | **absent** |
| `bzr --api hybrid bug view 1 --fields=id,estimated_time` | **absent** |
| `bzr --api xmlrpc bug view 1 --fields=id,estimated_time` | `8.0` |
| `GET /rest/bug/1?Bugzilla_api_key=...&include_fields=estimated_time` | `8` |

`--api hybrid` does not help here and is not expected to: `bzr --help` says that under
`hybrid` "bug search/view is generally REST-first with targeted XML-RPC fallback", so
`bug view` stays on REST. Moving it to `--api xmlrpc` would read the field; that is a
transport change the operator has not authorized and one that would invalidate the REST reply
shapes ADR 0008 verified, so it is reported here and not taken.

**The verifier no longer waives `estimated_hours` for this** (issue #59, 2026-12-24). At
`bzr 0.11.0 (5137b98f)` the default `bug view` returns `estimated_time`, so `verify` compares
it with the declared value. Where the field is absent, `verify` stops and names this entry
(`check_hours_readable` in `src/bzr_live/verify/runner.py`). Since issue #104 it does the same for
`remaining_time`. That catches an anonymous read only when the scenario declares hours or logs
them. `check_comment_transport` stops the run in the same
way when a declared private comment is missing from the insider's read, which uses the default
mode since 2026-12-25 (issue #145). `check_attachment_transport` does the same for a declared
private attachment missing from the insider's `attachment list` reply (issue #157, 2026-12-26). A
restricted bug exposes an anonymous read on a `bzr` older than v0.10.0 ([D12](#d12)). On a later one
it depends on whether `bzr` retries a header-auth read that gets a 401: `0381ad21` does not, and
v0.11.0 does, which hides it unless another bug links to the restricted one. `bug links` on
that other bug looks up its links with a search, and an anonymous one gets a 200 without the
restricted bug, so nothing is retried and `verify` reports a divergence (all read from the source,
not run). A scenario that declares none of these can pass silently.

**Class: defect** — the probe's success signal does not discriminate, and it overrides a
server response that was correct.

**Upstream. Fixed.** [bzr#713](https://github.com/randomparity/bzr/issues/713) is closed by
PR #731 (`032641d6`), first released in v0.10.0. The probe now reads `rest/user` with the header,
with no credentials and with the query parameter, and picks the header only when it changes
the answer (`bzr` ADR 0056). At v0.11.0 the log here reads "header auth probe on rest/user
matched the anonymous response; the header changed nothing, so keeping query-parameter auth".
The issue was filed 2026-09-06 on the operator's authorization, superseding the earlier
recording-only ruling. The issue names the mechanism this entry establishes:
`verify_header_auth_via_rest` (`src/client/auth/valid_login.rs:195-228` at `v0.9.0`) probes
`rest/bug?limit=1` and treats any 2xx as proof header auth works, but that endpoint answers
200 anonymously, so the probe cannot fail for the condition it verifies and overrides a
correct negative from `rest/valid_login`.

**What the fixture does.** It refutes the premise that a positive read observes the state the
issuing actor would see, so the design states that boundary rather than assuming it. Note
that an earlier draft of this entry claimed the one identity-dependent check — `comment
list` — "travels over XML-RPC, which does authenticate, so no check today reads less than it
should". That mitigation was **false**, and [D9](#d9) is why: on this fixture `bzr` selects
`api_mode=rest` from the server version, so `comment list` never takes the XML-RPC arm
unless `--api hybrid` is passed. D8 and D9 compounded — one made REST reads anonymous, the
other made REST the only transport — and together they are what put the comment-visibility
criterion out of reach at the default transport.

The `bug view` consequence above is D8 acting alone: `bug view` is REST under both `rest`
and `hybrid`, so D9's transport gate does not enter into it.

## G11

**Last reproduced:** v0.11.0, observed: `product update --help` and `group update --help` list
no option for it. `src/cli/product.rs` is unchanged since `63abb94e`.

**No `bzr` command makes a bug group settable on a product.** *Observed against a running
fixture; source read at `63abb94e`, the documented floor at the time, and re-read at `v0.9.0`.*

Restricting a bug to a group requires a `group_control_map` row making that group mandatory
or available for the bug's product — `Product::group_is_settable` reads `isactive`,
`isbuggroup`, `groups_mandatory` and `groups_available`, and the latter two select on
`membercontrol`/`othercontrol` (`Bugzilla/Product.pm:659-736`, `:740-748` at the pinned
Bugzilla SHA `644c66f4`). Without such a row every group name is refused alike.

`bzr` has no surface that writes one. `product update` accepts `--description`,
`--default-milestone` and `--is-open` and nothing else (`src/cli/product.rs:118-133`).
`bzr group` has six subcommands — `add-user`, `remove-user`, `list-users`, `view`, `create`,
`update` — none product-facing, and `group update` accepts only `--description` and
`--is-active` (`src/cli/group.rs:20-161`). Both files are byte-identical at `63abb94e` and
at `v0.9.0`. At v0.11.0 `product.rs` still is, and `group.rs` differs only in the help text of
`group view`, so the gap is unchanged.

The group `bzr` creates is otherwise fit for the purpose, which is what narrows the gap to
the mapping alone: `group create` sends `is_active: input.is_active.unwrap_or(true)`
(`src/commands/group/create.rs:63-70`) and Bugzilla's `WebService::Group::create` forces
`isbuggroup => 1` (`Bugzilla/WebService/Group.pm:46`), so two of the four conditions
`group_is_settable` tests are already met. Only the two sourced from `group_control_map`
are out of reach.

**Class: gap, not defect.** `bzr` cannot expose what the server API does not have: the whole
of `Bugzilla/WebService/` at `644c66f4` contains no reference to `group_control` or
`set_group_controls`, so group controls are reachable only through the Perl object layer,
never over REST or XML-RPC. A `bzr` command for this would have nothing to call. Product
group controls are therefore an administrative surface in the same family as versions,
milestones and flag types — all of which this fixture already reaches through the
container-local admin bridge rather than through `bzr` (ADR 0004).

**Upstream.** Not filed. It is a server-API limitation surfacing through `bzr`, so there is
no `bzr`-side defect to file.

**What the fixture does.** Sets the mapping through the container-local admin bridge — the
epic's authorized surface for exactly this case, setup `bzr` does not offer — using
`Bugzilla::Product::set_group_controls` and `update()` rather than upstream's raw `INSERT`,
per `containers/bugzilla/bridge.pl:5` ("Bugzilla object layer only — never raw SQL"). The
mapping is declared in the scenario contract as a `products` list on the `group` resource,
not applied out of band. See [ADR 0013](adr/0013-scenario-declared-bug-group-product-controls.md).

Measured before and after on a freshly installed fixture, as `admin-ops`, over the raw REST
`PUT /rest/bug/4` that issue #34 used. A system group (`editbugs`, `isbuggroup = 0`) and a
freshly created bug group with no mapping (`isbuggroup = 1`, zero `group_control_map` rows)
both return error 120, "you are not allowed to restrict bugs to this group in the 'checkout'
product". The provisioned group `restricted`, differing only in carrying the mapping, returns
`"changes":{"groups":{"removed":"","added":"restricted"}}`. Through `bzr` itself the same
contrast held at `63abb94e`, except that the two refusals surfaced as `code 410 "You must log
in"` rather than as error 120: the server's stated cause was replaced by an authentication
message on a request that was authenticated, which is why the unmasked measurement above is
taken over raw REST. That masking is its own finding, recorded as [D11](#d11), and is fixed:
at v0.11.0 `bzr` reports error 120 for `editbugs` itself.

A bug created with the group declared up front behaves the same way: `bug create --product
checkout --component cart --groups restricted` succeeds and reads back `groups:
['restricted']`, while the same create naming an unmapped group is refused.

## D11

**Last reproduced:** `63abb94e`, observed. Fixed in v0.10.0. Run at v0.11.0: adding `editbugs`
to a bug, and creating a bug in it, both exit 4 with `api_code` 120 and Bugzilla's own message.

**The alternate-auth retry is judged by HTTP status alone, so a refusal that is authenticated
but not permitted is discarded and reported as a login failure.** *Observed against a running
fixture with `bzr 0.8.3-dev (63abb94e)` while proving issue #27, both halves on one fixture at
the floor; recorded on [bzr-live#39](https://github.com/randomparity/bzr-live/issues/39),
2026-09-06. Source read at `63abb94e`, the floor `README.md` documented then, and byte-identical at
`bzr` `f28f4570`.*

Restricting a bug to a group the product does not allow is refused by Bugzilla with a specific,
honest error. `bzr` reports it as a login prompt on a request that was authenticated:

| Path | Reported |
|---|---|
| `bzr bug update <id> --groups-add=editbugs` | `api_code 410`, "You must log in" |
| the same write, raw REST with query-parameter auth | `code 120`, "you are not allowed to restrict bugs to this group in the 'checkout' product" |

The bug id is elided because the handed-over evidence did not preserve it — it is required, not
optional, since `bug update` takes numeric ids only ([G10](#g10)). The paired raw-REST half of
the same measurement was taken as `admin-ops` over `PUT /rest/bug/4`; see [G11](#g11), which
records that side in full.

**Which leg is observed, and which is read.** The two reported errors in the table above were
both measured. That `bzr`'s *own* retry received the 120-carrying body and discarded it is
**read from source** at `63abb94e` and inferred from the raw-REST half — no `bzr` transcript of
the fallback was captured, so this entry quotes none. The inference rests on the retry
authenticating the same way the raw-REST half does, which [D8](#d8) establishes independently.
Confirming it outright would take one `RUST_LOG=debug` run showing the "auth fallback also
failed, returning original 401" line. That run has not been made.

**Mechanism.** Two unrelated Bugzilla faults share one HTTP status, and `bzr`'s fallback reads
only that status.

Bugzilla maps `group_restriction_not_allowed` and `group_invalid_removal` both to wire code
**120** (`Bugzilla/WebService/Constants.pm:144-145`), and `login_required` to **410** (`:173`).
It then maps both 120 (`:276`) and 410 (`:282`) to `STATUS_NOT_AUTHORIZED`, which is HTTP
**401** (`:258`). Line numbers at the pinned Bugzilla SHA `644c66f4`
(`containers/bugzilla/Dockerfile:4`). So "you are not logged in" and "you are logged in and may
not do this" are indistinguishable by status.

On the `bzr` side, `send_raw` sends the request with header auth, and on a 401 calls
`retry_with_alternate_auth` (`src/client/transport.rs:121-135`). That retry re-sends with
query-parameter auth — which on this fixture is the method that actually authenticates, per
[D8](#d8) — and then tests the outcome with `alternate_auth_failed(retried.status())`
(`:141-164`). That predicate is `status == UNAUTHORIZED || status == FORBIDDEN` (`:165-167`):
**it inspects the status and never the body.** So a retry that authenticated fine and was then
refused on policy grounds reads as "auth failed again": the retried response is dropped whole,
error 120 with it, and `send_raw` returns the *original* 401 — whose body still carries the
header attempt's stale `410 "You must log in"`.

**Class: defect**, and a `bzr`-side one. Bugzilla answered with a specific error naming the real
constraint; `bzr` discarded that answer and substituted a message about authentication for a
request it had itself authenticated. The collision at 401 is Bugzilla's, but the decision to
judge the retry by status alone — and to drop the body that disambiguates it — is `bzr`'s.
Contrast [G11](#g11), which is classed a gap because the server API genuinely lacks the surface;
here the server supplied the information and the client threw it away.

Checked against `bzr`'s own records first, as the preamble to this file requires. `bzr`'s
**Accepted** ADR 0015, "A server error is never masked by an empty result" (2026-08-04, `bzr`
issue #504), settles the principle in the opposite direction: "A server error is surfaced
whenever it is the only thing the server told us. `bzr` does not re-implement Bugzilla's
disclosure policy." Its own Context names, as the second of two triggers, a retry path that
"dropped the original error" — structurally the same defect as this one — and its Decision
requires that fallback to preserve it. So this is a departure from an accepted upstream
decision rather than a judgement call, which is what settles the class.

This compounds [D8](#d8). D8 is why the *first* attempt draws a 401 at all — header auth does
not authenticate against this fixture — so the fallback runs on every authenticated write, and
this masking is reachable on any of them that the server refuses on policy grounds, not just on
group writes. Any Bugzilla fault mapping to `STATUS_NOT_AUTHORIZED` is masked the same way;
`Constants.pm:270-284` lists fifteen such codes.

**Upstream. Fixed.** [bzr#715](https://github.com/randomparity/bzr/issues/715) is closed by
PR #729 (`a8ae35fb`), first released in v0.10.0. The retry is now classified from the error code
in its body: 300 to 399 and 410 mean authentication failed, and any other code is relayed
(`bzr` ADR 0057).

At v0.11.0 the group refusal does not depend on that change alone. With [D8](#d8) fixed, the
first attempt already authenticates and carries error 120; the retry, with the header, gets 410
and is correctly set aside. The group write with a pinned header method, the case this entry
describes, was not run. A non-member adding `restricted` to a bug also gets error 120.

The issue was filed 2026-09-06 on the operator's authorization. The search recorded above
found nothing covering this behaviour, so it was unreported rather than a duplicate. The issue
carries the evidence split this entry draws — both reported errors measured, the
discarded-body leg read from source and named as inferred — and leads on the departure from
`bzr` ADR 0015, which is what makes it a defect rather than a judgement call.

**What the fixture does.** Nothing: there is no client-side substitution to make, and inventing
one would destroy the evidence. The fixture took its unmasked group-control measurements over
raw REST instead — see [G11](#g11) — and this entry is why that detour exists rather than being
an unexplained preference. It also explains a diagnostic cost already paid: issue #34 was hard
to diagnose precisely because the honest server error was replaced by a login prompt pointing at
the wrong cause.

The identifier `D10` is deliberately unused. This behaviour circulated in issues and working
notes under that name for several days without ever being written here, and numbering it `D10`
now would make those citations look retroactively correct; bzr-live#39 records that history.

## D12

**Last reproduced:** v0.9.0, observed. Fixed in v0.10.0. Run at v0.11.0: a member's
`bug links` on the restricted bug exits 0 with `[]` on all three transports, and an actor who
may not see the bug gets exit 4 with `api_code` 102.

**`bug links` reports a group-restricted bug as not found, to the same caller `bug view`
serves it to.** *Observed against a running fixture on 2026-09-06, provisioned and replayed
from `scenarios/smoke` by `make smoke`, as `admin-ops` — a member of the restricting group,
holding a valid API key. Reproduced identically at `bzr 0.8.3-dev (63abb94e)`, the revision
`README.md` then pinned `make smoke` at, and at `bzr 0.9.0 (173772b3)`. Source read at `63abb94e`.
Reproduced independently on CI's `x86_64-linux` runner — GitHub-hosted Ubuntu, a fixture built
from scratch, `bzr` compiled at the pinned revision — which rules out this host, this fixture
instance, and this architecture as the cause.*

Measured on a `scenarios/smoke` run carrying a `bug.update` that restricted one bug to
`restricted` — the event issue #42 wrote and then held back, per the disposition below. On
that bug,
one read succeeds and another denies the bug exists:

| Read, as `admin-ops` | Exit | Reply |
|---|---|---|
| `bug view --fields=id,groups,estimated_time <id>` | 0 | `{"id":11,"groups":["restricted"],"estimated_time":0.0}` |
| `bug history <id>` | 0 | the `groups` change, `old_value` `""`, `new_value` `"restricted"` |
| `bug links <id>` | 2 | `{"error":{"resource":"bug","identifier":"11","type":"not_found","message":"bug not found: 11","exit_code":2}}` |
| `--api hybrid bug links <id>` | 2 | the same `not_found` |
| `--api xmlrpc bug links <id>` | 0 | `[]` |

The bug carries no edges, so the correct answer is the empty list the XML-RPC arm returns. On
an unrestricted bug that does carry edges, the default and XML-RPC arms return byte-identical
results, so the disagreement is the restriction and nothing else.

**Mechanism, measured.** The two commands read different Bugzilla endpoints, and only one of
them faults for a caller who may not see the bug. Both endpoints were driven directly against
the same fixture and the same key, in all three auth modes, which is what promotes this from a
source reading to an observation:

| Request, as `admin-ops` | no auth | `X-BUGZILLA-API-KEY` header | `Bugzilla_api_key` param |
|---|---|---|---|
| `GET /rest/bug/11?include_fields=id,groups,estimated_time` — the **direct** path `bug view` reads | `401` code 102 | `401` code 102 | `200` `{"id":11,"groups":["restricted"],"estimated_time":0}` |
| `GET /rest/bug?id=11&include_fields=…` — the **search** path `bug links` reads | `200` `{"bugs":[]}` | `200` `{"bugs":[]}` | `200`, the bug |
| `GET /rest/bug/1?include_fields=id,estimated_time,remaining_time` — unrestricted | `200` `{"id":1}` | `200` `{"id":1}` | `200` `{"id":1,"estimated_time":8,"remaining_time":3.5}` |

Header auth is byte-for-byte identical to no auth on every row, because this Bugzilla has no
API-key header path at all: `grep -ril` over the docroot's `.pm`/`.cgi`/`.pl` for
`X-BUGZILLA-API-KEY`, `X_BUGZILLA_API_KEY`, `HTTP_X_BUGZILLA` and `Bearer` returns zero hits,
and `Bugzilla::Auth::Login::APIKey::get_login_info:33` reads `Bugzilla_api_key` out of
`$params` only. That is issue #30's finding, re-measured here rather than relayed.

Row 1 is why `bug view` works: the **401** fires `retry_with_alternate_auth`
(`src/client/transport.rs:121-135`), the retry re-sends with query-parameter auth, and the bug
comes back complete. Row 2 is this entry: `get_bug_links_nodes`
(`src/client/resources/bug.rs:490-508`) routes both `Rest` and `Hybrid` to
`get_bug_links_nodes_rest` (`:510-524`), which reads the search endpoint — and Bugzilla filters
a bug the caller cannot see into an empty **200** instead of faulting. `bzr`'s own regression
test records exactly that server behaviour (`src/client/resources/bug_tests.rs:1327-1336`).
**No error status means nothing fires the retry**, so the read stays anonymous and `handle`
turns the missing root into `BzrError::NotFound` (`src/commands/bug/links.rs:25-31`). The
`XmlRpc` arm takes the direct shape instead, one `get_bug` per id, which is why it succeeds.

Row 3 is [D8](#d8)'s ordinary case, included because it settles a question this entry would
otherwise leave open: an unrestricted bug's read is *not* retried — there is no 401 to trigger
it — so it returns the anonymous projection, with both time fields absent. A restricted bug is
the exception in both directions: the read authenticates, and `estimated_time` arrives with it.

**Class: defect.** `get_bug_links_nodes`'s doc comment states the conflation deliberately —
"Inaccessible/nonexistent ids are omitted from the result; the caller decides whether an
omission is fatal (root not found) or skippable (a related bug)" — so the client layer's
behaviour is designed. What is not defensible is the user-visible result: a caller who can read
the bug through one subcommand is told by another that it does not exist. Two things would each
close it independently, which is why this is recorded as one entry and not two:

- Fixing [D8](#d8) would make the search request authenticated, so Bugzilla would stop
  filtering the bug out and `bug links` would answer correctly with no change to this code.
- Distinguishing "the search returned nothing" from "the root is inaccessible" — by reading the
  root through the direct path, as `bug view` and the XML-RPC arm already do — would close it
  even while D8 stands.

Checked against `bzr`'s own records before filing, as the preamble to this file requires.
Three Accepted ADRs are adjacent; none settles this entry, and the third supports its remedy.

`bzr` ADR 0015, "A server error is never masked by an empty result", does not reach it: here
Bugzilla sends no error at all, which is the part that makes the empty result
indistinguishable from absence at this layer.

`bzr` ADR 0006, "`bug links` uses an isolated relationship fetch" (Accepted 2026-06-26, issue
#453), is the record that decided this very mechanism — the dedicated node type,
`LINKS_INCLUDE_FIELDS`, id-chunked REST requests per level, and the `LINKS_MAX_NODES` cap this
repository already cites at `src/bzr_live/verify/observed.py`. Its decision 4, "Graceful
degradation over hard dependency on BMO fields", ends "Related bugs that cannot be fetched are
silently skipped", and that is the sentence an upstream reader will reach for to call this
by-design. **The distinction is root versus related.** ADR 0006 legislates for a *related* bug
dropping out of a traversal; D12 is about the **root**, whose absence
`src/commands/bug/links.rs:25-31` deliberately turns into a hard `NotFound` rather than
skipping. Silently skipping a neighbour degrades a graph; reporting the root absent denies the
bug exists. Note also that ADR 0006's *Considered & rejected* already declined "One REST
request per related bug during traversal", which bears on the second remedy below — reading
the **root** through the direct path is one extra request for one bug, not per neighbour, so
it does not reopen what that entry rejected.

`bzr` ADR 0024, "Bound multi-bug adjacency at the CLI request boundary" (Accepted), does not
settle this entry either, but it **supports the remedy**. Its Context distinguishes this
command by name — "`bug links` performs traversal and omits roots and repeated observations" —
and its Decision reads each bug's `blocks`/`depends_on` "through an adjacency-specific
single-ID `Bug.get`", carried on REST as one `ids` query value on `/rest/bug/`. That is the
direct path, the one whose 401 fires the alternate-auth retry. So reading a links root that
way is a shape upstream has already accepted elsewhere, rather than a new one this entry is
asking for. Recorded as evidence for the remedy only: nothing here proposes routing a read
through `bug adjacency`, which would be the client-side substitution `AGENTS.md` forbids.

**Upstream. Fixed.** [bzr#719](https://github.com/randomparity/bzr/issues/719) is closed by
PR #733 (`2c138d5a`), first released in v0.10.0: the root is now read through `rest/bug/<id>`,
the second remedy above. The first remedy, the [D8](#d8) fix, is in the same release. The
issue was filed 2026-09-06 on the operator's authorization. It cross-links
[bzr#713](https://github.com/randomparity/bzr/issues/713) and argues the compounding: #713
leaves the read anonymous, and this entry makes an anonymous links read indistinguishable from
a deleted bug.

**Observed at `bzr 0.11.0 (5137b98f)`.** *2026-12-24, `make smoke` against a freshly built
fixture, with `scenarios/smoke` declaring `restrict-refund-rounding` again (issue #42).*
The replay applied the restriction, and `verify`, reading as `admin-ops`, read the restricted
bug's links on the default transport and reported 70 checks, 0 divergences, both before the
checkpoint save and after the restore. The refusal described below did not fire.

**What the fixture does.** On a `bzr` older than v0.10.0, refuses, naming this entry,
`bzr#719` and the release that fixes it at the point of failure
(`src/bzr_live/verify/runner.py`, `Verifier._links`). The verifier reads every bug's topology
unconditionally, so on a `bzr` that has this defect a scenario declaring a bug group stops
`verify` here whatever else it gets right, and the refusal unwinds `Verifier.run` before it
prints, so the verify stage reports no assertions at all.

Issue #42 first wrote such a scenario, measured that cost, and held the data back rather than
turning a merge gate red on both CI arms. That was not caution about an unproven risk: the
scenario ran, on this fixture and again on CI's `x86_64-linux` runner, and both stopped here.
[ADR 0015](adr/0015-unreadable-declared-value-fails-the-run.md) records that decision and the
cost ADR 0008's *Considered & rejected* predicted in exactly these terms — "a gate that is
always red is a gate nobody reads".

The refusal retires itself: when the read succeeds the rewrite never fires, so nothing here
has to be removed. Two alternatives were rejected. Routing the links reads through `--api
xmlrpc` would make the abort go away and would leave `make smoke` green over a read `bzr`
cannot perform on its default transport, which is the compensation `AGENTS.md` forbids.
Reporting the read `unverifiable` would keep the gate green but pulls against issue #59, which
exists to turn waivers into refusals. The measurement above is what makes waiting cheap: row
2's query-parameter column already returns the bug, so a `bzr` whose search request
authenticates answers correctly with no change to this repository, which is what happened at
v0.11.0.

## D13

**Last reproduced:** v0.11.0 and `0381ad21`, observed with a local stub server, 2026-12-25.

**When a server fails during sign-in detection, `bzr` reports a rejected API key.** The exit
status and error type are those of a bad key, so a script cannot tell an outage from one, and a
user with a good key is told to check it.

**Observed.** `bzr --json --server-url <stub> --server-api-key-env K --server-email <email>
whoami` gave the same result at both revisions:

| Stub replies | Exit | Type | Message after "auth detection failed: " |
|---|---|---|---|
| `whoami` 404, `valid_login` 200 with `result: false` (a refused key) | 9 | `auth` | `rest/valid_login did not confirm your credentials. Check your API key and email address.` |
| `whoami` 404, everything else 503 | 9 | `auth` | the same |
| Everything 404 (a wrong URL path) | 9 | `auth` | the same |
| Everything 503 | 9 | `auth` | `could not authenticate with the server. Check your API key and server URL.` |

**Mechanism, read at `5137b98f`.** The `rest/valid_login` probe returns `AuthRejected` for every
unsuccessful status (`src/client/auth/valid_login.rs:167-169`). The `rest/whoami` probe does the
same for every unsuccessful status but 404 (`src/client/auth/whoami.rs`). The status reaches the
debug log only.

**Class: defect.** An unsuccessful status such as 503 says nothing about the key.

**Upstream. Open.** [bzr#1494](https://github.com/randomparity/bzr/issues/1494), filed 2026-12-25
on the operator's authorization.

**What the fixture does.** Provisioning advises removing the stored admin key only for the first
message in the table (`_key_rejected` in `src/bzr_live/provision/adapters.py`, issue #132). That
message also covers the second and third rows, so the advice first asks the user to check the URL,
the admin email and `make doctor`.

## D14

**Last reproduced:** v0.11.0, observed in the issue #85 run. Fixed after v0.11.0, in no release yet
(checked 2026-12-25).

**The `--flag` help names a clearing form that `bzr` refuses.** `bzr bug update --help` says
"`name?,!` to clear an existing flag". `bzr bug update --flag='needs-info?,!' 1` exits 7 with
`invalid flag 'needs-info?,!': requestee must be in parentheses`. `--flag=needs-infoX` clears the
flag, and the help does not mention `X`.

**Mechanism, read at `5137b98f`.** `parse_flags` (`src/commands/runtime/input/flags.rs`) accepts
`name[+-?X](requestee)`, with `X` to clear. The help text for `bug update`
(`src/cli/bug/update.rs:17`, `:205`) and for three attachment flags
(`src/cli/attachment.rs:78`, `:136`, `:303`) gives `?,!` instead. The attachment commands were not
run.

**Class: defect,** in the help text. Nothing is written, so no data is at risk.

**Upstream. Fixed.** [bzr PR #1174](https://github.com/randomparity/bzr/pull/1174) (`3edfc0ad`,
2026-12-04) changed all five places to `nameX`. Read from the diff, not run. No issue was filed.

**What the fixture does.** Nothing: replay renders a cleared flag as `X`.
