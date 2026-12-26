# Prove the canonical runbook on arm64 macOS

## Problem

Issue #84 requires native arm64 macOS evidence for the canonical runbook, using
real bzr 0.11.0 or later. Existing Linux observations remain useful.

## Scope

One documentation unit updates `docs/demo-runbook.md` with recoverable cleanup
and the completed native proof at `0d378521e9cfd2c3f436d4cacdf92b37f4ea6e03`.
Use native macOS `trash -s` and retain a Linux `gio trash` branch. Full cleanup
stays standalone from the checkout root without prior session variables or functions.
Preserve the newer Linux evidence verbatim. Explain that the native run predates
#104 and does not cover its newer time checks on arm64 macOS.

Keep existing lifecycle, replay and checkpoint ownership. Runtime, scenario,
architecture, dependency and target changes remain outside this documentation
change, as do Linux reruns, benchmarks and a new native verifier run.

### Failure model

The operator uses a new local native arm64 macOS fixture with fabricated data.
Protect unrelated checkouts and their Docker resources and keep keys out of output.
A failed live step stops dependent execution and is fixed in documentation or
recorded honestly. Crash consistency and hostile actors are outside the disposable
fixture's accepted model. Record bzr limitations without compensating for them.

## Success

Record actual host and tool versions, daemon and image architectures, the tested
revision, digest and major durations. Show zero divergences at four boundaries
and intake re-verification, checkpoint saves and restores, the documented demo
expectations, reset and reprovision, identical generation and final cleanup.
Keep the completed native evidence distinct from newer runtime verification.

## Validation

- The ordered runbook and cleanup cases use `focused-test`. The case is the
  complete literal sequence in one zsh session. Its existing permanent-deletion
  version cannot supply a safe red control. The cleanup probe must reject PATH
  clobbering and propagate move failures. Its green command is the documented
  Full cleanup block in a fresh shell with throwaway paths and a lifecycle stub.
  Exercise both directories present, either absent, both absent and a failed move.
- The evidence narrative uses `task-test-not-applicable`. Its correctness depends
  on comparing recorded observations with command output. A prose snapshot would
  not verify those facts.
- Run `make test` and `make check` on the final documentation candidate. Confirm
  all 18 executable blocks still match the completed run and that canonical
  generation was byte-identical. No newer arm64 verifier run is claimed.
