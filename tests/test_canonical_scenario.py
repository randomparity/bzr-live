"""Offline proof of the generated canonical scenario (issue #69, ADR 0016).

The loader and the shared guards prove the scenario is well formed; the classes below prove
its size and content, the authoring rules replay and verify depend on, and that the
committed files are what `scripts/generate-canonical-scenario` writes. The live proof is
operator-run and not part of this suite.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from bzr_live.replay.actions import HANDLERS
from bzr_live.scenario import load_scenario
from bzr_live.verify.expected import INSIDER_GROUP, _apply, _freeze, fold, link_edges
from bzr_live.verify.runner import check_link_bound

from tests.scenario_guards import ScenarioGuards, blocks_graph

ROOT = Path(__file__).resolve().parent.parent
CANONICAL = ROOT / "scenarios" / "canonical"
GENERATOR = ROOT / "scripts" / "generate-canonical-scenario"
RUNBOOK = ROOT / "docs" / "demo-runbook.md"
STOPS = (
    "intake-closed",
    "active-triage-closed",
    "release-blocker-analysis-closed",
    "post-release-cleanup-closed",
)
# A new bug is CONFIRMED on this fixture; the moves are Bugzilla's stock workflow.
WORKFLOW = {
    "CONFIRMED": {"IN_PROGRESS", "RESOLVED"},
    "IN_PROGRESS": {"CONFIRMED", "RESOLVED"},
    "RESOLVED": {"CONFIRMED", "VERIFIED"},
    "VERIFIED": {"CONFIRMED"},
}
SCALARS = {"summary": "summary", "status": "status", "resolution": "resolution",
           "assignee": "assigned_to", "milestone": "target_milestone",
           "estimated_hours": "estimated_time"}


def longest_chain(edges):
    """The longest path, as a list of aliases, in an acyclic `blocks` graph."""
    after = {}
    for source, target in edges:
        after.setdefault(source, []).append(target)
    memo = {}

    def walk(node, seen):
        if node in seen:
            raise AssertionError(f"dependency cycle through {node!r}")
        if node not in memo:
            tails = [walk(child, seen | {node}) for child in after.get(node, [])]
            memo[node] = [node, *max(tails, key=len, default=[])]
        return memo[node]

    return max((walk(node, frozenset()) for node in after), key=len, default=[])


class CanonicalScenarioTest(ScenarioGuards, unittest.TestCase):
    SCENARIO = CANONICAL

    def events(self, action):
        return [event for event in self.scenario.events if event.action == action]

    def updates(self, key):
        return [event for event in self.events("bug.update")
                if key in event.expected_postcondition["values"]]

    def test_minimum_counts(self):
        kinds = Counter(resource.kind for resource in self.scenario.resources)
        self.assertGreaterEqual(kinds["product"], 6)
        self.assertGreaterEqual(kinds["component"], 24)
        self.assertGreaterEqual(kinds["actor"], 30)
        self.assertGreaterEqual(len(self.creates), 300)
        self.assertGreaterEqual(len(self.scenario.events), 1200)
        self.assertLess(len(self.scenario.events), 1400, "the live run budget")

    def test_every_action_and_content_kind_is_present(self):
        self.assertEqual({e.action for e in self.scenario.events}, set(HANDLERS))
        for key in ("status", "assignee", "cc", "keywords", "milestone", "duplicate_of",
                    "groups", "depends_on", "blocks", "summary", "estimated_hours"):
            self.assertTrue(self.updates(key), f"no update declares {key!r}")
        reopened = [e for e in self.updates("status")
                    if e.expected_postcondition["values"]["status"] == "CONFIRMED"]
        self.assertGreaterEqual(len(reopened), 5)
        self.assertGreaterEqual(len(self.updates("duplicate_of")), 10)
        self.assertGreaterEqual(len(self._restricted_bugs()), 5)
        self.assertTrue(any(e.expected_postcondition["values"]["private"]
                            for e in self.events("bug.comment")))
        self.assertTrue(any(e.expected_postcondition["values"]["obsolete"]
                            for e in self.events("attachment.update")))

    def test_custom_fields_of_all_three_types_are_written(self):
        type_of = {r.name: r.data["field_type"] for r in self.scenario.resources
                   if r.kind == "custom-field"}
        written = {type_of[a["field"].name]
                   for e in self.events("bug.custom-field-set")
                   for a in e.expected_postcondition["values"]["values"]}
        self.assertEqual(written, {"text", "single-select", "multi-select"})

    def test_dependency_chains_and_diamonds_cross_products(self):
        edges = blocks_graph(self.scenario)
        chain = longest_chain(edges)
        self.assertGreaterEqual(len(chain), 4)
        self.assertGreaterEqual(len({self.product_of[alias] for alias in chain}), 3)
        after = {}
        for source, target in edges:
            after.setdefault(source, set()).add(target)
        diamonds = [
            (apex, left, right, sink)
            for apex, children in after.items()
            for left in children for right in children if left < right
            for sink in after.get(left, set()) & after.get(right, set())
        ]
        self.assertTrue(any(
            len({self.product_of[alias] for alias in diamond}) > 1 for diamond in diamonds))

    def test_every_event_is_replayable_and_walkable(self):
        """The preconditions replay and verify check before touching the server."""
        for event in self.scenario.events:
            HANDLERS[event.action].check_supported(event)
        check_link_bound(fold(self.scenario))

    def test_stopping_points_are_in_order_and_leave_their_state(self):
        names = [event.name for event in self.scenario.events]
        positions = [names.index(stop) for stop in STOPS]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(positions[-1], len(names) - 1)
        intake, triage, analysis, cleanup = (self._state(at) for at in positions)

        self.assertNotIn(
            "bug.update", {e.action for e in self.scenario.events[:positions[0]]})
        self.assertFalse(any("resolution" in b.scalars or b.edges for b in intake.values()))
        self.assertGreater(
            sum(b.scalars.get("status") == "IN_PROGRESS" for b in triage.values()), 10)
        self.assertGreater(sum(b.duplicate_of is not None for b in triage.values()), 10)
        self.assertFalse(any(b.edges for b in triage.values()))
        blockers = [b for b in analysis.values()
                    if "release-blocker" in b.names.get("keywords", ())]
        self.assertGreater(len(blockers), 10)
        self.assertTrue(any(b.edges for b in analysis.values()))
        self.assertGreater(
            sum(b.scalars.get("status") == "VERIFIED" for b in cleanup.values()), 40)
        self.assertGreater(
            sum(b.scalars.get("target_milestone", "").endswith("m-4-1")
                for b in cleanup.values()), 10)
        done = {"RESOLVED", "VERIFIED"}
        for alias, bug in cleanup.items():
            if bug.scalars.get("status") in done or bug.duplicate_of is not None:
                continue
            self.assertFalse(bug.scalars.get("target_milestone", "").endswith("m-4-0"), alias)
            self.assertNotIn("release-blocker", bug.names.get("keywords", ()), alias)

    def _state(self, last):
        return fold(_Prefix(self.scenario, last + 1)).bugs

    def test_every_declared_change_moves_state(self):
        """No update or flag write repeats a value that earlier events left on its target.

        Verify accepts such a write and expects no history for it, so this rule is the
        scenario's own. A first write that repeats a Bugzilla default is not caught. Some
        checks are stricter: flag clears and attachment description updates are barred.
        """
        for event, before, values in self._walk():
            if event.action == "bug.update":
                for key, value in values.items():
                    self.assertTrue(
                        self._changes(before, key, value),
                        f"{event.name!r} declares {key!r} unchanged")
            elif event.action == "bug.flag":
                self.assertNotEqual(values["status"], "X", event.name)
                self.assertNotIn(
                    (values["flag_type"].name, values["status"]),
                    {(f.name, f.status) for f in before.flags}, event.name)
            elif event.action == "attachment.update":
                self.assertNotIn("description", values, event.name)
                current = {a.alias: a.obsolete for a in before.attachments}
                self.assertNotEqual(
                    current[values["attachment"].name], values["obsolete"], event.name)

    def test_status_moves_follow_the_workflow(self):
        for event, before, values in self._walk():
            if event.action != "bug.update":
                continue
            if before.duplicate_of is not None:
                self.assertNotIn("status", values, f"{event.name!r} revives a duplicate")
            status = values.get("status")
            if status is not None:
                current = before.scalars.get("status", "CONFIRMED")
                self.assertIn(status, WORKFLOW[current], event.name)
            self.assertEqual("resolution" in values, status == "RESOLVED", event.name)

    def test_blockers_are_linked_and_marked_before_they_are_fixed(self):
        for event, before, values in self._walk():
            if event.name.startswith(("link-", "mark-blocker-")):
                self.assertNotIn(
                    before.scalars.get("status"), {"RESOLVED", "VERIFIED"}, event.name)

    def test_fixes_follow_the_dependency_order_and_are_checked_by_others(self):
        resolved, resolver = {}, {}
        for index, (event, _, values) in enumerate(self._walk()):
            if event.action == "bug.flag" and values["requestee"] is not None:
                self.assertNotEqual(values["requestee"].name, event.actor.name, event.name)
            if event.action != "bug.update" or "status" not in values:
                continue
            alias = event.expected_postcondition["target"].name
            if values["status"] == "RESOLVED":
                resolved.setdefault(alias, index)
                resolver[alias] = event.actor.name
            elif values["status"] == "VERIFIED":
                self.assertNotEqual(resolver[alias], event.actor.name, event.name)
        for blocker, blocked in blocks_graph(self.scenario):
            if blocked in resolved:
                self.assertLess(resolved[blocker], resolved[blocked], f"{blocker} -> {blocked}")

    def test_custom_field_values_survive_the_history_comparison(self):
        """No custom-field write repeats the value the scenario last declared for that field.

        Verify accepts such a write and expects no history for it, so this rule is the
        scenario's own. So is the single, sorted write of each multi-select.
        """
        written = set()
        for event in self.events("bug.custom-field-set"):
            values = event.expected_postcondition["values"]
            for assignment in values["values"]:
                value = assignment["value"]
                if isinstance(value, tuple):
                    key = (values["bug"].name, assignment["field"].name)
                    self.assertNotIn(key, written, f"{event.name!r} rewrites it")
                    written.add(key)
                    self.assertEqual(list(value), sorted(value), event.name)
        for event, before, values in self._walk():
            if event.action == "bug.custom-field-set":
                for assignment in values["values"]:
                    held = before.custom_fields.get(
                        "cf_" + assignment["field"].name.replace("-", "_"))
                    self.assertNotEqual(held, assignment["value"], event.name)

    def test_cc_never_re_adds_a_duplicate_reporter(self):
        """Bugzilla already put that reporter on the target's CC, so no record follows."""
        filed_by = {e.creates.name: e.actor.name for e in self.creates}
        added_by_server = {}
        for event, before, values in self._walk():
            if event.action != "bug.update":
                continue
            target = event.expected_postcondition["target"].name
            if "duplicate_of" in values:
                added_by_server.setdefault(
                    values["duplicate_of"].name, set()).add(filed_by[target])
            if "cc" in values:
                added = {ref.name for ref in values["cc"]}
                self.assertFalse(added & added_by_server.get(target, set()), event.name)

    def test_private_attachments_come_from_insiders(self):
        private = [e for e in self.events("bug.attach")
                   if e.expected_postcondition["values"]["private"]]
        self.assertTrue(private)
        for event in private:
            self.assertIn(INSIDER_GROUP, self._groups(event.actor.name), event.name)

    def test_restricted_bugs_stay_out_of_the_graph_and_time_tracking(self):
        restricted = self._restricted_bugs()
        edges = link_edges(fold(self.scenario).bugs)
        linked = {alias for alias, found in edges.items() if found}
        linked |= {other for found in edges.values() for other, _, _ in found}
        self.assertFalse(restricted & linked)
        for event in self.scenario.events:
            if self._touched_bug(event) not in restricted:
                continue
            values = event.expected_postcondition["values"]
            self.assertNotEqual(event.action, "bug.worktime", event.name)
            if event.action == "bug.update":
                self.assertFalse(
                    {"estimated_hours", "remaining_hours"} & set(values), event.name)
            if event.action == "bug.flag" and values["requestee"] is not None:
                for group in self._restrictions()[self._touched_bug(event)]:
                    self.assertIn(group, self._groups(values["requestee"].name), event.name)

    @staticmethod
    def _changes(before, key, value):
        if key in SCALARS:
            declared = value.name if key == "milestone" else value
            if key == "assignee":
                declared = f"{value.name}@harborline.test"
            return before.scalars.get(SCALARS[key]) != declared
        if key in ("cc", "keywords", "groups"):
            names = {f"{r.name}@harborline.test" if key == "cc" else r.name for r in value}
            return names != set(before.names.get(key, ()))
        if key in ("depends_on", "blocks"):
            return {r.name for r in value} != set(before.edges.get(key, ()))
        if key == "duplicate_of":
            return before.duplicate_of is None
        return key not in {row for row, _ in before.unverifiable}

    def _walk(self):
        """(event, the touched bug's expected state before it, its declared values)."""
        emails = {name: actor.data["email"] for name, actor in self.actors.items()}
        bugs, attachments = {}, {}
        for event in self.scenario.events:
            values = event.expected_postcondition["values"]
            if event.action != "bug.create":
                yield event, _freeze(bugs[self._touched_bug(event)]), values
            _apply(event, bugs, attachments, emails)


