# Verified local checkpoints for #167

## Scope and success

Implement [ADR 0020](../../adr/0020-verified-checkpoints.md) as one checkout
command. From a clean, dedicated checkout, run `make init`, select an unused
port in the generated private environment, then run `python -m bzr_live.demo
prepare --bzr PATH`. Require fresh state, sibling store and project. Start
through lifecycle, provision once, replay Intake and resume through the
three subsequent runbook events. Pass one selected CLI, the checkout's own
loopback endpoint and one state root throughout. Require success and the exact
`verify --acceptance` pass line for each event and reviewed digest before
saving it under its event name. On failure, stop with stage and recovery
guidance. Retain earlier bundles. Record both revisions with the results.

On the running stack, `python -m bzr_live.demo restore EVENT --replace`
discards active volumes and state only via checkpoint restore. The operator
can follow the runbook to edit the Intake report through bzr, restore and
recheck acceptance. No migration or changes to manual callers are needed.
Keep #168 triage, CLI assertions and pin adoption, shared bundles, hosting,
version expansion and alternate writes outside this work. The operator owns
new Mac timing evidence.

## Global Constraints

Python 3.11+ via uv, standard library only. Support x86_64 Linux and arm64
macOS. Use the existing Docker Compose v2 lifecycle and selected bzr v0.11.0
or later. Keep keys and bundles private and out of ordinary output.

## Failure model

- Actors and deployments
  - One local operator, one idle dedicated fixture on a local Docker daemon.
- Invariants and assets at stake
  - No save on failed or missing acceptance. Preserve unrelated checkouts.
  - Replace only the selected checkout's active state with explicit consent.
- Accepted failure classes
  - Interrupted preparation can require a rebuild. Fixture data is disposable.
  - Concurrent use or changing files, images or ports during a run violates
    the operator's quiescence and fixed inputs preconditions.
- Covered elsewhere
  - ADR 0005 owns bundle validation, destructive retries and lifecycle locks.
  - ADR 0018 owns coverage thresholds. AGENTS.md governs unsupported writes.

## Threat model

- Added boundaries are CLI selections, checkout paths, port and child results.
  Existing commands gain no permissions or new input formats.
- Trust the operator, local data, selected tools and Docker per AGENTS.md.
  Protect against mistakes. Hostile users and remote daemons are out of scope.
- Restrict event names, reject overrides and check project port ownership.
  Use argument vectors and fixed paths. Reject occupied preparation paths
  including symlinks. Checkpoint validates restore paths and compatibility.
  Report stage failures without dumping child output or credentials.
