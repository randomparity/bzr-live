# Hidden blockers and pending requests

Use `scenarios/triage` in a dedicated checkout with a fresh Bugzilla database.
Keep its keys and journal together. IDs vary between installs.

## Baseline at `restrict-blocker`

Both readers can see `bug:root`, its public `attachment:notes` and `bug:clear`.

- For [bzr #1507](https://github.com/randomparity/bzr/issues/1507),
  `bug:root` depends only on the open `bug:blocker`. The reader `member`
  belongs to `restricted` and can read it. The authenticated `nonmember`
  has no incidental role and gets `inaccessible` (102). Missing, failed
  authentication and an empty result are failures. `bug:clear` has no dependencies.
- For [bzr #1506](https://github.com/randomparity/bzr/issues/1506),
  `member` requested `review?` from `nonmember` on `bug:root`.
  The same bug has `signoff?` from `operator` to `observer`.
  Neither reader participates in that request. On `bug:clear`, `member`
  requested review from `nonmember`, who cleared it.

For baseline-only work, follow the repository's provision, replay and
`verify --acceptance` commands with `scenarios/triage` and the same private
state root. After verification, use `resolve_ids(scenario, store)` from
`bzr_live.verify.runner` with the loaded scenario and the `JournalStore`
at `<state-root>/journal/triage`. The result maps the aliases above to IDs.
The attachment has no flags at this point.

## Run the disposable experiment

From the checkout root, set `BZR_LIVE_BZR` to the absolute path of the selected
bzr executable. Use a free port and keep it exported for the whole run.

```sh
export BZ_PORT=8080
make up && uv run --python 3.11 python -m unittest tests.triage_live
```

The test provisions, replays and verifies with temporary private state.
It checks the readers, blocker and pending requests, then runs
`bzr attachment update` as `nonmember` to request `feedback?` from `member`
on `attachment:notes`. It reads back the attachment ID, parent, status,
setter and requestee. This action stays outside the replay journal.

Keep the reported fixture revision, bzr version, digest, stage and result.
Record the build's source revision if bzr omits it. The test removes its
temporary keys and journal. After success or failure, discard this checkout's
disposable database and credentials with `CONFIRM_CLEAN=1 make clean` before
another run.
