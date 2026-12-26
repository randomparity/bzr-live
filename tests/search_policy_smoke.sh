#!/usr/bin/env bash
# Live proof for issue #14 (ADR 0017): Bugzilla can be told to refuse a bug search that names
# no criteria, as some production installations do. This checks the permissive default, turns
# the restrictive policy on, checks the refusal and the reads that must survive it, raw and
# through bzr, and always leaves the fixture permissive.
#
# Requires: a healthy `make up`, any scenario loaded (`make smoke` leaves one), and
# BZR_LIVE_BZR pointing at a bzr binary. The policy is server-wide, so nothing else may use
# the fixture meanwhile.
#
# Runs on bash 3.2, so no bash 4+ syntax. That bash also discards a fatal `set -u` error's
# status before the EXIT trap runs, hence the completion sentinel in cleanup (issue #29).
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$ROOT"  # uv resolves the project from cwd
BZR=${BZR_LIVE_BZR:?set BZR_LIVE_BZR to the bzr binary to validate with}
STATE=$(mktemp -d "${TMPDIR:-/tmp}/bzr-live-search-policy.XXXXXX")
COMPLETED=0

bridge() {  # bridge permissive|restrictive|mint-key|reject-unknown
  uv run --python 3.11 python -c '
import functools, subprocess, sys
from bzr_live.provision import BridgeClient, ProvisionError
from bzr_live.provision.__main__ import _compose_prefix
root, action = sys.argv[1:]
# docker compose reacts to Ctrl-C even when told to ignore it, so the restore gets its own session.
run = functools.partial(subprocess.run, start_new_session=action == "permissive")
bridge = BridgeClient(*_compose_prefix(root), run=run)
try:
    if action == "mint-key":
        print(bridge.call("create-api-key", {})["api_key"])
    elif action == "reject-unknown":
        # Past the adapter check on purpose: the bridge must refuse the name itself.
        try:
            bridge.call("set-search-policy", {"policy": "lax"})
        except ProvisionError as exc:
            if "unsupported search policy" not in str(exc):
                raise
        else:
            sys.exit("search policy smoke: the bridge accepted an unknown policy")
    else:
        bridge.set_search_policy(action)
except ProvisionError as exc:
    sys.exit(f"search policy smoke: {exc}")
' "$ROOT" "$1"
}

cleanup() {
  local status=$?
  trap '' INT TERM HUP  # a second Ctrl-C must not stop the restore
  # A subshell, so that no failure inside it can end the trap early.
  if ! (bridge permissive); then
    echo "search policy smoke: could not restore the permissive policy; see README.md" >&2
    [ "$status" -ne 0 ] || status=1
  fi
  if [ "$status" -eq 0 ] && [ "$COMPLETED" -ne 1 ]; then
    echo "search policy smoke: exited before finishing; see the error above" >&2
    status=1
  fi
  # After the restore, so that neither a slow nor a failed removal can prevent it.
  rm -rf -- "$STATE" || [ "$status" -ne 0 ] || status=1
  exit "$status"
}
trap cleanup EXIT
chmod 700 "$STATE"

# The fixture's port lives in the checkout's .env. Digits only, because the administrator's
# API key is sent to this address (see tests/smoke_scenario.sh).
if [[ -z ${BZ_PORT:-} && -f "$ROOT/.env" ]]; then
  BZ_PORT=$(grep -E '^BZ_PORT=' "$ROOT/.env" | tail -1 | cut -d= -f2- || true)
fi
if [[ -n ${BZ_PORT:-} && ! ${BZ_PORT} =~ ^[0-9]+$ ]]; then
  echo "search policy smoke: BZ_PORT must be digits, got '${BZ_PORT}'" >&2
  exit 1
fi
BASE_URL="http://127.0.0.1:${BZ_PORT:-8080}/"

raw() {  # raw PATH [curl arguments]: print the HTTP status, save the body
  local path=$1
  shift
  curl --silent --show-error --max-time 60 --get --output "$STATE/raw.json" \
    --write-out '%{http_code}' "$@" "${BASE_URL}rest/$path"
}

