# 0017. The restrictive search policy is Bugzilla's own parameter, set through the admin bridge

## Status

Accepted (2026-12-24)

## Context

Some production Bugzilla installations refuse a bug search that names no criteria, with API code
1000. The stock fixture accepts one, so a green run here says nothing about how `bzr` behaves
under that policy. Issue #14 proposed a loopback gateway that matches prohibited requests and
returns recorded error bodies.

Bugzilla already implements the policy. The boolean parameter `search_allow_no_criteria`
(`Bugzilla/Config/Query.pm`, default on) decides whether `Bug.search` raises
`buglist_parameters_required`, which is code 1000 (`Bugzilla/WebService/Constants.pm`). `bzr` has
no command that writes a server parameter, and Bugzilla's WebService offers none.

## Decision

Add one operation, `set-search-policy`, to the container-local admin bridge of
[ADR 0004](0004-bugzilla-resource-provisioning.md). It accepts two names, `permissive` and
`restrictive`, and writes that parameter through `Bugzilla::Config`. This is the bridge used for
what it is authorized for, a setup surface `bzr` does not offer. It is not a new workaround.

The fixture stays permissive. `make search-policy-smoke` checks the permissive behaviour first,
switches to restrictive, checks that, and restores permissive from its exit trap.

## Consequences

- The refusal is produced by the Bugzilla code that production runs, so its status, code and
  message are measured and not recorded by hand.
- The setting is server-wide and takes effect on the next request, without a restart. Nothing else
  may use the fixture while the live policy test runs.
- The setting lives in the Bugzilla data volume. It survives a restart, and a checkpoint saved
  while it is restrictive restores it as restrictive. A test killed with `SIGKILL` leaves it
  restrictive until the permissive policy is set again.
- No scenario declares the policy, so it combines with any scenario.
- The bridge is copied into the image, so this change alters the image inputs and earlier
  checkpoints stop restoring.

## Considered & rejected

- **A loopback policy gateway.** verified: with the parameter off, Bugzilla `644c66f4` answers an
  unfiltered `GET /rest/bug` with HTTP 400 and code 1000, while a read of one bug and a search by
  product answer 200 (measured with curl on the running fixture). judgment: a gateway would add a
  service that guesses at Bugzilla's rule. That rule is not obvious: `limit`, `order` and
  unknown fields do not count as criteria, and `id` does.
- **Set the parameter in `checksetup_answers.txt`.** judgment: that fixes one policy at install,
  so the permissive control would need a second fixture.
- **Declare the policy in the scenario.** judgment: it would tie a deployment property to scenario
  data, and the issue asks for the two to stay independent.
- **Do nothing.** judgment: the behaviour production clients meet would stay untested here.
