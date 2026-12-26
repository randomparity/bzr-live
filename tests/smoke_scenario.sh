#!/usr/bin/env bash
# Operator-run live proof for issues #19 and #20: provisions and replays scenarios/smoke/
# -- 20 bugs, 52 events, two products -- against the running fixture using the selected
# bzr binary, then verifies the replayed state against the scenario, reporting both
# durations. It proves that provisioning, actor switching, symbolic references and every
# supported action compose on a real Bugzilla, and that the state they leave behind is the
# one the scenario declares. The replay loses one reply on purpose, so one event is settled
# by reconciliation (issue #60).
#
# Requires: a healthy `make up` (start from CONFIRM_RESET=1 make reset for a fresh
# fixture -- Bugzilla reads containers/bugzilla/checksetup_answers.txt only at install,
# and a pre-existing fixture may already hold conflicting resource definitions), and
# BZR_LIVE_BZR pointing at a bzr binary. This script never edits docs/bzr-findings.md;
# the operator reads its output and transcribes any finding by hand.
#
# Runs on bash 3.2 -- macOS /bin/bash, the `bash` the Makefile's smoke recipes resolve to
# on the development host. So: no bash 4+ syntax here, and no version precondition either.
# That bash also discards a fatal `set -u` error's status before the EXIT trap runs, which
# is why cleanup carries a completion sentinel rather than only the status it was handed
# (issue #29).
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$ROOT"  # uv resolves the project from cwd
BZR=${BZR_LIVE_BZR:?set BZR_LIVE_BZR to the bzr binary to validate with}
SCENARIO="$ROOT/scenarios/smoke"
STATE=$(mktemp -d "${TMPDIR:-/tmp}/bzr-live-smoke-scenario.XXXXXX")
# Cleanup removes the state root on every path, so the actor keys provisioning mints never
# outlive the run. The sentinel is what makes that safe on bash 3.2: measured under
# `set -euo pipefail`, a fatal expansion error (an unbound variable under `set -u`) exits 1
# with NO trap and 0 with ANY trap there, including a status-preserving
# `cleanup(){ local s=$?; ...; exit "$s"; }`, because $? is already 0 at handler entry. So
# cleanup does not try to recover that status -- it derives one from an independent fact,
# whether control ever reached COMPLETED=1 (ADR 0010 decision 8, issue #29).
COMPLETED=0
cleanup() {
  local status=$?
  rm -rf -- "$STATE"
  if [ "$status" -eq 0 ] && [ "$COMPLETED" -ne 1 ]; then
    echo "smoke scenario: exited before finishing; see the error above" >&2
    status=1
  fi
  exit "$status"
}
trap cleanup EXIT
# Canonicalize before anything uses it: scripts/checkpoint requires every path argument to
# equal its own resolve() (src/bzr_live/checkpoint.py:155-167), and on macOS TMPDIR sits
# under the /var -> /private/var symlink, so the mktemp spelling is refused with
# "paths: store must be canonical". tests/checkpoint_smoke.sh does the same to TEMP_ROOT.
STATE=$(cd "$STATE" && pwd -P)
chmod 700 "$STATE"

# The fixture's port lives in the checkout's .env; fall back to it when the shell does
# not export BZ_PORT, so a customized port still reaches every host-side call.
# `|| true` is load-bearing: under `set -euo pipefail` a .env carrying no BZ_PORT= line
# makes grep exit 1, pipefail propagates it, and the assignment kills the script before
# the ${BZ_PORT:-8080} default below is ever reached -- turning a documented fallback
# into a bare non-zero exit. `-f2-` keeps a value containing '='.
if [[ -z ${BZ_PORT:-} && -f "$ROOT/.env" ]]; then
  BZ_PORT=$(grep -E '^BZ_PORT=' "$ROOT/.env" | tail -1 | cut -d= -f2- || true)
fi
# Guard both sources, not just .env: an exported BZ_PORT reaches the same string. An empty
# value means "not set" and takes the default below; anything else must be digits, because
# BASE_URL is passed to provision and replay as --base-url and every actor API key is sent
# there. 'BZ_PORT=8080@example.invalid' would render http://127.0.0.1:8080@example.invalid/,
# whose real host is the trailing authority rather than the loopback address it appears to
# name. Refuse rather than substitute a default, so a typo is not silently a different run.
if [[ -n ${BZ_PORT:-} && ! ${BZ_PORT} =~ ^[0-9]+$ ]]; then
  echo "smoke scenario: BZ_PORT must be digits, got '${BZ_PORT}'" >&2
  exit 1
