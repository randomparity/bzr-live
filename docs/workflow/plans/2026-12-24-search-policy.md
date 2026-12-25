# Search policy: plan

Goal: let the fixture refuse searches without criteria, and prove `bzr` against it.
Architecture: one bridge operation, one adapter method, one live smoke script.
Spec: [design](../specs/2026-12-24-search-policy-design.md). Stack: Perl, Python 3.11, Bash.

Expected implementation size: 190–260 changed lines (M) — a smoke script of about 130 lines plus small edits to six files.

## Global Constraints

- Shell scripts run on Bash 3.2 and pass `shellcheck`. No runtime dependency is added.
- Bugzilla `644c66f4`; `bzr` v0.11.0. The default policy stays permissive.
- Before each commit: `make test` and `make check`.

## Files

| File | Change |
|---|---|
| `containers/bugzilla/bridge.pl` | the `set-search-policy` operation |
| `src/bzr_live/provision/adapters.py` | allowlist entry and `set_search_policy` |
| `tests/test_provision.py` | offline tests of that method |
| `tests/search_policy_smoke.sh` | new live test |
| `tests/test_smoke_trap_status.py` | one row, if the orchestrator grants the file |
| `Makefile`, `.github/workflows/container-lifecycle.yml` | target, lint entries, step, path filters |
| `README.md` | the target, and the command that sets a policy by hand |

## Task 1: the operation and its adapter

Interface provided: `BridgeClient.set_search_policy(self, policy: str) -> None`, raising
`ProvisionError`. It uses the existing `BridgeClient.call(operation, payload)`.

Verification:

- Adapter contract. Mode: focused-test. `tests/test_provision.py`, `BridgeClientTests`. Red:
  `AttributeError: 'BridgeClient' object has no attribute 'set_search_policy'`. Green:
  `uv run --python 3.11 python -m unittest tests.test_provision.BridgeClientTests -v`.
- Bridge operation. Mode: focused-test. It needs Bugzilla, so Task 2's live script is its test.
  It also sends the bridge an unknown policy directly, past the adapter's own check. Red:
  `unknown operation` against the old image. Green: `make search-policy-smoke`.

1. Add the tests, using the class's `_client` helper, and see them fail:

   ```python
   def test_search_policy_sends_the_named_policy(self) -> None:
       reply = json.dumps({"ok": True, "result": {"policy": "restrictive"}}).encode()
       client, fake = self._client([(0, reply, b"")])
       client.set_search_policy("restrictive")
       argv, kwargs = fake.calls[0]
       self.assertEqual(argv[-1], "set-search-policy")
       self.assertEqual(json.loads(kwargs["input"]), {"policy": "restrictive"})

   def test_unknown_search_policy_is_refused_before_the_bridge_runs(self) -> None:
       client, fake = self._client([])
       with self.assertRaisesRegex(ProvisionError, "permissive, restrictive"):
           client.set_search_policy("lax")
       self.assertEqual(fake.calls, [])

   def test_search_policy_reply_must_name_the_requested_policy(self) -> None:
       reply = json.dumps({"ok": True, "result": {"policy": "permissive"}}).encode()
       client, _ = self._client([(0, reply, b"")])
       with self.assertRaisesRegex(ProvisionError, "restrictive"):
           client.set_search_policy("restrictive")
   ```

2. Add `"set-search-policy"` to `OPERATIONS`, and to the class:

   ```python
   SEARCH_POLICIES = ("permissive", "restrictive")

   def set_search_policy(self, policy: str) -> None:
       """Choose whether Bugzilla accepts a search without criteria (ADR 0017)."""
       if policy not in self.SEARCH_POLICIES:
           raise ProvisionError(
               f"unknown search policy {policy!r}; use one of: "
               f"{', '.join(self.SEARCH_POLICIES)}")
       reply = self.call("set-search-policy", {"policy": policy})
       if reply != {"policy": policy}:
           raise ProvisionError(
               f"bridge did not confirm the {policy} search policy: {reply!r}")
   ```