run_bzr() {  # run_bzr ARGS: print the exit status, save stdout and the last stderr line
  local status=0
  BZR_LIVE_API_KEY=$(cat "$STATE/key") "$BZR" --json --server-url "$BASE_URL" \
    --server-api-key-env BZR_LIVE_API_KEY --server-email "$ADMIN_EMAIL" \
    "$@" >"$STATE/bzr.json" 2>"$STATE/bzr.err" || status=$?
  tail -n 1 "$STATE/bzr.err" >"$STATE/bzr-error.json"
  echo "$status"
}

# expect LABEL WANTED ACTUAL FILE EXPRESSION [ARGS]: the status must match and the Python
# expression, over the parsed reply `r` and the arguments `a`, must be true.
expect() {
  local label=$1 wanted=$2 actual=$3 file=$4
  shift 4
  if [ "$wanted" != "$actual" ] || ! uv run --python 3.11 python -c '
import json, sys
r, a = json.load(open(sys.argv[1], encoding="utf-8")), sys.argv[3:]
sys.exit(not eval(sys.argv[2]))
' "$STATE/$file" "$@"; then
    echo "search policy smoke: FAILED: $label (status $actual, expected $wanted):" >&2
    case $file in
      bzr*) head -c 600 "$STATE/bzr.json" "$STATE/bzr-error.json" >&2 ;;
      *) head -c 600 "$STATE/$file" >&2 ;;
    esac
    echo >&2
    exit 1
  fi
  echo "  ok: $label (status $actual)"
}

echo "search policy smoke: bzr under test: $("$BZR" --version)"
install -m 600 /dev/null "$STATE/key"
bridge mint-key >"$STATE/key"
bridge reject-unknown
ADMIN_EMAIL=$(uv run --python 3.11 python -c '
import sys
from bzr_live.provision.__main__ import _admin_email
print(_admin_email(sys.argv[1]))' "$ROOT")

echo "search policy smoke: permissive default"
status=$(raw bug)
expect "raw unfiltered search succeeds and finds a bug (load a scenario if it finds none)" \
  200 "$status" raw.json 'len(r["bugs"]) > 0'
read -r BUG PRODUCT <<<"$(uv run --python 3.11 python -c '
import json, sys
bug = json.load(open(sys.argv[1], encoding="utf-8"))["bugs"][0]
print(bug["id"], bug["product"])' "$STATE/raw.json")"
status=$(run_bzr bug list)
expect "bzr unfiltered search succeeds" 0 "$status" bzr.json 'len(r["data"]) > 0'

echo "search policy smoke: restrictive policy"
bridge restrictive
status=$(raw bug)
expect "raw unfiltered search is refused" 400 "$status" raw.json \
  'r["error"] is True and r["code"] == 1000'
status=$(raw bug --data limit=1 --data include_fields=id)
expect "raw search with only limit and include_fields is refused" 400 "$status" raw.json \
  'r["error"] is True and r["code"] == 1000'
status=$(run_bzr bug list)
expect "bzr reports the refusal of an unfiltered search" 4 "$status" bzr-error.json \
  'r["error"]["type"] == "api" and r["error"]["api_code"] == 1000'
status=$(raw "bug/$BUG")
expect "raw read of bug $BUG works" 200 "$status" raw.json \
  '[b["id"] for b in r["bugs"]] == [int(a[0])]' "$BUG"
status=$(run_bzr bug view "$BUG")
expect "bzr read of bug $BUG works" 0 "$status" bzr.json 'r["data"]["id"] == int(a[0])' "$BUG"
status=$(raw bug --data-urlencode "product=$PRODUCT" --data limit=2)
expect "raw search of product $PRODUCT works" 200 "$status" raw.json \
  '0 < len(r["bugs"]) <= 2 and {b["product"] for b in r["bugs"]} == {a[0]}' "$PRODUCT"
status=$(run_bzr bug list --product "$PRODUCT" --limit 2)
expect "bzr search of product $PRODUCT works" 0 "$status" bzr.json \
  '0 < len(r["data"]) <= 2 and {b["product"] for b in r["data"]} == {a[0]}' "$PRODUCT"

echo "search policy smoke: permissive again"
bridge permissive
status=$(raw bug)
expect "raw unfiltered search succeeds" 200 "$status" raw.json 'len(r["bugs"]) > 0'

COMPLETED=1
echo "search policy smoke: OK"
