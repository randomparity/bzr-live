# 0015. A declared value `bzr` cannot read back fails the run, where a filed defect is the cause

## Status

Accepted (2026-09-06)

## Context

[ADR 0008](0008-semantic-scenario-verifier.md) decided the verifier's disposition for a value
`bzr` cannot read: *"A value `bzr` cannot read back is reported `unverifiable`, with the field,
the alias, and the finding citation — and does not fail the run. The report counts divergences
and unverifiable claims separately; the exit status follows divergences alone."* Its
*Considered & rejected* list weighed the opposite and declined it: *"**Fail the run on an
unverifiable claim.** judgment: turns `make smoke` permanently red for gaps already recorded,
and a gate that is always red is a gate nobody reads."*

That reasoning was a **cost** judgment, not a correctness one, and it was sound. A waiver
prints the field, the alias and the finding citation; it loses no evidence a reader needs. What
it buys is a gate that keeps discriminating for every other assertion, and ADR 0008 valued that
above the sharper signal a refusal gives. Nothing since has shown the judgment wrong.

Two things have changed around it: a defect that makes one read impossible, and a stated
direction for what the verifier does about that.

Issue #42 declared the first bug `groups` value in `scenarios/smoke`, and its first live run
produced finding [D12](../bzr-findings.md#d12), filed upstream as
[`bzr#719`](https://github.com/randomparity/bzr/issues/719). `bzr` reads a bug's links through
Bugzilla's *search* endpoint, which filters a bug the caller cannot see into an empty `200`
rather than faulting. No error status fires `bzr`'s alternate-auth retry, so the read stays
unauthenticated and `links.rs` reports the root absent — to a caller that `bug view` serves the
same bug to, in the same run. `Verifier._read_all` reads every bug's topology unconditionally,
so **any** scenario declaring a bug group meets this.

**That scenario data was then held back, and this rule ships unexercised.** Priced honestly,
the cost was larger than the decision that authorized it had assumed: `make smoke` gates on
`pull_request` *and* on `push: branches: [main]`, so declaring a group would have turned the
default branch red for every later push touching those paths, and would have stopped CI's
checkpoint round trip with it. `scenarios/smoke` therefore declares no bug group, issue #42
stays open, and nothing triggers the rule below today. The rule is recorded now rather than
when a scenario first needs it, because the reasoning belongs with the code that implements
it — and because a reader of ADR 0008 must be able to find out that its disposition no longer
holds everywhere, whether or not anything currently exercises the difference.

Issue #59 sets the repository's direction on exactly this question. Its Notes say what this
record follows: *"This issue makes the fixture **fail loudly**, not compensate."* That is
`AGENTS.md`'s rule applied to the verifier, and it is the ground this decision stands on.

**What #59 does not do, stated because an earlier draft of this record relied on it and was
wrong.** #59 does not convert waivers generally: its Scope is two items — turn
`UNVERIFIABLE_FIELDS["estimated_hours"]` into a conditional refusal, and retarget
`check_comment_transport`'s diagnostic. `remaining_hours` and the work-time hours stay waived,
as this record's Decision also says. And the alternative weighed here was never a
`UNVERIFIABLE_FIELDS` entry at all — it would have been a `Finding("unverifiable", ...)`
emitted from `Verifier._links`, a different mechanism in a different module. **So #59 would
not have removed the waiver this record declines to add.** #59 is also `status:blocked` on
issue #58.

**What #59 shares with this is the signal, and that is why its approach is the precedent.**
#59's detectable class is *"fields Bugzilla withholds while still answering 200"*, and it
rules out the other by name: *"A `401` is not usable, because `bzr` repairs it."* D12's read
is in the first class, not the second — the search endpoint answers **200** with an empty
list, which is precisely a withheld 200. The 401 in this story belongs to the *direct*
endpoint `bug view` reads, where `bzr`'s retry does repair it and the read succeeds. So #59
and this record answer the same shape of problem the same way; they differ only in which
field, and in which module the answer lives.

**A conflict followed from that, and deferring the scenario data is what resolves it.** #59's
acceptance criteria require *"a live `make smoke`"* to pass. Under this change's original
scope, which declared a bug group in `scenarios/smoke`, `make smoke` did not pass — so #59
could not have met that criterion on `main` without the upstream fix or an amendment to its own
criteria. With the data held back the rule never fires, `make smoke` stays green, and #59's
criteria stay satisfiable. The analysis is kept rather than deleted because it is part of why
the deferral is right, and because the conflict returns the moment a scenario declares a bug
group: whoever does that meets #59 as well as this record.

## Decision

**Where a declared value cannot be read because of a `bzr` defect this repository has recorded
and filed, the verifier refuses and the run fails, naming the finding and its upstream issue at
the point of failure.** This amends ADR 0008's disposition for that one class. ADR 0008 stays
Accepted and is not superseded: its rule still governs every other unreadable value, including
the `timetrackinggroup`-gated time fields, which continue to be waived through
`UNVERIFIABLE_FIELDS` and continue not to fail the run.

The class is drawn narrowly, by three conditions together — a **filed** upstream defect, a
value the scenario **declares**, and a read that reports **absence** rather than a shape it
does not recognise. `Verifier._links` implements exactly that: it rewrites only `ReadNotFound`,
only for a bug whose fold carries a declared `groups` set, and its message names D12 and
`bzr#719`.

**The refusal retires itself.** Nothing has to be removed when the defect is fixed: the rewrite
fires only on a read that failed, so a read that succeeds never reaches it. Two independent
upstream fixes each close it —
[`bzr#719`](https://github.com/randomparity/bzr/issues/719) reading the root through the direct
path, or [`bzr#713`](https://github.com/randomparity/bzr/issues/713)'s auth work making the
search request authenticate. D12's measurement table settles the second: the same request
already returns the bug under query-parameter auth, so an authenticated search needs no change
in this repository at all.

## Consequences

**Amended 2026-12-24 (issue #42): a committed scenario now declares a bug group.**
`scenarios/smoke` restricts `pay-refund-rounding`, so the statements in this record that no
committed scenario does, and that issue #42 stays open for want of one, describe the state at
acceptance. CI's `bzr` pin is now v0.11.0, which carries the `bzr#719` fix: there the
restricted bug's links read succeeds and `make smoke` passes, so the predicted red gate and
lost checkpoint coverage do not occur. The rule itself is unchanged and still fires on a
build without the fix. The restricted bug has no dependency or duplicate edge, so the
neighbour case below stays unreached (issue #67).

**Amended 2026-12-24 (issue #68): two consequences below no longer hold at v0.11.0.** The
last one says separating a usage error from a not-found needs a change to `bzr`'s CLI
contract. That was wrong: both exit 2, but a not-found carries a stderr JSON error whose
`type` is `not_found`, and a usage error is plain text. `BzrClient.read` now reads exit 2 as
absent only on that `type` and otherwise raises with `bzr`'s message. `check_link_bound`
keeps its depth bound as a refusal before any read. The one before it, a restricted neighbour
reported as a false divergence, is resolved by the authenticated link reads in v0.11.0;
issue #67 records the evidence and what CI does not cover.

**Amended 2026-12-24 (issue #59): a declared `estimated_hours` is in this class.** The
Decision above lists the `timetrackinggroup`-gated time fields as still waived. That holds for
`remaining_hours` and the work-time hours only. `bzr` v0.11.0 reads `estimated_time` back, so
the verifier compares it, and a declared value absent from the read is refused, naming finding
D8 and [`bzr#713`](https://github.com/randomparity/bzr/issues/713). The three conditions hold:
the defect is filed, the scenario declares the value, and the read reports absence. Like the
links refusal, it retires itself. **Its limit:** only declared data can expose an anonymous
read: an estimate, or a private comment when XML-RPC is also down. A scenario that declares
neither, and restricts no bug, passes silently on a `bzr` that reads anonymously.

**Amended 2026-12-25 (issues #129 and #145): a declared private comment is in this class, and two
statements here are out of date.**

- The limit in the amendment above is out of date. An anonymous read is exposed by a declared
  estimate, private comment or private attachment. A restricted bug exposes one on a `bzr` older
  than v0.10.0 (finding D12). On a later one it depends on whether `bzr` retries a header-auth
  read that gets a 401: `0381ad21` does not, and v0.11.0 does, which hides it unless another bug
  links to the restricted one. `bug links` on that other bug looks up its links with a search, and
  an anonymous one gets a 200 without the restricted bug, so nothing is retried and `verify` reports
  a divergence (all read from the source, not run).
  XML-RPC no longer matters, because `comment list` now uses the default transport. A
  missing private comment is refused, naming finding D8 and `bzr#713`. A missing private
  attachment is reported as a divergence: `check_attachments` has no such refusal, and issue #145
  did not add one. A scenario that declares none of these can still pass silently.
- The entry on `--api xmlrpc` below compares it with `observed.py`'s `--api hybrid` selection for
  comments and attachments. That selection is gone, and every read uses the default transport. The
  entry's reason for rejecting `--api xmlrpc` is unchanged.

Tested on 2026-12-25 at `bzr 0.11.0 (5137b98f)` and `0381ad21`, with a stand-in that returned the
outsider's thread for a default-mode `comment list`: `verify` stopped and named the comment. While
it still passed `--api hybrid`, the same run passed. The private attachment case was read from
the code, not run: `scenarios/smoke` declares no private attachment.

**Amended 2026-12-25 (issue #104): a missing remaining time is in this class too.** `verify` now
asserts remaining and logged hours, so none of the time fields is waived. A bug whose events set a
remaining time, which includes each bug that logs hours, is refused when `remaining_time` is missing
from the read, as one with an estimate is for `estimated_time`. Bugzilla leaves hours rows out of
`bug history` for the same callers. Those rows are read by the same actor after this check, so a
withheld row is not reported as a divergence. Read live at `bzr 0.11.0 (5137b98f)`: a read with no
key returned neither the fields nor the rows.

**Amended 2026-12-26 (issue #157): a declared private attachment is in this class too.** The
amendment for issues #129 and #145 says a missing one is reported as a divergence. It is now refused,
naming finding D8 and `bzr#713`, when it is missing from the insider's `attachment list` reply. A
missing public attachment, and one listed more than once, are still divergences. Run live at
`bzr 0.11.0 (5137b98f)` on a scratch scenario with a private attachment, because `scenarios/smoke`
still declares none: `verify` passed, and with a stand-in that left the attachment out of the list it
stopped and named it. A REST read of that list with no key answered 200 without the attachment.

- **Nothing changes today.** No committed scenario declares a bug group, so the refusal is
  unreachable and `make smoke` stays green. The consequences below are what happens the first
  time one does — which is why the scenario data was held back, and why they are stated here
  in full rather than discovered then.
- **The cost ADR 0008 predicted is deferred, not avoided.** When a scenario declares a group,
  `make smoke` goes red for every run of it, on **both** CI arms:
  `.github/workflows/container-lifecycle.yml` triggers on `pull_request` **and** on
  `push: branches: [main]`, over the same path list — `scenarios/**`, the containers, the
  compose file, `Makefile`, the lifecycle and checkpoint scripts, `tests/smoke_scenario.sh`,
  and `README.md`. So the **default branch's own** `Container lifecycle` run goes red and
  stays red for every later push touching those paths. A red check on a pull request and a red
  `main` are different signals: the second is what a maintainer, a status badge, and anyone
  bisecting reads as "the repository is broken". A genuine replay-engine regression would
  produce the same red, indistinguishable from the job's status alone. That is exactly what
  ADR 0008's rejected entry described, and pricing it is what moved the scenario data out of
  this change.
- **CI's checkpoint round trip would stop running with it.** In that job,
  `Exercise checkpoint round trip` (`make checkpoint-smoke`) is the step *after*
  `Exercise the live scenario smoke path`, and only `Clean project resources` carries
  `if: always()`. Once `make smoke` fails, the checkpoint step never executes, so the cost
  includes the save/restore coverage, not only the verify coverage.
- **And the verify stage would assert nothing while it stood.** `Verifier.run` prints its
  findings only after every read returns, so the refusal unwinds `_read_all` and discards the
  findings already collected — including the restricted bug's own `groups` comparison — and
  every bug after it in fold order goes unread. Measured on the reverted-out scenario: the
  restricted bug was eleventh of twenty, so nine were never read, against a `main` that
  reports 69 checks over 20 bugs.
- Nothing silently passes. The exit status is non-zero on either disposition, so no green run
  is produced that would not have been produced before.
- The refusal's message is the operator's whole diagnosis: it names the finding, the upstream
  issue, that the fixture and scenario are both correct, and that it retires on its own. A
  reader who sees it needs neither this record nor the findings file to act.
- `ReadNotFound` is added to `verify/__init__.py` and raised by `ServerReader._object`. Callers
  that catch `VerifyError` are unaffected; only a caller that must distinguish absence from an
  unrecognised reply shape needs the subclass.
- **The narrowing covers the root of a links read and not a neighbour of one.** `bzr`'s own
  ADR 0006 decides that *"related bugs that cannot be fetched are silently skipped"*, and D12's
  upstream argument turns on that root-versus-related line. The other side of it lands here: if
  a future scenario restricts a bug that carries a dependency or duplicate edge, an
  *unrestricted* neighbour's walk loses it silently and `check_links` reports a missing edge as
  a **divergence** — which in this repository means "the replay wrote the wrong thing", against
  a fixture that is correct. Not reachable today, since no committed scenario restricts a bug at
  all; and it was not reachable under the reverted-out scenario either, whose restricted bug
  carried no edges. A scenario that restricts a bug inside the link graph needs this resolved
  first.
- **One residual misdiagnosis remains, narrowed but not closed.** `bzr` exits 2 both for
  not-found and for a clap usage error, and `BzrClient.read` maps that status to absent, so a
  malformed invocation against a restricted bug would still be reported as D12. The one route
  reachable from a declared scenario — a graph deeper than `bzr`'s `--depth` ceiling of 10 —
  is now refused by `check_link_bound` before any argument is built. What is left needs a
  change to `bzr`'s CLI contract, which the repository already refuses rather than absorbs
  elsewhere.

## Considered & rejected

- **Report the links read `unverifiable` and let the run pass, per ADR 0008 unchanged.**
  judgment, and the strongest alternative here: it is the disposition ADR 0008 prescribes, it
  would keep the gate discriminating for every other assertion, it would keep `main` green,
  and it would leave the checkpoint step running. Its cost is that `make smoke` would pass
  over a read `bzr` cannot perform, which is the shape `AGENTS.md` names — *"A fixture that
  quietly compensates reports success while proving nothing"* — and which issue #59 states as
  the repository's direction for the verifier. The operator weighed both and chose the refusal
  on 2026-09-06. This is a judgment call between two defensible dispositions, not a
  correctness result, and this record does not claim otherwise.
- **Route the links read through `--api xmlrpc`.** verified: measured working — the XML-RPC arm
  fetches each node through the direct path, so the alternate-auth retry fires and the read
  succeeds. Rejected because it would leave `make smoke` green over a read `bzr` cannot perform
  on its default transport, which is the compensation `AGENTS.md` forbids: *"A fixture that
  quietly compensates reports success while proving nothing."* It differs from `observed.py`'s
  existing `--api hybrid` selection, which is `bzr`'s own documented setting for the private
  comment and attachment data it is used for; nothing documents `xmlrpc` as the transport for
  links, and it happens to work only as a side effect of that arm's request shape.
- **Narrow the CI trigger so `make smoke` stops gating the affected paths.** judgment: it
  converts a visible cost into an invisible one and removes the gate the repository relies on
  for every other assertion. Explicitly withheld by the operator.
- **Ship the rule *and* the scenario data together, accepting a red gate now.** judgment, and
  the one this record reversed. It was the original decision, taken when the cost was
  understood as "this pull request's live arm is red". Repriced against the `push: branches:
  [main]` arm and the checkpoint step, the operator withdrew it on 2026-09-06: the same gate
  would have been red for every unrelated pull request touching those paths, and for `main`
  itself. Deferring the scenario costs nothing that this branch proves — the write path was
  exercised live before the data was reverted out, and that evidence is preserved in
  [D12](../bzr-findings.md#d12) — and it moves the red to whenever a scenario genuinely needs
  a bug group, by which time upstream may have closed `bzr#719`.
- **Amend ADR 0008 in place, or mark it superseded.** judgment: its rule still governs every
  unreadable value outside this class, so a supersession banner would overstate what changed.
  A narrow amending record leaves both readable.