fi
BASE_URL="http://127.0.0.1:${BZ_PORT:-8080}/"

# Every refusal the scenario is written against is pinned to a bzr revision
# (the comment above _CREATE_UNSUPPORTED, src/bzr_live/replay/actions.py). BZR_LIVE_BZR is operator-selected and may be a
# different one, so a run whose output does not name the revision cannot tell a live
# finding from a stale one. This is the first line for that reason.
BZR_VERSION=$("$BZR" --version)
echo "smoke scenario: bzr under test: $BZR_VERSION"
echo "smoke scenario: bzr-live revision"
git rev-parse HEAD

# Read the counts from the loaded scenario rather than hardcoding them, so no reported
# figure can drift from the fixture. The scenario path goes in as argv rather than being
# interpolated into the Python source, so a path containing a quote cannot alter it.
# Assign first and split second: `read ... <<<"$(...)"` takes its status from `read`, and
# an empty substitution still supplies one newline for it to consume successfully, so a
# scenario that fails to load would set empty counts and print
# "provisioning  resources ( actors)" before continuing. A plain assignment propagates the
# substitution's status, so `set -e` stops here with the loader's own
# `<file>:<line>:<json-path>: <message>` as the last thing on the terminal.
COUNTS=$(uv run --python 3.11 python -c '
import sys
from bzr_live.scenario import load_scenario
s = load_scenario(sys.argv[1])
print(len(s.events), len(s.resources),
      sum(1 for r in s.resources if r.kind == "actor"), s.digest, s.events[-1].name)
' "$SCENARIO")
read -r EVENT_COUNT RESOURCE_COUNT ACTOR_COUNT DIGEST EVENT <<<"$COUNTS"

echo "smoke scenario: provisioning $RESOURCE_COUNT resources ($ACTOR_COUNT actors)"
uv run --python 3.11 python -m bzr_live.provision "$SCENARIO" \
  --state-root "$STATE/state" --bzr "$BZR" --project-root "$ROOT" \
  --base-url "$BASE_URL"

# Wall time since a `date +%s%N` mark. bash's SECONDS counts from shell start and has
# one-second granularity, so it would fold provisioning into a figure labelled "replayed"
# and can report 0s as though that were a measurement. `date +%s%N` is available on both
# targets (BSD date on Darwin, GNU date on the CI runner) but is not a documented
# prerequisite, so fall back to whole seconds when it does not yield digits.
elapsed_since() {
  local start=$1 end ns
  end=$(date +%s%N)
  if [[ $start =~ ^[0-9]+$ && $end =~ ^[0-9]+$ ]]; then
    ns=$((end - start))
    printf '%d.%02d' $((ns / 1000000000)) $((ns % 1000000000 / 10000000))
  else
    printf '%d (whole seconds; date lacks %%N)' \
      "$(($(date +%s) - ${start%%[!0-9]*}))"
  fi
}

# Lose one reply on purpose. Without this no live run reconciles anything, and a float
# reaches the journal only through a reconciliation's read-back (issue #60). The wrapper
# forwards every call unaltered; after the one update that restricts a bug has committed, it
# discards the reply and exits non-zero, so the engine must settle that event from an
# authenticated read of the restricted bug. A real bzr failure keeps its status and stderr.
# The engine settles that failure the same way when the write committed, so the wrapper marks
# the replies it discards itself, and only after bzr succeeded (issue #115).
LOSSY_BZR="$STATE/lossy-bzr"
REPLY_DISCARDED="$STATE/reply-discarded"
cat >"$LOSSY_BZR" <<'WRAPPER'
#!/usr/bin/env bash
for arg in "$@"; do
  if [ "$arg" = --groups-add=restricted ]; then
    "$SMOKE_REAL_BZR" "$@" >/dev/null || exit
    : >"$SMOKE_REPLY_DISCARDED" || exit
    echo "smoke scenario: reply discarded after the update committed" >&2
    exit 1
  fi
done
exec "$SMOKE_REAL_BZR" "$@"
WRAPPER
chmod 700 "$LOSSY_BZR"

REPLAY_START=$(date +%s%N)
echo "smoke scenario: replaying $EVENT_COUNT events as $ACTOR_COUNT actors, losing one reply"
SMOKE_REAL_BZR=$BZR SMOKE_REPLY_DISCARDED=$REPLY_DISCARDED \
  uv run --python 3.11 python -m bzr_live.replay replay "$SCENARIO" \
  --state-root "$STATE/state" --bzr "$LOSSY_BZR" --base-url "$BASE_URL"
ELAPSED=$(elapsed_since "$REPLAY_START")
echo "smoke scenario: replayed $EVENT_COUNT events in ${ELAPSED}s (replay only,"
echo "  excluding provisioning and make up)"

# Reopen the journal, so the floats are read back by the decoder and not just accepted by the
# writer. Exit status -1 is how the engine records an event settled by reconciliation
# (src/bzr_live/replay/engine.py:24), whatever made its reply unusable; the marker is what
# says the wrapper did it.
echo "smoke scenario: checking the reconciled event"
if [ ! -e "$REPLY_DISCARDED" ]; then
  echo "smoke scenario: the wrapper never discarded a reply, so any event reported as" \
    "reconciled above is a bzr failure the replay recovered from" >&2
  exit 1
fi
uv run --python 3.11 python -c '
import sys
from bzr_live.scenario import JournalStore, load_scenario
s = load_scenario(sys.argv[1])
with JournalStore(f"{sys.argv[2]}/journal/{s.name}") as store:
    records = [store.read(event.name) for event in s.events]
settled = [r for r in records if r.exit_status == -1]
if [r.event for r in settled] != ["restrict-refund-rounding"]:
    sys.exit("smoke scenario: expected restrict-refund-rounding, whose reply was "
             f"discarded, as the 1 reconciled event; found {[r.event for r in settled]}")
name, bug = settled[0].event, settled[0].handler_output
if "restricted" not in bug.get("groups", ()):
    sys.exit(f"smoke scenario: {name} was reconciled from a read that does not show the "
             "bug in group restricted")
for field in ("estimated_time", "remaining_time"):
    value = bug.get(field)
    if type(value) is not float:
        sys.exit(f"smoke scenario: {name}: {field} is {value!r} "
                 f"({type(value).__name__}) in the journal, expected a float")
    print(f"  {name}: {field} = {value!r} ({type(value).__name__})")
' "$SCENARIO" "$STATE/state"

# Require fresh evidence even if a launcher exits successfully without running verify.
verify_smoke() {
  local output status=0
  output=$(uv run --python 3.11 python -m bzr_live.replay verify "$SCENARIO" --acceptance \
    --state-root "$STATE/state" --bzr "$BZR" --base-url "$BASE_URL") || status=$?
  printf '%s\n' "$output"
  if [ "$status" -ne 0 ]; then
    echo "smoke $1 $EVENT $DIGEST: verifier exit $status, deficit unavailable to launcher" >&2
    return "$status"
  fi
  if [[ ${output##*$'\n'} != "acceptance passed: smoke $EVENT $DIGEST" ]]; then
    echo "smoke $1 $EVENT $DIGEST: missing verification, deficit=73" >&2
    return 1
  fi
}

VERIFY_START=$(date +%s%N)
echo "smoke scenario: verifying the replayed scenario"
verify_smoke before-save
VERIFY_ELAPSED=$(elapsed_since "$VERIFY_START")
echo "smoke scenario: verified in ${VERIFY_ELAPSED}s"

# --- checkpoint round trip over the verified fixture --------------------------------
# Issue #25 asks the live path to prove that a saved checkpoint restores the state the
# scenario declares. These stages run in the replay's own state root because `verify` and
# `resume` read the journal and actor keys it holds. The store is a sibling of that root:
# scripts/checkpoint refuses a store containing the runner state or the reverse
# (src/bzr_live/checkpoint.py:334-335).
STORE="$STATE/store"
# 0700 explicitly, not at the umask: the store holds a checkpoint archive of the fixture
# database, api-key rows included, and scripts/checkpoint requires only owner rwx
# (checkpoint.py:331), so it would accept whatever the invoking shell's umask produced.
mkdir -m 700 "$STORE"
echo "smoke scenario: saving checkpoint 'smoke' over the verified fixture"
scripts/checkpoint save smoke --store "$STORE" --runner-state "$STATE/state"

# The mutation target is read from the scenario rather than pasted, for the same reason the
# counts above are: the first bug.create's SERVER alias, the actor that files it, and that
# actor's address. The server alias is not the declared one -- `_validate_events` in
# loader.py drops `alias` from the postcondition and substitutes `bzr-live-<hash>`, which is
# what the bug actually carries; `verify` still reports its findings under the declared name.
# Bugzilla validates an API key against its own address, so key and address must belong to one actor
# (tests/replay_smoke.sh, above TRIAGER_EMAIL). Assign first and split second --
# `read ... <<<"$(...)"` would take its status from `read`, and a scenario that failed to
# load would leave three empty values behind.
PROBE=$(uv run --python 3.11 python -c '
import sys
from bzr_live.scenario import load_scenario
s = load_scenario(sys.argv[1])
create = next(e for e in s.events if e.action == "bug.create")
emails = {r.name: r.data["email"] for r in s.resources if r.kind == "actor"}
print(create.expected_postcondition["values"]["server_alias"], create.actor.name,
      emails[create.actor.name])
' "$SCENARIO")
read -r PROBE_ALIAS PROBE_ACTOR PROBE_EMAIL <<<"$PROBE"
PROBE_KEY=$(cat "$STATE/state/actor-keys/$PROBE_ACTOR.key")

# `bug view` reads an alias but `bug update` cannot: at v0.11.0 UpdateArgs
# declares `pub ids: Vec<u64>` (src/cli/bug/update.rs) where ViewArgs declares
# `Vec<String>` and documents "Bug ID(s) or alias(es)" (src/cli/bug/view.rs). That asymmetry is
# finding G10 in docs/bzr-findings.md; the id is resolved here rather than worked around.
# `bzr --json` wraps its result in a schema envelope; unwrap "data", refusing a reply
# without the envelope, as `_payload` does (src/bzr_live/provision/adapters.py).
probe_view() {
  BZR_LIVE_API_KEY=$PROBE_KEY "$BZR" --json \
    --server-url "$BASE_URL" \
    --server-api-key-env BZR_LIVE_API_KEY \
    --server-email "$PROBE_EMAIL" \
    bug view -- "$PROBE_ALIAS"
}
probe_field() {
  uv run --python 3.11 python -c '
import json, sys
reply = json.load(sys.stdin)
missing = [field for field in ("schema_version", "data") if field not in reply]
if missing:
    sys.exit("smoke scenario: bzr bug view: success reply is missing " + " and ".join(missing))
print(reply["data"][sys.argv[1]])
' "$1"
}
PROBE_ID=$(probe_view | probe_field id)

# A summary the scenario does not declare, written only after the scenario's own
# verification has passed and reverted by the restore below. `summary` is the field because
# every declared summary is one of the scalars compared against `bug view`
# (_scalars in src/bzr_live/verify/checks.py); ADR 0010 decision 6 records why, and which
# alternatives verify would not have caught.
PROBE_SUMMARY="checkpoint probe: not the summary $PROBE_ALIAS declares"
echo "smoke scenario: mutating $PROBE_ALIAS (bug $PROBE_ID) as $PROBE_ACTOR"
BZR_LIVE_API_KEY=$PROBE_KEY "$BZR" --json \
  --server-url "$BASE_URL" \
  --server-api-key-env BZR_LIVE_API_KEY \
  --server-email "$PROBE_EMAIL" \
  bug update "--summary=$PROBE_SUMMARY" -- "$PROBE_ID"

# Read it back before restoring. Without this, a mutation that never reached the server and
# a restore that reverted it are the same observation.
OBSERVED_SUMMARY=$(probe_view | probe_field summary)
if [[ "$OBSERVED_SUMMARY" != "$PROBE_SUMMARY" ]]; then
  echo "smoke scenario: the mutation did not reach $PROBE_ALIAS; observed" \
    "'$OBSERVED_SUMMARY'" >&2
  exit 1
fi

echo "smoke scenario: restoring checkpoint 'smoke'"
scripts/checkpoint restore smoke --store "$STORE" --runner-state "$STATE/state"

RESTORE_START=$(date +%s%N)
echo "smoke scenario: re-verifying the restored fixture"
verify_smoke after-restore
RESTORE_ELAPSED=$(elapsed_since "$RESTORE_START")
echo "smoke scenario: re-verified the restored fixture in ${RESTORE_ELAPSED}s"

# Every event's journal record is complete, so resume adopts each one's resolved ids and
# reports it already complete without sending a mutation
# (`ReplayEngine._advance`, src/bzr_live/replay/engine.py). It asserts that the restored
# journal and the restored fixture still describe one run.
echo "smoke scenario: resuming the restored journal"
uv run --python 3.11 python -m bzr_live.replay resume "$SCENARIO" \
  --state-root "$STATE/state" --bzr "$BZR" --base-url "$BASE_URL"

COMPLETED=1
echo "smoke scenario: OK"
