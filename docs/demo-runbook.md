Canonical demo runbook
======================

Stand the [canonical scenario](../README.md#canonical-scenario) up at one of four points in its
history and demonstrate `bzr` there. Choose [automated preparation](#prepare-once-and-restore-by-name) or the
[manual walkthrough](#first-run). Run the chosen path in one shell session
from the root of this checkout.

## Prerequisites

- What [README.md](../README.md#prerequisites) lists for the fixture.
- [uv](https://docs.astral.sh/uv/) with Python 3.11, and a `python3` on `PATH`.
- `trash` on macOS (`trash -s` stops on an error), or `gio` on Linux, for recoverable
  removal of runner state and checkpoints. Check that the utility is available before
  starting. These files retain their fabricated credentials in Trash until you empty it.
- A `bzr` binary of v0.11.0 or later, named by `BZR_LIVE_BZR`. An older one cannot read the
  links of a restricted bug ([finding D12](bzr-findings.md#d12)).
- Port 8080 free on loopback. If you change `BZ_PORT` in `.env`, add `--base-url` to every
  `provision`, `replay`, `resume` and `verify` command and change the URL in `bz` below.

## Secrets

Everything here is fabricated, but keep ordinary file hygiene. `.env` holds the fixture
passwords (mode 0600). `state/` holds the fixture administrator's API key (`admin.key`) and one
API key per actor (directories 0700, files 0600). A checkpoint bundle holds a copy of both the
database and `state/`, the administrator's key included, so keep the checkpoint directory
owner-only and do not share or commit it. `bz` below passes a key through the environment and
`--server-url`, so nothing is written to your own `bzr` configuration.

## Prepare once and restore by name

Use this path for repeated CLI experiments. The [manual walkthrough](#first-run)
below shows the individual commands. Start at a clean, dedicated checkout root
with the prerequisites above, no other writers and no exported `BZ_*`,
`MARIADB_*` or `COMPOSE_*` overrides. Both commands refuse `GIT_DIR`,
`GIT_WORK_TREE`, `GIT_COMMON_DIR` and `GIT_INDEX_FILE` so Git checks the
fixture checkout and its own index. Keep the checkout, inputs, port and
local images fixed during the run. Leave `state/` and the physical sibling
`<checkout>-checkpoints` absent. Preparation refuses either path, existing
project containers or volumes, and a busy port.

Run `make init` and set **only** `BZ_PORT` in the generated private `.env` to
an unused port, for example 18167. Keep the CLI outside the checkout. Record
its build revision alongside the output if `--version` omits it.

```sh
ROOT=$(pwd -P)
STATE="$ROOT/state"
STORE="$ROOT-checkpoints"
BASE="http://127.0.0.1:$(sed -n 's/^BZ_PORT=//p' .env)/"
BZR=${BZR_LIVE_BZR:?set the path to bzr}
demo() { uv run --python 3.11 python -m bzr_live.demo "$@"; }
"$BZR" --version && demo prepare --bzr "$BZR"
```

Expect four `acceptance passed` lines, each followed by a completed save.
Preparation starts the stack, checks its published port, provisions once and
advances the same journal through the [four events](#boundaries). Only the
exact successful `verify --acceptance` result for that event and digest allows
its save. Each private bundle includes the database, Bugzilla data, journal
and keys. A failed stage stops the sequence. Child output stays private.

With the stack running, use any event from the table. **`--replace` discards
both active volumes and the entire active `state/` directory in this checkout.**
Stop other writers first. Restore skips replay and verification. This example
uses the Intake report ID from the matching journal, edits it as Rosa, then
discards the edit and runs strict acceptance again. Stop on any failure.

```sh
(
set -e
demo restore intake-closed --replace
ID=$(uv run --python 3.11 python - "$STATE" <<'PY'
import sys
from pathlib import Path
from bzr_live.scenario import JournalStore, load_scenario
from bzr_live.verify import canonical

scenario = load_scenario("scenarios/canonical")
with JournalStore(Path(sys.argv[1]) / "journal" / scenario.name) as store:
    print(canonical.resolve(scenario, store, "intake-closed")[canonical.REPORT])
PY
)
bz() {
  BZR_LIVE_API_KEY=$(cat "$STATE/actor-keys/rosa-marin.key") "$BZR" \
    --server-url "$BASE" --server-api-key-env BZR_LIVE_API_KEY \
    --server-email rosa-marin@harborline.test "$@"
}
bz bug view "$ID"
bz bug update --assignee priya-raman@harborline.test --target-milestone store-m-4-0 --comment "Demo: taking this on for 4.0." -- "$ID"
bz bug view "$ID"
demo restore intake-closed --replace
bz bug view "$ID"
uv run --python 3.11 python -m bzr_live.replay verify --acceptance scenarios/canonical --state-root "$STATE" --bzr "$BZR" --through intake-closed --base-url "$BASE"
)
```

Expect Priya and the 4.0 milestone after the update, then the original
assignee and milestone and a passing Intake check. To try a different CLI,
change `BZR` and record its revision before repeating the experiment.

### Recovery for the automated commands

Keep writers stopped on interruption. Check [State and recovery](../README.md#state-and-recovery)
before clearing a stale lock. If preparation stopped during replay, continue
with the manual `resume` and acceptance steps at that event using the same
state, CLI and `--base-url "$BASE"`. Save only after acceptance. Earlier
completed bundles remain available. Check whether a save completed before
a failed restart. For a stopped stack after save, run `make up` with the
original inputs. After a failed restore that leaves the stack down, retry
directly with `scripts/checkpoint restore EVENT --store "$STORE" --runner-state "$STATE"`
using the original event name and paths. If `state/` is missing, its parent
must be owned by you, mode 0700, and not a mount point. Wait for healthy
startup before resuming experiments.

For occupied destinations choose a fresh checkout and free port. For changed
fixture pins, paths, stack files, images or credentials, return to the original
inputs or rebuild from scratch. Use [Full cleanup](#full-cleanup) only for a
fixture you own, then repeat preparation from `make init`. Never reuse a journal
after a database reset.

## First run

Set the session up. The checkpoint directory is a sibling of the checkout, which keeps the
bundles and their keys out of the tree; its path and `state/`'s must be canonical.

Before starting, check that `state/` and the physical `<checkout>-checkpoints` sibling
directory are absent or dedicated to this fixture. Stop if either path belongs to another
checkout or contains unrelated data.

```sh
ROOT=$(pwd -P)
BZR=${BZR_LIVE_BZR:?set BZR_LIVE_BZR to a bzr v0.11.0 or later binary}
STATE="$ROOT/state"
mkdir -p -m 700 "$ROOT-checkpoints"
STORE=$(cd "$ROOT-checkpoints" && pwd -P)
bz() {
  BZR_LIVE_API_KEY=$(cat "$STATE/actor-keys/rosa-marin.key") "$BZR" \
    --server-url http://127.0.0.1:8080/ --server-api-key-env BZR_LIVE_API_KEY \
    --server-email rosa-marin@harborline.test "$@"
}
bug_id() {
  bz --json bug list --summary "$1" | python3 -c '
import json, sys
print(next(b["id"] for b in json.load(sys.stdin)["data"] if b["summary"] == sys.argv[1]))
' "$1"
}
git rev-parse HEAD
"$BZR" --version
```

Record both revisions with the results. If the CLI omits its commit, use the revision
from its build. Keep the digest and event from each acceptance check.

`bz` acts as `rosa-marin`, the release manager, who belongs to every group the scenario
declares. Bug ids differ between runs, so `bug_id` looks one up by its exact summary.

Start a fresh fixture and provision the scenario's users, products and fields.
`replay` needs a fixture that holds none of the scenario's bugs; if this one has been used,
see [Starting over](#starting-over) first.

```sh
make up
make doctor
uv run python -m bzr_live.provision scenarios/canonical --state-root "$STATE" --bzr "$BZR"
```

## Boundaries

| Boundary | Event | The fixture then holds |
| --- | --- | --- |
| Intake | `intake-closed` | the reported bugs, filed and not yet worked |
| Active triage | `active-triage-closed` | 4.0 work owned and milestoned, duplicates merged |
| Release-blocker analysis | `release-blocker-analysis-closed` | blockers linked and fixed |
| Post-release cleanup | `post-release-cleanup-closed` | open 4.0 work moved to 4.1; the end |

Each section below continues from the one above it: replay up to the event, verify, save a
checkpoint, run the demo, and restore the checkpoint. `verify --acceptance` requires at
least 722 checks at Intake, 998 at Active triage, 1130 at Release-blocker analysis and
1174 at Post-release cleanup. Each report must have zero divergences and zero unverifiable
findings. Stop on a refusal, a failed check or a missing `acceptance passed` line.
Run one block at a time. The `&&` skips verification if replay fails. Before saving,
check that verification exited successfully and printed `acceptance passed: canonical`
with the expected event and digest.
If replay is interrupted, run its block again with `resume` in place of `replay`.
Saving and restoring stop and restart the stack by themselves.
After each acceptance check, use [the pinned checkout](#resolve-expected-ids-from-a-pinned-checkout)
to resolve expected IDs before any demo edits.

To return to a boundary later, run its `restore` command in a session set up as above.

### Intake

```sh
uv run python -m bzr_live.replay replay scenarios/canonical --state-root "$STATE" --bzr "$BZR" --through intake-closed &&
uv run python -m bzr_live.replay verify --acceptance scenarios/canonical --state-root "$STATE" --bzr "$BZR" --through intake-closed
```

After confirming acceptance at `intake-closed`, save the checkpoint.

```sh
scripts/checkpoint save intake-closed --store "$STORE" --runner-state "$STATE"
```

Search for a fresh report. Expect one `CONFIRMED` bug about the list price.

```sh
bz bug search "shows the list price"
```

Triage it. Expect the view to show the new assignee and milestone, and the history to record
both changes.

```sh
ID=$(bug_id "Product page shows the list price after a sale has started")
bz bug update --assignee priya-raman@harborline.test --target-milestone store-m-4-0 --comment "Demo: taking this on for 4.0." -- "$ID"
bz bug view "$ID"
bz bug history "$ID"
```

That change is not part of the scenario. Restore the checkpoint to discard it, and verify
again to show the fixture matches the scenario.

```sh
scripts/checkpoint restore intake-closed --store "$STORE" --runner-state "$STATE"
uv run python -m bzr_live.replay verify --acceptance scenarios/canonical --state-root "$STATE" --bzr "$BZR" --through intake-closed
```

### Active triage

```sh
uv run python -m bzr_live.replay resume scenarios/canonical --state-root "$STATE" --bzr "$BZR" --through active-triage-closed &&
uv run python -m bzr_live.replay verify --acceptance scenarios/canonical --state-root "$STATE" --bzr "$BZR" --through active-triage-closed
```

After confirming acceptance at `active-triage-closed`, save the checkpoint.

```sh
scripts/checkpoint save active-triage-closed --store "$STORE" --runner-state "$STATE"
```

Read how one bug was triaged. Expect the history to show it being assigned to Priya Raman,
given the `store-m-4-0` milestone and the `data-loss` keyword, and moved to `IN_PROGRESS`.

```sh
ID=$(bug_id "Merged guest cart loses quantities at sign-in")
bz bug history "$ID"
```

```sh
scripts/checkpoint restore active-triage-closed --store "$STORE" --runner-state "$STATE"
```

### Release-blocker analysis

```sh
uv run python -m bzr_live.replay resume scenarios/canonical --state-root "$STATE" --bzr "$BZR" --through release-blocker-analysis-closed &&
uv run python -m bzr_live.replay verify --acceptance scenarios/canonical --state-root "$STATE" --bzr "$BZR" --through release-blocker-analysis-closed
```

After confirming acceptance at `release-blocker-analysis-closed`, save the checkpoint.

```sh
scripts/checkpoint save release-blocker-analysis-closed --store "$STORE" --runner-state "$STATE"
```

Walk the storefront release tracker's dependencies. Expect records from one to three hops
away, reaching beyond the storefront into the ledger, shipping and export bugs; the furthest
include the export bug `Two schedules write to the same filename`.

```sh
ID=$(bug_id "Release 4.0 blockers for storefront")
bz bug view "$ID"
bz bug links --recursive --depth 3 "$ID"
```

```sh
scripts/checkpoint restore release-blocker-analysis-closed --store "$STORE" --runner-state "$STATE"
```

### Post-release cleanup

```sh
uv run python -m bzr_live.replay resume scenarios/canonical --state-root "$STATE" --bzr "$BZR" --through post-release-cleanup-closed &&
uv run python -m bzr_live.replay verify --acceptance scenarios/canonical --state-root "$STATE" --bzr "$BZR" --through post-release-cleanup-closed
```

After confirming acceptance at `post-release-cleanup-closed`, save the checkpoint.

```sh
scripts/checkpoint save post-release-cleanup-closed --store "$STORE" --runner-state "$STATE"
```

Find the closed release trackers, read how one was signed off, and list the payments work
that moved to 4.1. Expect the six trackers, all `RESOLVED` (the search also matches the
still-open release coordination bug), a `signoff+` flag followed by the `FIXED` resolution, and the bugs targeted at `pay-m-4-1`. Quicksearch skips closed bugs
unless the query starts with `ALL`.

```sh
bz bug search "ALL Release 4.0 blockers"
ID=$(bug_id "Release 4.0 blockers for storefront")
bz bug history "$ID"
bz bug list --target-milestone pay-m-4-1
```

```sh
scripts/checkpoint restore post-release-cleanup-closed --store "$STORE" --runner-state "$STATE"
```

## Resolve expected IDs from a pinned checkout

Run this example **after** strict acceptance and before changing the fixture.
Pass the same `$STATE` and replace the event argument with the exact accepted
event from the table. Use the complete scenario from that checkout. A journal
cannot prove that verification passed or detect a database reset. After a
reset, [start over](#starting-over) with a fresh state root.

```sh
uv run python - "$STATE" release-blocker-analysis-closed <<'PY'
import sys
from pathlib import Path
from bzr_live.scenario import JournalStore, load_scenario
from bzr_live.verify import canonical

state, event = sys.argv[1:]
scenario = load_scenario("scenarios/canonical")
with JournalStore(Path(state) / "journal" / scenario.name) as store:
    ids = canonical.resolve(scenario, store, event)
if event in canonical.PAYMENTS:
    four, next_release = canonical.PAYMENTS[event]
    pay40 = {ids[alias] for alias in four}
    pay41 = {ids[alias] for alias in next_release}
    print(event, sorted(pay40), sorted(pay41))
    if event == "release-blocker-analysis-closed":
        print("depth 3", ids[canonical.STOREFRONT], ids[canonical.EXPORT])
    else:
        print("signed off", sorted(ids[a] for a in canonical.TRACKERS))
else:
    print(event, ids[canonical.REPORT if event == "intake-closed" else canonical.CART])
PY
```

Use these IDs as the expected results for Rosa Marin independently of the demo
queries. Intake identifies the list-price report, then triage identifies the
merged cart. At analysis, the storefront tracker reaches the export bug at
depth three. At cleanup, the six trackers have sign-off before resolution.
For both payments sets include closed bugs. Compare exact IDs and check for
duplicates. Keep the analysis sets for comparison in the same replay. The
37/0 split becomes 27/10, and the ten leaving 4.0 must be the ten entering 4.1.

## Checkpoint recovery

A restore replaces the database, Bugzilla's data and `state/` together, so it also recovers
from a demo that went wrong or a reset. It works only with the checkout commit, stack files,
`.env`, containers and `state/` path the checkpoint was saved with; after changing any of them, start
over and replay. A save never overwrites: remove `"$STORE/<name>"` before saving that name
again. A failed restore leaves the bundle unchanged, so run it again. If a command reports a
stale lock, or the stack stays down, follow [State and recovery](../README.md#state-and-recovery)
and [ADR 0005](adr/0005-cold-fixture-checkpoints.md).

## Starting over

To replay from the beginning, reset the database, then move the journal in `state/`, which no
longer describes it, and the saved checkpoints to Trash. A save refuses to reuse their names.

```sh
CONFIRM_RESET=1 make reset &&
make up &&
(
  for cleanup_path in "${STATE:?set the session up first}" "${STORE:?set the session up first}"; do
    if [ -e "$cleanup_path" ]; then
      case "$(uname -s)" in
        Darwin) trash -s "$cleanup_path" ;;
        Linux) gio trash -- "$cleanup_path" ;;
        *) printf 'Cleanup requires macOS trash or Linux gio.\n' >&2; exit 1 ;;
      esac || exit "$?"
    fi
  done
) &&
mkdir -m 700 "$STORE" &&
uv run python -m bzr_live.provision scenarios/canonical --state-root "$STATE" --bzr "$BZR"
```

## Scenario authoring

The canonical files are generated
([ADR 0016](adr/0016-generated-canonical-scenario.md)): change
`scripts/generate-canonical-scenario`, then regenerate and test.

```sh
scripts/generate-canonical-scenario
uv run --python 3.11 python -m unittest tests.test_canonical_scenario tests.test_canonical_release
git status --short scenarios
```

Any change to the output changes the scenario digest, so journals and checkpoints made before
it are stale ([ADR 0006](adr/0006-actor-scoped-event-replay.md)): start over.
`tests/test_canonical_scenario.py` also holds the boundary table above to the event names.

## Full cleanup

This removes the containers, volumes, locally built image and `.env`, then moves this
checkout's API keys and saved checkpoints to Trash. Run it from the checkout root in the
existing Bash or zsh session or a fresh one. It needs no variables or functions from First run.

Before cleaning, check that `state/` and the physical `<checkout>-checkpoints` sibling
directory are absent or dedicated to this fixture. Stop if either path belongs to another
checkout or contains unrelated data. Missing directories are skipped, and a failed move
stops cleanup. See
[Lifecycle commands](../README.md#lifecycle-commands).

```sh
CONFIRM_CLEAN=1 make clean &&
(
  for cleanup_path in "$(pwd -P)/state" "$(pwd -P)-checkpoints"; do
    if [ -e "$cleanup_path" ]; then
      case "$(uname -s)" in
        Darwin) trash -s "$cleanup_path" ;;
        Linux) gio trash -- "$cleanup_path" ;;
        *) printf 'Cleanup requires macOS trash or Linux gio.\n' >&2; exit 1 ;;
      esac || exit "$?"
    fi
  done
)
```

## Automated run on x86_64 Linux

On 2026-12-27 UTC at fixture commit `fa278fdb69a8707bf9ec5c36f1858383a131d142`
with the Linux release of bzr 0.11.0 (`5137b98f`), the canonical digest was
`a5ff96b8fadbdd04f75030c302c002a446bb822e0eed8c8a6296a44529373a39`.
Fedora 45 used Docker 29.10.2, Compose 5.8.1, uv 0.9.18 and Python 3.11.14.
Cold startup took 154.5 s and provision took 180.8 s on port 18167.
Each boundary passed strict acceptance before save. Times below are seconds.

| Boundary | Replay or resume | Acceptance | Save | Direct restore |
| --- | ---: | ---: | ---: | ---: |
| Intake | 229.1 | 170.0 | 28.6 | 25.1 |
| Active triage | 164.7 | 240.4 | 28.9 | 25.3 |
| Release-blocker analysis | 180.0 | 298.5 | 29.8 | 25.4 |
| Post-release cleanup | 108.3 | 308.8 | 29.8 | 24.5 |

Restoring out of order resolved the expected IDs through each journal.
After the Intake update above, a second restore took 24.1 s and recovered the
original bug view byte for byte. Rechecking took 167 s and reported 722 checks,
zero divergences and zero unverifiable claims. A second preparation, restore
without `--replace` and restore with changed `.env` were refused. The macOS
timings below cover the earlier manual walkthrough only.

## Observed durations

One run of every block from [First run](#first-run) through [Boundaries](#boundaries), in order,
from one bash script on port 18107, on 2026-12-25, with this repository at `f9a1f03a`, `bzr` 0.11.0
(`5137b98f`) and scenario digest
`a5ff96b8fadbdd04f75030c302c002a446bb822e0eed8c8a6296a44529373a39`. The host: x86_64 Linux
(Fedora 44), Intel Xeon w7-2495X with 48 logical CPUs, 251 GiB of memory, Docker 29.9.0, uv
0.12.19, the checkout and `state/` on btrfs. Other fixtures ran on the host for part of the time.
Expect other times on other hosts.

`make up` took 35 s with most image layers already cached, and `provision` 6 m 29 s. The whole
run took 2 h 7 min.

| | Intake | Active triage | Release-blocker analysis | Post-release cleanup |
| --- | --- | --- | --- | --- |
| `replay` or `resume` | 12 m 48 s | 10 m 51 s | 11 m 11 s | 6 m 12 s |
| `verify` | 11 m 28 s | 16 m 10 s | 17 m 49 s | 18 m 15 s |
| checkpoint save | 42 s | 38 s | 39 s | 36 s |
| checkpoint restore | 37 s | 30 s | 33 s | 32 s |
| checks | 722 | 998 | 1,130 | 1,174 |
| divergences | 0 | 0 | 0 | 0 |
| unverifiable | 0 | 0 | 0 | 0 |

The second `verify` at Intake, after its restore, took 10 m 21 s and reported the same counts.

## Observed durations on arm64 macOS

Every block from [First run](#first-run) through [Full cleanup](#full-cleanup) ran in order,
in one zsh 5.9 session, on 2026-12-26 UTC, at this repository's commit
`0d378521e9cfd2c3f436d4cacdf92b37f4ea6e03`, with native arm64 `bzr` 0.11.0 (`5137b98f`).
The scenario digest was
`a5ff96b8fadbdd04f75030c302c002a446bb822e0eed8c8a6296a44529373a39`.

The host ran macOS 27.3.1 on arm64 with 18 logical CPUs and 128 GiB of memory. Docker Desktop
used a local Linux arm64 daemon and both images were `linux/arm64`, with Docker 29.10.2 and
Compose 5.8.1. The run used uv 0.14.0 with Python 3.11.15. The separate `python3` on `PATH`
was 3.9.6, and the lifecycle scripts used Bash 3.2.57. The checkout and runner state were on APFS.

`make up` took 15 s, and provisioning took 4 m 22 s. The complete run took 2 h 0 m 47 s.

| | Intake | Active triage | Release-blocker analysis | Post-release cleanup |
| --- | --- | --- | --- | --- |
| `replay` or `resume` | 11 m 1 s | 9 m 44 s | 10 m 38 s | 6 m 22 s |
| `verify` | 10 m 18 s | 14 m 31 s | 17 m 45 s | 18 m 26 s |
| checkpoint save | 18 s | 18 s | 18 s | 18 s |
| checkpoint restore | 18 s | 18 s | 18 s | 18 s |
| checks | 722 | 998 | 1,130 | 1,174 |
| divergences | 0 | 0 | 0 | 0 |
| unverifiable | 0 | 15 | 51 | 51 |

The Intake mutation changed the assignee and milestone in both the view and history.
Restoring its checkpoint discarded the change. The second verification took 9 m 56 s and
again reported 722 checks, 0 divergences and 0 unverifiable claims. The other history, search
and dependency-walk examples matched their stated expectations, including six resolved
trackers, `signoff+` before `FIXED`, and ten payments bugs at `pay-m-4-1`.

All four checkpoints saved and restored successfully. Starting over reset the fixture in 4 s,
started it again in 12 s and reprovisioned it in 4 m 24 s. Canonical regeneration was
byte-identical and its 22 tests passed. Full cleanup removed this checkout's containers,
volumes, built image and `.env`, and moved its state and checkpoints to Trash. `make clean`
took 5 s.

This run preceded [#104](https://github.com/randomparity/bzr-live/issues/104). Its unverifiable
claims concern remaining and logged hours that the newer verifier now checks. The Linux
run above covers those newer checks. They have not been rerun on arm64 macOS.
