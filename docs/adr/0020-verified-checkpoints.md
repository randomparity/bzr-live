# 0020. Prepare verified canonical checkpoints in one checkout

## Status

Proposed

## Context

Issue #167 needs one long canonical build and short returns to known stages.
The manual runbook leaves acceptance and choice of matching state to the operator.

## Decision

Expose preparation and explicit replacement through `python -m bzr_live.demo`
from a dedicated checkout. Drive the existing commands with fixed state and
store paths. Require strict acceptance of the exact event and digest before
saving. Keep [cold checkpoint](0005-cold-fixture-checkpoints.md) compatibility,
quiescence and failure rules. Restore goes straight to a named bundle.

## Consequences

An operator can switch CLI builds between experiments. Verification after
restore is a separate operation. Preparation refuses occupied destinations.
Interrupted preparation can leave usable earlier checkpoints and partial
active state. Changing fixture pins requires a fresh build.

## Considered & rejected

- **Keep manual saves.** judgment: too easy to miss a failed acceptance check.
- **Add release policy to checkpoint.** judgment: mixes scenario knowledge
  into a general archive command that also saves pristine fixtures.
- **Verify inside restore.** judgment: the extra wait undermines quick repeats.