3. In `bridge.pl`, import `Bugzilla::Config qw(:admin)`, add the operation to `%OPERATIONS`, and:

   ```perl
   # Strings, as checksetup writes them, so restoring gives back the same file.
   my %SEARCH_POLICIES = (permissive => '1', restrictive => '0');

   if ($operation eq 'set-search-policy') {
     my $policy = $request->{policy} // '';
     my $allow  = $SEARCH_POLICIES{$policy} // die "unsupported search policy\n";
     SetParam('search_allow_no_criteria', $allow);
     # write_params drops the cached parameters, so the next line reads the file.
     write_params();
     die "the $policy search policy did not take effect\n"
       unless Bugzilla->params->{search_allow_no_criteria} eq $allow;
     return {policy => $policy};
   }
   ```

4. Run the green command, then the guardrails, and commit.

## Task 2: the live test, its target and the documentation

Consumes Task 1's method and `_compose_prefix(project_root)` from
`src/bzr_live/provision/__main__.py`, which returns the arguments of `BridgeClient`.

Verification:

- Live behaviour. Mode: focused-test. `tests/search_policy_smoke.sh`. Red: with the switch to
  restrictive removed, the run exits 1 at the first refusal check. Green:
  `BZR_LIVE_BZR=<bzr> make search-policy-smoke` prints `search policy smoke: OK` and exits 0.
- Exit trap. Mode: focused-test. Offline, a row in `tests/test_smoke_trap_status.py` if granted:
  `("search_policy_smoke.sh", "uv", {"BZR_LIVE_BZR": TRUE_BINARY, "BZ_PORT": "8080"})` with
  sentinel `search policy smoke: exited before finishing`; red with the sentinel removed. Live:
  after the red run above, an unfiltered request answers 200.
- Workflow and Makefile wiring. Mode: focused-test. `make check` covers the script; the CI run of
  the pull request must show the new step. Red: `make: *** No rule to make target`.
- README. Mode: task-test-not-applicable. It is prose; its two commands are run by hand.

1. Write the script with the header, `ROOT`/`BZR`/`STATE`/`COMPLETED` preamble and `BZ_PORT`
   handling of `tests/smoke_scenario.sh`, and these parts:
   - `bridge ACTION`: a `python -c` that builds `BridgeClient(*_compose_prefix(ROOT))`, prints a
     new administrator key for `mint-key`, expects the bridge to refuse `{"policy": "lax"}` for
     `reject-unknown`, and otherwise calls `set_search_policy(ACTION)`. The script calls the first
     two at top level before any `curl`, with the key redirected to a file in `STATE`: inside
     `$(...)` an early exit would end only the subshell. The permissive control comes after them,
     so it also shows that the refused policy changed nothing.
   - `cleanup`: saves `$?`, removes `STATE`, runs `(bridge permissive)` in a subshell so that
     nothing in it can end the trap, turns a failed restore into a non-zero status with a message,
     then applies the completion sentinel.
   - `raw PATH [curl arguments]` prints the HTTP status and saves the body; `run_bzr ARGS` prints
     the exit status and saves stdout and the last stderr line.
   - `expect LABEL WANT GOT EXPRESSION FILE [ARGS]` fails, showing the reply, unless the status
     matches and the Python expression over the parsed reply is true.
2. Make the checks in the spec's three steps with those helpers. The refusals must have 400 with
   `code == 1000`, and exit 4 with `api_code == 1000` and `type == "api"`.
3. Add the `search-policy-smoke` target and list the script in both `make check` lists. Add the
   workflow step between the smoke and checkpoint steps, and the script to both `paths` lists.
4. Document the target in the README, with the command that sets a policy by hand.
5. Rebuild with `make up` and run the green command. Then run it with the switch removed, see it
   fail, and check the fixture is permissive. Run `make checkpoint-smoke`; on a reset fixture run
   `make smoke`, `make search-policy-smoke` and `make checkpoint-smoke` in CI order.
6. Run the guardrails and commit.

Rollback: set the permissive policy, then revert the commits and rebuild. A fixture left
restrictive keeps that setting until `make reset`.