class _Prefix:
    """The scenario cut after its first `length` events, as `fold` reads it."""

    def __init__(self, scenario, length):
        self.resources = scenario.resources
        self.events = scenario.events[:length]


class RunbookTest(unittest.TestCase):
    def test_runbook_boundaries_are_the_scenario_stops_in_order(self):
        text = RUNBOOK.read_text(encoding="utf-8")
        table = text.split("\n## Boundaries\n", 1)[1].split("\n## ", 1)[0]
        named = re.findall(r"^\| [^|`]+ \| `([a-z0-9-]+)` \|", table, re.MULTILINE)
        self.assertEqual(named, list(STOPS))
        self.assertEqual(set(re.findall(r"--through ([a-z0-9-]+)", text)), set(STOPS))
        events = [event.name for event in load_scenario(CANONICAL).events]
        positions = [events.index(name) for name in named]
        self.assertEqual(positions, sorted(positions))


class GeneratorTest(unittest.TestCase):
    def test_regeneration_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as workspace:
            subprocess.run([sys.executable, str(GENERATOR), workspace], check=True)
            self.assertEqual(_files(Path(workspace)), _files(CANONICAL))


def _files(root):
    return {str(path.relative_to(root)): path.read_bytes()
            for path in sorted(root.rglob("*")) if path.is_file()}


if __name__ == "__main__":
    unittest.main()
