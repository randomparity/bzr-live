from __future__ import annotations

import unittest
from dataclasses import replace
from pathlib import Path

from bzr_live.scenario import Reference, load_scenario
from bzr_live.verify.expected import (
    DEFAULT_ASSIGNEE_UNVERIFIABLE, INSIDER_GROUP, ExpectedFlag, fold, link_edges, reachable)

ROOT = Path(__file__).resolve().parents[1]
SMOKE = ROOT / "scenarios" / "smoke"
HOURS = {"estimated_time", "remaining_time", "work_time"}
GROUPS_UPDATE = ROOT / "tests" / "fixtures" / "verify-groups-update"


class FoldSmokeScenarioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.expected = fold(load_scenario(str(SMOKE)))

    def test_every_declared_bug_is_folded(self) -> None:
        self.assertEqual(len(self.expected.bugs), 20)

    def test_reopening_cycle_folds_to_the_last_declared_state(self) -> None:
        bug = self.expected.bugs["pay-decline-copy"]
        self.assertEqual(bug.scalars["status"], "RESOLVED")
        self.assertEqual(bug.scalars["resolution"], "FIXED")
        self.assertEqual(bug.scalars["assigned_to"], "releaser@example.test")

    def test_set_fields_fold_as_the_union_of_declarations(self) -> None:
        bug = self.expected.bugs["cart-double-charge"]
        self.assertEqual(bug.names["keywords"], frozenset({"regression", "perf"}))
        self.assertEqual(
            bug.names["cc"],
            frozenset({"reporter@example.test", "triager@example.test"}))

    def test_keyword_delta_reaches_history_not_the_whole_set(self) -> None:
        bug = self.expected.bugs["cart-double-charge"]
        # keywords is a _NAME_SETS field, so the change carries the added members as a
        # frozenset even when only one was added -- check_history splits the observed
        # value on ", " and compares sets, so the single-addition case is not special.
        added = [c.value for c in bug.history if c.field == "keywords"]
        self.assertEqual(added, [frozenset({"perf"})])

    def test_create_contributes_no_history(self) -> None:
        bug = self.expected.bugs["cart-empty-crash"]
        self.assertEqual(bug.history, ())

    def test_inverse_blocks_edge_lands_on_both_endpoints(self) -> None:
        self.assertIn("inv-tax-mismatch",
                      self.expected.bugs["cart-double-charge"].edges["depends_on"])
        self.assertIn("cart-double-charge",
                      self.expected.bugs["inv-tax-mismatch"].edges["blocks"])

    def test_dupe_edge_is_recorded_on_the_source_only(self) -> None:
        self.assertEqual(
            self.expected.bugs["cart-dupe-report"].duplicate_of, "cart-double-charge")
        self.assertIsNone(self.expected.bugs["cart-double-charge"].duplicate_of)

    def test_duplicate_unasserts_status_and_resolution(self) -> None:
        bug = self.expected.bugs["cart-dupe-report"]
        self.assertIn("status", bug.unasserted)
        self.assertIn("resolution", bug.unasserted)

    def test_hours_are_asserted_with_the_rows_bugzilla_writes(self) -> None:
        bug = self.expected.bugs["cart-double-charge"]
        self.assertEqual(self._hours(bug), [
            ("estimated_time", "8"), ("remaining_time", "6"),
            ("work_time", "2.5"), ("remaining_time", "3.5")])
        self.assertEqual({c.actor for c in bug.history if c.field in HOURS}, {"developer"})
        self.assertEqual(
            (bug.scalars["estimated_time"], bug.scalars["remaining_time"]), ("8", "3.5"))
        self.assertEqual(bug.unverifiable, ())

    @staticmethod
    def _hours(bug):
        return [(c.field, str(c.value)) for c in bug.history if c.field in HOURS]

    def test_remaining_hours_follow_what_bugzilla_does_to_them(self) -> None:
        # Each result was read back at bzr v0.11.0 on 2026-12-25 (issue #104), except the
        # repeated marking, which was run against Bugzilla's own set_all, and the zero
        # declared on closing, which was not run.
        closed = {"status": "RESOLVED", "resolution": "FIXED"}
        marked = {"duplicate_of": Reference("bug", "cart-empty-crash")}
        for name, updates, rows, final in (
            ("logging more than remains", [{"hours": "7"}], ["0"], "0"),
            ("logging nothing", [{"hours": "0"}], [], "6"),
            ("the value it holds", [{"remaining_hours": "6.00"}], [], "6.00"),
            ("closing with zero declared", [{**closed, "remaining_hours": "0"}], ["0"], "0"),
            ("a value set once closed", [closed, {"remaining_hours": "2"}], ["0", "2"], "2"),
            ("another closed status",
             [closed, {"remaining_hours": "2"}, {"status": "VERIFIED"}], ["0", "2", "0"], "0"),
            ("the same closed status",
             [closed, {"remaining_hours": "2"}, closed], ["0", "2"], "2"),
            ("an open status", [{"status": "IN_PROGRESS"}], [], "6"),
            ("a first duplicate marking", [marked], ["0"], "0"),
            ("a repeated marking", [marked, {"remaining_hours": "5"}, marked],
             ["0", "5"], "5"),
        ):
            with self.subTest(name):
                bug = self._fold_first_create(updates, remaining_hours="6")
                self.assertEqual(
                    [value for field, value in self._hours(bug)
                     if field == "remaining_time"], rows)
                self.assertEqual(bug.scalars["remaining_time"], final)

    def test_a_bug_that_declares_no_hours_asserts_none(self) -> None:
        bug = self._fold_first_create([{"status": "RESOLVED", "resolution": "FIXED"}])
        self.assertEqual(self._hours(bug), [])
        self.assertFalse(HOURS & set(bug.scalars))

    def _fold_first_create(self, updates=(), **created):
        """The smoke scenario's first create, redeclared, then updates to that bug.

        An update holding `hours` is work logged on it instead.
        """
        scenario = load_scenario(str(SMOKE))
        create = next(e for e in scenario.events if e.action == "bug.create")
        update = next(e for e in scenario.events if e.action == "bug.update")
        work = next(e for e in scenario.events if e.action == "bug.worktime")
        postcondition = create.expected_postcondition
        events = [replace(create, expected_postcondition={
            **postcondition, "values": {**postcondition["values"], **created}})]
        for values in updates:
            event = work if "hours" in values else update
            events.append(replace(event, expected_postcondition={
                **event.expected_postcondition, "target": create.creates, "values": values}))
        events.insert(0, next(e for e in scenario.events if e.name == "create-cart-empty-crash"))
        return fold(replace(scenario, events=tuple(events))).bugs[create.creates.name]

    def test_an_estimate_declared_on_create_is_asserted(self) -> None:
        bug = self._fold_first_create(estimated_hours="3.5")
        self.assertEqual(bug.scalars["estimated_time"], "3.5")
        # A new bug's remaining time is its estimate, and a creation writes no history row.
        self.assertEqual(bug.scalars["remaining_time"], "3.5")
        self.assertEqual(bug.history, ())

    def test_custom_fields_declared_on_create_are_asserted_without_history(self) -> None:
        bug = self._fold_first_create(custom_fields=(
            {"field": Reference("custom-field", "risk"), "value": "high"},
            {"field": Reference("custom-field", "subsystem"), "value": ("cart", "payment")}))
        self.assertEqual(bug.custom_fields, {
            "cf_risk": "high", "cf_subsystem": frozenset({"cart", "payment"})})
        self.assertEqual(bug.history, ())

    def test_an_updated_version_is_asserted_with_its_history(self) -> None:
        bug = self._fold_first_create(
            [{"version": Reference("version", "v9")}], version=Reference("version", "v1"))
        self.assertEqual(bug.scalars["version"], "v9")
        self.assertEqual(
            [(c.field, c.value, c.chain) for c in bug.history], [("version", "v9", False)])

    def test_a_cleared_milestone_is_asserted_as_the_default(self) -> None:
        m1 = Reference("milestone", "m1")
        bug = self._fold_first_create([{"milestone": None}], milestone=m1)
        self.assertEqual(bug.scalars["target_milestone"], "---")
        self.assertEqual(
            [(c.field, c.value) for c in bug.history], [("target_milestone", "---")])
        # A bug that never had one already holds the default, so Bugzilla records nothing.
        unset = self._fold_first_create([{"milestone": None}], milestone=None)
        self.assertEqual(unset.scalars["target_milestone"], "---")
        self.assertEqual(unset.history, ())

    def test_one_bug_declares_a_group_so_the_live_tier_asserts_it(self) -> None:
        # make smoke compares it against a live reply (issue #42).
        restricted = [
            alias for alias, bug in self.expected.bugs.items() if "groups" in bug.names]
        self.assertEqual(restricted, ["pay-refund-rounding"])
        bug = self.expected.bugs["pay-refund-rounding"]
        self.assertEqual(bug.names["groups"], frozenset({"restricted"}))
        self.assertEqual(bug.unverifiable, ())

    def test_custom_fields_carry_their_cf_names(self) -> None:
        bug = self.expected.bugs["cart-double-charge"]
        self.assertEqual(bug.custom_fields["cf_risk"], "high")
        self.assertEqual(bug.custom_fields["cf_subsystem"], frozenset({"cart", "payment"}))
        self.assertEqual(bug.custom_fields["cf_tracker"], "OPS-1042")
        self.assertEqual(
            self.expected.custom_field_keys, ("cf_risk", "cf_subsystem", "cf_tracker"))

    def test_comments_carry_author_privacy_and_marker_order(self) -> None:
        bug = self.expected.bugs["cart-double-charge"]
        self.assertIsNone(bug.comments[0].marker)
        self.assertEqual(bug.comments[0].author, "reporter")
        markers = [c.marker for c in bug.comments[1:]]
        self.assertEqual(markers, [
            "bzr-live:smoke:comment-triage-double-charge",
            "bzr-live:smoke:worktime-double-charge"])

    def test_private_comment_is_marked_private(self) -> None:
        bug = self.expected.bugs["pay-token-leak"]
        private = [c for c in bug.comments if c.private]
        self.assertEqual(len(private), 1)
        self.assertEqual(private[0].author, "admin-ops")

    def test_attachment_folds_its_obsolescence_and_checksum(self) -> None:
        bug = self.expected.bugs["cart-double-charge"]
        self.assertEqual(len(bug.attachments), 1)
        attachment = bug.attachments[0]
        self.assertTrue(attachment.obsolete)
        self.assertEqual(
            attachment.sha256,
            "96a330b23f0ebeb73d94721fce926b0b49daacfc448696af2f373afb30b49681")
        self.assertIn("[bzr-live:smoke:attach-triage-notes]", attachment.summary)

    def _refold(self, **values):
        """The smoke fold with one more update of the already-obsolete attachment."""
        scenario = load_scenario(str(SMOKE))
        update = next(e for e in scenario.events if e.action == "attachment.update")
        postcondition = update.expected_postcondition
        again = replace(update, expected_postcondition={
            **postcondition, "values": {**postcondition["values"], **values}})
        return fold(replace(scenario, events=(*scenario.events, again))).bugs[
            "cart-double-charge"]

    def _obsolete_changes(self, bug) -> list[str]:
        return [c.value for c in bug.history if c.field == "attachments.isobsolete"]

    def test_an_unchanged_obsolete_claims_no_history(self) -> None:
        self.assertEqual(self._obsolete_changes(self._refold(obsolete=True)), ["1"])

    def test_a_changed_obsolete_claims_one_change(self) -> None:
        self.assertEqual(self._obsolete_changes(self._refold(obsolete=False)), ["1", "0"])

    def test_a_new_description_keeps_the_marker_and_waives_its_history(self) -> None:
        before = self.expected.bugs["cart-double-charge"]
        bug = self._refold(description="Second thoughts")
        self.assertEqual(
            bug.attachments[0].summary,
            "Second thoughts [bzr-live:smoke:attach-triage-notes] "
            f"sha256={bug.attachments[0].sha256}")
        self.assertEqual(bug.history, before.history)
        self.assertEqual(
            {name for name, _ in bug.unverifiable} - {n for n, _ in before.unverifiable},
            {"attachments.description"})

    def test_flag_requestee_is_never_asserted_in_cc(self) -> None:
        # ADR 0008 excludes the entry. CcOrderingTest covers its effect on a later cc delta.
        bug = self.expected.bugs["pay-retry-loop"]
        self.assertNotIn("cc", bug.names)
        self.assertEqual([c for c in bug.history if c.field == "cc"], [])

    def test_flags_fold_with_their_requestee(self) -> None:
        bug = self.expected.bugs["pay-retry-loop"]
        self.assertIn(ExpectedFlag("review", "?", "releaser"), bug.flags)

    def test_a_managed_flag_type_a_bug_never_declares_folds_as_absent(self) -> None:
        review, signoff, needs_info = (
            ExpectedFlag(name, "X", None) for name in ("review", "signoff", "needs-info"))
        self.assertIn(signoff, self.expected.bugs["pay-retry-loop"].flags)
        bug = self.expected.bugs["cart-empty-crash"]
        self.assertEqual(set(bug.flags), {review, signoff, needs_info})
        self.assertEqual(bug.history, ())

    def test_an_attachment_flag_type_is_not_expected_on_a_bug(self) -> None:
        scenario = load_scenario(str(SMOKE))
        resources = tuple(
            replace(r, data={**r.data, "target": "attachment"})
            if (r.kind, r.name) == ("flag-type", "signoff") else r
            for r in scenario.resources)
        events = tuple(e for e in scenario.events if e.name != "flag-signoff-grant")
        bug = fold(replace(scenario, resources=resources, events=events)).bugs[
            "pay-retry-loop"]
        self.assertCountEqual(bug.flags, [
            ExpectedFlag("needs-info", "X", None), ExpectedFlag("review", "?", "releaser")])

    def test_reader_roles_come_from_declared_groups(self) -> None:
        self.assertEqual(self.expected.insider, "admin-ops")
        self.assertIsNotNone(self.expected.outsider)
        self.assertNotEqual(self.expected.outsider, "admin-ops")
        self.assertEqual(INSIDER_GROUP, "admin")


