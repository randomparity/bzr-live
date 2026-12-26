"""Offline invariants over the committed smoke scenario (issue #19).

These assertions run with no server and no Docker. Six are guards, shared with the
canonical scenario through `tests/scenario_guards.py`, and what each one buys differs -- the honest accounting, because an overstated rationale is how a
test keeps being trusted for a reason it does not earn:

- `test_private_comment_author_is_an_insider` moves a *loud* failure earlier.
  Bugzilla's `Comment.pm::_check_isprivate` raises `user_not_insider` for a
  non-insider, so a live replay would abort with an error; this catches it at
  `make test` instead, without a container.
- `test_attachment_summaries_fit` duplicates a precondition the engine already
  enforces: `BugAttachHandler.check_supported` refuses an over-length rendered
  summary, and `ReplayEngine._check_local_preconditions` runs `check_supported`
  over every event before any mutation. Its value is the same shift -- offline
  rather than mid-replay -- not extra coverage. It covers `bug.attach` only;
  `AttachmentUpdateHandler` carries the same ceiling for `attachment.update`.
- `test_creates_declaring_assignee_or_edges_are_privileged` is the only one aimed
  at a *silent* server-side substitution (`Bugzilla/Bug.pm:1449-1454` and
  `:1707-1709`). On the pinned image that substitution is currently unreachable:
  stock `editbugs` carries `userregexp => '.*'` (`Bugzilla/Install.pm:134-138`), so
  every account is granted it automatically. The assertion tests the *declared*
  group set, which is the property the scenario controls, and it would bite if that
  regexp were ever cleared.
- `test_group_restricted_bugs_are_only_touched_by_members`,
  `test_group_restricted_bugs_declare_no_private_comment` and
  `test_the_verifier_reader_holds_every_restricted_bugs_group` are the same *loud*
  shift as the first guard, covering the three ways a declared bug group aborts a
  live run: a Bugzilla refusal mid-replay, a visibility read that cannot be issued
  at all, and a reader that cannot open the bug every check reads through. Each
  states its own reason where it is written.

  Their real case is `pay-refund-rounding`, restricted by
  `restrict-refund-rounding` (issue #42), and they check it at `make test` rather
  than partway through a replay -- which is how all three were found.

See docs/workflow/specs/2026-09-01-smoke-scenario-design.md, "Proof".
"""

from __future__ import annotations

import unittest
from pathlib import Path

from bzr_live.replay.actions import DEFAULT_MILESTONE, HANDLERS
from bzr_live.verify.expected import fold

from tests.scenario_guards import ScenarioGuards, blocks_graph, paths

SMOKE = Path(__file__).resolve().parent.parent / "scenarios" / "smoke"

# Pinned so that editing the fixture is a deliberate two-file change. Every edit
# changes this digest and invalidates any journal written against the old content
# (ADR 0006), which is the consequence ADR 0007 records and this constant enforces.
EXPECTED_DIGEST = "e0b314e82d71445c00ce948a23a114d1310218565f7ccf708c32c023fde103cb"

# The chain and the diamond, named once so a topology edit fails here rather than
# in a test body that reads like an incantation.
CHAIN = ("dun-retry-storm", "inv-tax-mismatch", "cart-double-charge")
DIAMOND_APEX = "pay-token-leak"
DIAMOND_SINK = "dun-wrong-locale"