class CcOrderingTest(unittest.TestCase):
    """The fold rules scenarios/smoke/ does not exercise.

    No smoke bug declares `cc` after a requestee flag, so the ordering rule -- a later
    declaration replaces the running set and drops the requestee, matching the
    `--cc-remove` the replay engine would compute -- is pinned on a fixture written for
    it rather than left until a scenario happens to hit it. The same fixture declares
    `groups` at create time and never updates it, which is the arm the other two cannot
    cover: `verify-groups-update`'s create-time set exists only to be replaced by the
    update it is written for, and `scenarios/smoke/` declares its one restriction on
    `bug.update` (issue #42).
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.scenario = load_scenario(str(ROOT / "tests" / "fixtures" / "verify-cc-order"))
        cls.expected = fold(cls.scenario)

    def _cc_after(self, last_event: str) -> frozenset[str]:
        """The asserted CC members once the events up to and including `last_event` ran."""
        names = [event.name for event in self.scenario.events]
        events = self.scenario.events[:names.index(last_event) + 1]
        return fold(replace(self.scenario, events=events)).bugs["ordered"].names["cc"]

    def test_a_flag_leaves_the_declared_cc_members_asserted(self) -> None:
        self.assertEqual(self._cc_after("request-review"), {"developer@example.test"})

    def test_a_requestee_declared_in_cc_is_asserted(self) -> None:
        self.assertEqual(
            self._cc_after("replace-cc"), {"triager@example.test", "releaser@example.test"})
        # The other order: the last declaration names releaser, then a request does.
        request = next(e for e in self.scenario.events if e.name == "request-review")
        request = replace(request, expected_postcondition={
            **request.expected_postcondition,
            "values": {**request.expected_postcondition["values"],
                       "requestee": Reference("actor", "releaser")}})
        bug = fold(replace(
            self.scenario, events=(*self.scenario.events, request))).bugs["ordered"]
        self.assertIn(ExpectedFlag("review", "?", "releaser"), bug.flags)
        self.assertEqual(
            bug.names["cc"], {"triager@example.test", "releaser@example.test"})

    def test_a_later_cc_declaration_does_not_add_the_requestee_again(self) -> None:
        # Event replace-cc names triager, whom the review request already put on the list.
        changes = [c.value for c in self.expected.bugs["ordered"].history if c.field == "cc"]
        self.assertEqual(changes, [
            {"releaser@example.test"},
            {"developer@example.test"},
            {"triager@example.test", "releaser@example.test"}])

    def test_a_later_cc_declaration_drops_the_requestee(self) -> None:
        bug = self.expected.bugs["ordered"]
        self.assertNotIn("developer@example.test", bug.names["cc"])
        self.assertEqual(
            bug.names["cc"],
            frozenset({"triager@example.test", "releaser@example.test"}))

    def test_a_multi_member_addition_is_one_expected_change(self) -> None:
        bug = self.expected.bugs["ordered"]
        multi = [c for c in bug.history
                 if c.field == "cc" and isinstance(c.value, frozenset)
                 and len(c.value) == 2]
        self.assertEqual(len(multi), 1)

    def test_created_groups_are_folded_as_an_asserted_field(self) -> None:
        # A create-time groups set that no later event updates, folded as asserted rather
        # than waived -- bzr a7f6ab70 exposes the field in bug view. The update path is
        # covered by tests/fixtures/verify-groups-update, which needs its own fixture: an
        # update here would replace this set and destroy the create-only case.
        bug = self.expected.bugs["ordered"]
        self.assertEqual(bug.names["groups"], frozenset({"restricted"}))
        self.assertNotIn("groups", {name for name, _ in bug.unverifiable})


class GroupsUpdateFoldTest(unittest.TestCase):
    """A declared `groups` set on bug.update reaches expected state (issue #27).

    Regression guard for a silent coupling: `_update_other` ignored every key outside
    {duplicate_of, estimated_hours, remaining_hours}, which was safe only while
    actions._UPDATE_UNSUPPORTED refused `groups` before any mutation. With that refusal
    gone, a fold that drops the update would leave the verifier asserting the *created*
    set against a server holding the updated one -- confirming a bug it never checked.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.expected = fold(load_scenario(str(GROUPS_UPDATE)))

    def test_a_declared_groups_update_replaces_the_folded_set(self) -> None:
        # Asserts the VALUE, not the key's presence: a fold that dropped the update
        # leaves names["groups"] holding {restricted}, which a presence-only test passes.
        bug = self.expected.bugs["guarded"]
        self.assertEqual(
            bug.names["groups"], frozenset({"restricted", "escalated"}))

    def test_the_added_member_reaches_history_as_one_change(self) -> None:
        bug = self.expected.bugs["guarded"]
        added = [c for c in bug.history if c.field == "groups"]
        self.assertEqual(len(added), 1)
        self.assertEqual(added[0].actor, "developer")
        self.assertEqual(added[0].value, frozenset({"escalated"}))
        self.assertFalse(added[0].chain)


class NetChangeHistoryTest(unittest.TestCase):
    """The history of a second multi-select write and of a cleared flag (issue #79).

    Bugzilla records only what a write changes. Every expected value here was read back from
    a live replay at bzr v0.11.0.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.scenario = load_scenario(str(SMOKE))

    def _fold_after(self, template: str, *writes: dict):
        """The template event's bug once `writes` replay after the smoke scenario."""
        event = next(e for e in self.scenario.events if e.name == template)
        post = event.expected_postcondition
        extra = tuple(
            replace(event, expected_postcondition={
                **post, "values": {**post["values"], **values}})
            for values in writes)
        return fold(replace(self.scenario, events=self.scenario.events + extra)).bugs[
            post["target"].name]

    def _select(self, *writes: tuple[str, ...]):
        """pay-token-leak, which holds no subsystem until `writes` set it."""
        subsystem = next(
            item["field"]
            for e in self.scenario.events if e.name == "custom-double-charge"
            for item in e.expected_postcondition["values"]["values"]
            if item["field"].name == "subsystem")
        bug = self._fold_after("custom-token-leak", *(
            {"values": ({"field": subsystem, "value": value},)} for value in writes))
        return bug.custom_fields["cf_subsystem"], [
            c.value for c in bug.history if c.field == "cf_subsystem"]

    def _flag(self, *writes: dict):
        """pay-decline-copy, where the smoke scenario leaves `signoff+`."""
        bug = self._fold_after("flag-signoff-grant", *writes)
        return tuple(flag for flag in bug.flags if flag.name == "signoff"), [
            c.value for c in bug.history if c.field == "flagtypes.name"]

    def test_a_multi_select_write_claims_added_members_in_declared_order(self) -> None:
        held, history = self._select(("cart",), ("payment", "cart", "dunning"))
        self.assertEqual(held, frozenset({"cart", "dunning", "payment"}))
        self.assertEqual(history, ["cart", "payment, dunning"])

    def test_a_replaced_member_claims_only_its_replacement(self) -> None:
        _, history = self._select(("cart", "payment"), ("invoicing", "cart"))
        self.assertEqual(history, ["cart, payment", "invoicing"])

    def test_a_multi_select_write_that_only_removes_claims_an_empty_value(self) -> None:
        held, history = self._select(("cart", "payment"), ("payment",), ())
        self.assertEqual(held, frozenset())
        self.assertEqual(history, ["cart, payment", "", ""])

    def test_an_unchanged_multi_select_claims_no_history(self) -> None:
        _, history = self._select((), ("cart", "payment"), ("payment", "cart"))
        self.assertEqual(history, ["cart, payment"])

    def test_a_cleared_flag_claims_an_empty_value(self) -> None:
        flags, history = self._flag({"status": "X"})
        self.assertEqual(flags, (ExpectedFlag("signoff", "X", None),))
        self.assertEqual(history, ["signoff+", ""])

    def test_clearing_an_absent_flag_claims_no_history(self) -> None:
        flags, history = self._flag({"status": "X"}, {"status": "X"})
        self.assertEqual(flags, (ExpectedFlag("signoff", "X", None),))
        self.assertEqual(history, ["signoff+", ""])

    def test_a_later_set_replaces_a_clear(self) -> None:
        flags, history = self._flag({"status": "X"}, {"status": "-"})
        self.assertEqual(flags, (ExpectedFlag("signoff", "-", None),))
        self.assertEqual(history, ["signoff+", "", "signoff-"])

    def test_repeating_a_held_flag_claims_no_history(self) -> None:
        flags, history = self._flag({"status": "+"})
        self.assertEqual(flags, (ExpectedFlag("signoff", "+", None),))
        self.assertEqual(history, ["signoff+"])

    def test_a_changed_requestee_claims_a_change(self) -> None:
        first, second = Reference("actor", "releaser"), Reference("actor", "triager")
        _, history = self._flag(
            {"status": "?", "requestee": first}, {"status": "?", "requestee": first},
            {"status": "?", "requestee": second})
        self.assertEqual(history, [
            "signoff+", "signoff?(releaser@example.test)", "signoff?(triager@example.test)"])

    def test_a_flag_change_names_the_text_it_replaced(self) -> None:
        bug = self._fold_after("flag-signoff-grant", {"status": "-"}, {"status": "X"})
        self.assertEqual(
            [c.removed for c in bug.history if c.field == "flagtypes.name"],
            ["", "signoff+", "signoff-"])

    def test_clearing_one_flag_type_leaves_the_others(self) -> None:
        review = next(
            e.expected_postcondition["values"]["flag_type"]
            for e in self.scenario.events if e.name == "flag-review-request")
        bug = self._fold_after(
            "flag-signoff-grant", {"flag_type": review}, {"flag_type": review, "status": "X"})
        self.assertEqual(
            sorted((flag.name, flag.status) for flag in bug.flags),
            [("needs-info", "X"), ("review", "X"), ("signoff", "+")])
        self.assertEqual(
            [c.value for c in bug.history if c.field == "flagtypes.name"],
            ["signoff+", "review+", ""])


class ClosedStatusFoldTest(unittest.TestCase):
    """What a later status or resolution does to a resolution or a duplicate (issue #111).

    The rules are set_bug_status, set_resolution and set_dup_id in Bugzilla/Bug.pm at 644c66f4.
    """

    BUG = Reference("bug", "cart-empty-crash")
    DUPLICATE = {"duplicate_of": Reference("bug", "cart-double-charge")}
    FIXED = {"status": "RESOLVED", "resolution": "FIXED"}
    REOPENED = {"status": "CONFIRMED"}
    VERIFIED = {"status": "VERIFIED"}

    @classmethod
    def setUpClass(cls) -> None:
        cls.scenario = load_scenario(str(SMOKE))

    def _state(self, *writes: dict):
        """The duplicate target, and the status and resolution verify asserts."""
        event = next(e for e in self.scenario.events if e.name == "mark-duplicate")
        events = tuple(replace(event, expected_postcondition={
            **event.expected_postcondition, "target": self.BUG, "values": values})
            for values in writes)
        bug = fold(replace(
            self.scenario, events=self.scenario.events + events)).bugs[self.BUG.name]
        return (bug.duplicate_of, *(
            None if key in bug.unasserted else bug.scalars.get(key)
            for key in ("status", "resolution")))

    def test_leaving_the_duplicate_state_clears_the_target(self) -> None:
        target = self.DUPLICATE["duplicate_of"].name
        cases = {
            "reopened": ([self.DUPLICATE, self.REOPENED], (None, "CONFIRMED", None)),
            "resolved again": ([self.DUPLICATE, self.REOPENED, self.FIXED],
                               (None, "RESOLVED", "FIXED")),
            "marked again": ([self.DUPLICATE, self.REOPENED, self.DUPLICATE],
                             (target, None, None)),
            "given another resolution": ([self.DUPLICATE, self.FIXED],
                                         (None, "RESOLVED", "FIXED")),
            "given only another resolution": ([self.DUPLICATE, {"resolution": "INVALID"}],
                                              (None, None, "INVALID")),
        }
        for name, (writes, state) in cases.items():
            with self.subTest(name):
                self.assertEqual(self._state(*writes), state)

    def test_a_verified_duplicate_keeps_its_target(self) -> None:
        target = self.DUPLICATE["duplicate_of"].name
        for earlier in ([], [self.FIXED]):
            with self.subTest(earlier=earlier):
                self.assertEqual(
                    self._state(*earlier, self.DUPLICATE, self.VERIFIED),
                    (target, "VERIFIED", None))
        self.assertEqual(
            self._state(self.DUPLICATE, {**self.VERIFIED, "resolution": "DUPLICATE"}),
            (target, "VERIFIED", "DUPLICATE"))

    def test_only_an_open_status_drops_the_resolution(self) -> None:
        self.assertEqual(
            self._state(self.FIXED, self.VERIFIED), (None, "VERIFIED", "FIXED"))
        self.assertEqual(
            self._state(self.FIXED, self.VERIFIED, self.REOPENED), (None, "CONFIRMED", None))


class UnchangedWriteTest(unittest.TestCase):
    """A write that repeats the held value expects no history record (issue #112).

    The rules were checked by a live replay at bzr v0.11.0 against Bugzilla 644c66f4.
    """

    # The smoke scenario creates it in component cart, whose default assignee is triager, and
    # never updates it.
    BUG = Reference("bug", "cart-empty-crash")
    DUPLICATE = {"duplicate_of": Reference("bug", "cart-double-charge")}
    FIXED = {"status": "RESOLVED", "resolution": "FIXED"}

    @classmethod
    def setUpClass(cls) -> None:
        cls.scenario = load_scenario(str(SMOKE))

    def _bug(self, template: str, target: str, *writes: dict, scenario=None):
        scenario = scenario or self.scenario
        event = next(e for e in scenario.events if e.name == template)
        extra = tuple(replace(event, expected_postcondition={
            **event.expected_postcondition, "target": Reference("bug", target),
            "values": values}) for values in writes)
        return fold(replace(scenario, events=scenario.events + extra)).bugs[target]

    def _changes(self, *args, **kwargs):
        return [(change.field, change.value) for change in self._bug(*args, **kwargs).history]

    def _updates(self, *writes: dict, scenario=None):
        return self._changes("mark-duplicate", self.BUG.name, *writes, scenario=scenario)

    def test_a_repeated_scalar_claims_only_its_first_write(self) -> None:
        milestone = Reference("milestone", "checkout-m1")
        for key, history_field, value in (
            ("summary", "summary", "New words"), ("status", "status", "IN_PROGRESS"),
            ("milestone", "target_milestone", milestone),
        ):
            with self.subTest(key):
                self.assertEqual(
                    self._updates({key: value}, {key: value}),
                    [(history_field, getattr(value, "name", value))])

    def test_a_value_the_bug_was_created_with_claims_nothing(self) -> None:
        self.assertEqual(self._updates(
            {"summary": "Empty cart page returns a server error"},
            {"status": "CONFIRMED"}, {"assignee": Reference("actor", "triager")},
            {"assignee": None}), [])

    def test_a_reset_expects_the_default_assignee(self) -> None:
        # Issue #130. reset_assigned_to in Bugzilla/Bug.pm sets the component's default assignee.
        releaser, reset = {"assignee": Reference("actor", "releaser")}, {"assignee": None}
        to_releaser = ("assigned_to", "releaser@example.test")
        to_default = ("assigned_to", "triager@example.test")
        for writes, changes in (
            ([reset], []), ([releaser, reset], [to_releaser, to_default]),
            ([releaser, reset, reset], [to_releaser, to_default]),
            ([reset, releaser], [to_releaser]),
            ([releaser, reset, releaser], [to_releaser, to_default, to_releaser]),
        ):
            with self.subTest(writes=writes):
                bug = self._bug("mark-duplicate", self.BUG.name, *writes)
                self.assertEqual([(c.field, c.value) for c in bug.history], changes)
                self.assertEqual(bug.scalars["assigned_to"], (changes or [to_default])[-1][1])
                self.assertEqual(bug.unverifiable, ())

    def test_a_reset_to_an_undeclared_default_assignee_is_unverifiable(self) -> None:
        scenario = replace(self.scenario, resources=tuple(
            replace(item, data={**item.data, "default_assignee": None})
            if item.kind == "component" else item for item in self.scenario.resources))
        triager, reset = {"assignee": Reference("actor", "triager")}, {"assignee": None}
        change = ("assigned_to", "triager@example.test")
        waiver = (("assigned_to", DEFAULT_ASSIGNEE_UNVERIFIABLE),)
        for writes, changes, final, unverifiable in (
            ([triager], [change], change[1], ()), ([reset], [], None, waiver),
            ([triager, reset, reset], [change], None, waiver),
            ([triager, reset, triager], [change, change], change[1], waiver),
        ):
            with self.subTest(writes=writes):
                bug = self._bug("mark-duplicate", self.BUG.name, *writes, scenario=scenario)
                self.assertEqual([(c.field, c.value) for c in bug.history], changes)
                self.assertEqual(bug.scalars.get("assigned_to"), final)
                self.assertEqual(bug.unverifiable, unverifiable)

    def test_a_value_written_back_claims_every_change(self) -> None:
        triager, releaser = (Reference("actor", name) for name in ("triager", "releaser"))
        self.assertEqual(
            self._updates({"assignee": releaser}, {"assignee": triager}),
            [("assigned_to", "releaser@example.test"), ("assigned_to", "triager@example.test")])

    def test_a_resolution_is_claimed_again_after_a_reopen(self) -> None:
        self.assertEqual(
            self._updates(self.FIXED, self.FIXED, {"status": "CONFIRMED"}, self.FIXED),
            [("status", "RESOLVED"), ("resolution", "FIXED"), ("status", "CONFIRMED"),
             ("status", "RESOLVED"), ("resolution", "FIXED")])

    def test_a_duplicate_marking_holds_resolved_and_duplicate(self) -> None:
        verified = {"status": "VERIFIED"}
        elsewhere = {"duplicate_of": Reference("bug", "cart-slow-render")}
        cases = {
            "another resolution": ([self.DUPLICATE, self.FIXED], [("resolution", "FIXED")]),
            "over an earlier one": (
                [self.FIXED, self.DUPLICATE, self.FIXED],
                [("status", "RESOLVED"), ("resolution", "FIXED"), ("resolution", "FIXED")]),
            "marking a verified one again": (
                [self.DUPLICATE, verified, elsewhere, verified], [("status", "VERIFIED")]),
        }
        for name, (writes, changes) in cases.items():
            with self.subTest(name):
                self.assertEqual(self._updates(*writes), changes)

    def test_a_repeated_single_value_custom_field_claims_only_its_first_write(self) -> None:
        def write(name, value):
            return {"values": ({"field": Reference("custom-field", name), "value": value},)}
        changes = self._changes(
            "custom-token-leak", self.BUG.name, write("tracker", ""),
            write("risk", "high"), write("risk", "high"),
            write("tracker", "T-1"), write("tracker", "T-1"), write("tracker", ""))
        self.assertEqual(
            changes, [("cf_risk", "high"), ("cf_tracker", "T-1"), ("cf_tracker", "")])


class ImpliedCcFoldTest(unittest.TestCase):
    """What a duplicate marking does to a later CC declaration on its target (issue #110).

    The rules are _check_dup_id, set_dup_id and add_cc in Bugzilla/Bug.pm at 644c66f4. The
    target, cart-double-charge, is filed by reporter and ends the smoke scenario in no group
    with reporter and triager on its CC list.
    """

    TARGET = Reference("bug", "cart-double-charge")
    OTHER = Reference("bug", "cart-empty-crash")
    DUPLICATE = Reference("bug", "pay-decline-copy")
    RESTRICT = (TARGET, {"groups": (Reference("group", "restricted"),)})
    MARK = (DUPLICATE, {"duplicate_of": TARGET})

    @classmethod
    def setUpClass(cls) -> None:
        cls.scenario = load_scenario(str(SMOKE))

    @staticmethod
    def _cc(*actors: str):
        return (ImpliedCcFoldTest.TARGET,
                {"cc": tuple(Reference("actor", actor) for actor in actors)})

    def _fold(self, *writes, filed_by: str = "developer"):
        """The target after `writes`, the added members of each cc change, and any waiver."""
        update = next(e for e in self.scenario.events if e.name == "mark-duplicate")
        events = tuple(
            replace(e, actor=Reference("actor", filed_by))
            if e.creates == self.DUPLICATE else e for e in self.scenario.events)
        events += tuple(replace(update, expected_postcondition={
            **update.expected_postcondition, "target": target, "values": values})
            for target, values in writes)
        bug = fold(replace(self.scenario, events=events)).bugs[self.TARGET.name]
        changes = [{email.split("@")[0] for email in c.value}
                   for c in bug.history if c.field == "cc"]
        return bug, changes, "cc" in {name for name, _ in bug.unverifiable}

    def _changes(self, *writes, **kwargs):
        # The empty declaration first leaves only what the marking implies.
        before = len(self._fold(self._cc())[1])
        _, changes, waived = self._fold(self._cc(), *writes, **kwargs)
        self.assertFalse(waived)
        return changes[before:]

    def test_the_reporter_is_not_expected_as_a_later_addition(self) -> None:
        self.assertEqual(
            self._changes(self.MARK, self._cc("developer", "releaser")), [{"releaser"}])
        self.assertEqual(self._changes(self.MARK, self._cc("developer")), [])
        self.assertEqual(self._changes(self.MARK, self._cc("releaser")), [{"releaser"}])

    def test_a_declaration_without_the_reporter_removes_them(self) -> None:
        self.assertEqual(
            self._changes(self.MARK, self._cc("releaser"), self._cc("developer")),
            [{"releaser"}, {"developer"}])

    def test_the_implied_entry_is_never_asserted(self) -> None:
        before, *_ = self._fold()
        bug, changes, waived = self._fold(self.MARK)
        self.assertEqual(bug.names["cc"], before.names["cc"])
        self.assertEqual(bug.history, before.history)
        self.assertFalse(waived)

    def test_a_reporter_who_filed_the_target_is_not_added(self) -> None:
        self.assertEqual(
            self._changes(self.MARK, self._cc("reporter"), filed_by="reporter"),
            [{"reporter"}])

    def test_only_a_new_marking_adds_the_reporter(self) -> None:
        dropped = (self.MARK, self._cc())
        later = self._cc("developer")
        reopened = (self.DUPLICATE, {"status": "CONFIRMED"})
        self.assertEqual(self._changes(*dropped, self.MARK, later), [{"developer"}])
        self.assertEqual(self._changes(*dropped, reopened, self.MARK, later), [])

    def test_the_old_target_keeps_the_reporter_of_a_redirected_duplicate(self) -> None:
        redirect = (self.DUPLICATE, {"duplicate_of": self.OTHER})
        self.assertEqual(self._changes(self.MARK, redirect, self._cc("developer")), [])

    def test_a_restricted_target_waives_a_change_that_names_the_reporter(self) -> None:
        bug, changes, waived = self._fold(
            self._cc(), self.RESTRICT, self.MARK, self._cc("developer", "releaser"))
        self.assertNotIn({"releaser"}, changes)
        self.assertNotIn({"developer", "releaser"}, changes)
        self.assertTrue(waived)
        self.assertEqual(
            bug.names["cc"], frozenset({"developer@example.test", "releaser@example.test"}))
        # A list without the reporter has the same record either way.
        self.assertEqual(
            self._changes(self.RESTRICT, self.MARK, self._cc("releaser")), [{"releaser"}])

    def test_restricting_the_target_later_changes_nothing(self) -> None:
        marked_again = ((self.DUPLICATE, {"status": "CONFIRMED"}), self.MARK)
        for again in ((), marked_again):
            with self.subTest(again=again):
                self.assertEqual(self._changes(
                    self.MARK, self.RESTRICT, *again, self._cc("developer")), [])


class TopologyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.expected = fold(load_scenario(str(SMOKE)))
        cls.edges = link_edges(cls.expected.bugs)

    def test_direct_edges_carry_relation_and_direction(self) -> None:
        self.assertIn(
            ("inv-tax-mismatch", "depends_on", "out"), self.edges["cart-double-charge"])
        self.assertIn(
            ("cart-double-charge", "blocks", "in"), self.edges["inv-tax-mismatch"])
        self.assertIn(
            ("cart-double-charge", "dupe_of", "out"), self.edges["cart-dupe-report"])

    def test_chain_is_three_deep_across_products(self) -> None:
        hops = reachable(self.edges, "cart-double-charge")
        self.assertEqual(hops["inv-tax-mismatch"], 1)
        self.assertEqual(hops["dun-retry-storm"], 2)
        self.assertEqual(hops["inv-duplicate-line"], 2)

    def test_diamond_sink_is_two_hops_from_the_apex(self) -> None:
        hops = reachable(self.edges, "pay-token-leak")
        self.assertEqual(hops["pay-retry-loop"], 1)
        self.assertEqual(hops["inv-currency-drift"], 1)
        self.assertEqual(hops["dun-wrong-locale"], 2)

    def test_dupe_target_does_not_reach_back_to_its_duplicate(self) -> None:
        self.assertNotIn(
            "cart-dupe-report", reachable(self.edges, "cart-double-charge"))
        self.assertEqual(
            reachable(self.edges, "cart-dupe-report")["cart-double-charge"], 1)


if __name__ == "__main__":
    unittest.main()