class SmokeScenarioTest(ScenarioGuards, unittest.TestCase):
    SCENARIO = SMOKE

    def test_digest_matches_the_pinned_value(self):
        self.assertEqual(
            self.scenario.digest, EXPECTED_DIGEST,
            "the fixture changed; update EXPECTED_DIGEST deliberately and note that "
            "any journal written against the old content is now invalid")

    def test_twenty_bugs_across_two_products(self):
        self.assertEqual(len(self.creates), 20)
        self.assertGreaterEqual(len(set(self.product_of.values())), 2)

    def test_dependency_chain_is_three_deep_and_crosses_products(self):
        edges = blocks_graph(self.scenario)
        for source, target in zip(CHAIN, CHAIN[1:]):
            self.assertIn((source, target), edges, f"missing chain edge {source}->{target}")
        self.assertGreater(
            len({self.product_of[alias] for alias in CHAIN}), 1,
            "the dependency chain does not cross a product boundary")

    def test_diamond_has_two_distinct_paths(self):
        found = paths(blocks_graph(self.scenario), DIAMOND_APEX, DIAMOND_SINK)
        self.assertEqual(len(found), 2, f"expected two paths, found {found}")

    def test_exactly_one_duplicate_assignment(self):
        duplicates = [
            event for event in self.scenario.events
            if event.action == "bug.update"
            and event.expected_postcondition["values"].get("duplicate_of") is not None
        ]
        self.assertEqual(len(duplicates), 1)
        values = duplicates[0].expected_postcondition["values"]
        # bzr's --dupe-of carries conflicts_with for both (finding G5).
        self.assertNotIn("status", values)
        self.assertNotIn("resolution", values)

    def test_reopening_present(self):
        statuses = [
            event.expected_postcondition["values"]["status"]
            for event in self.scenario.events
            if event.action == "bug.update"
            and event.expected_postcondition["target"].name == "pay-decline-copy"
            and "status" in event.expected_postcondition["values"]
        ]
        resolved = statuses.index("RESOLVED")
        self.assertIn(
            "CONFIRMED", statuses[resolved + 1:],
            f"no resolved-to-open transition in {statuses}")

    def test_a_bug_group_restriction_is_declared(self):
        """Issue #42: the groups write path is only proven live if something declares it.

        The contract accepts `groups` on both bug payloads and the verifier folds it as
        an asserted field, but a path no scenario declares is exercised by the unit
        suite alone -- and `scenarios/smoke/` is the one CI replays against a real
        Bugzilla.
        """
        self.assertTrue(
            self._restricted_bugs(),
            "no event declares a bug 'groups' value, so no live run drives the groups "
            "write path")

    def test_payloads_released_by_issue_85_are_declared(self):
        """Issue #151: replay used to refuse these, so only a declaration keeps them proven."""
        def values_of(action):
            return [event.expected_postcondition["values"]
                    for event in self.scenario.events if event.action == action]

        creates = values_of("bug.create")
        hyphenated = {values["status"] for values in values_of("bug.flag")
                      if "-" in values["flag_type"].name}
        # The changes the verifier expects: an update that restates a value makes none.
        changed = {(change.field, change.value) for bug in fold(self.scenario).bugs.values()
                   for change in bug.history if isinstance(change.value, str)}
        declared = {
            # Bugzilla overwrites the remaining time when a create gives both, so each hours
            # field is proven only on a create that omits the other.
            "estimated_hours on create": any(
                v["estimated_hours"] and v["remaining_hours"] is None for v in creates),
            "remaining_hours on create": any(
                v["remaining_hours"] and v["estimated_hours"] is None for v in creates),
            "custom_fields on create": any(v["custom_fields"] for v in creates),
            "version on update": any(field == "version" for field, _ in changed),
            "null milestone on update": ("target_milestone", DEFAULT_MILESTONE) in changed,
            "hyphenated flag requested": "?" in hyphenated,
            "hyphenated flag cleared": "X" in hyphenated,
        }
        self.assertEqual([name for name, found in declared.items() if not found], [])

    def test_every_handler_action_is_exercised(self):
        self.assertEqual({event.action for event in self.scenario.events}, set(HANDLERS))

    def test_all_custom_field_types_assigned(self):
        """Criterion 4 asks for all three *types*, not merely all declared fields."""
        type_of = {
            resource.name: resource.data["field_type"]
            for resource in self.scenario.resources
            if resource.kind == "custom-field"
        }
        assigned = {
            assignment["field"].name
            for event in self.scenario.events
            if event.action == "bug.custom-field-set"
            for assignment in event.expected_postcondition["values"]["values"]
        }
        self.assertEqual(assigned, set(type_of), "not every declared custom field is set")
        self.assertEqual(
            {type_of[name] for name in assigned},
            {"text", "single-select", "multi-select"})


if __name__ == "__main__":
    unittest.main()
