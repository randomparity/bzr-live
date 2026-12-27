import unittest
from pathlib import Path

from bzr_live.scenario import load_scenario
from bzr_live.verify.expected import fold


class TriageTest(unittest.TestCase):
    def test_triage(self):
        scenario = load_scenario(Path(__file__).resolve().parents[1] / "scenarios/triage")
        bugs = fold(scenario).bugs
        self.assertEqual(set(bugs), {"root", "blocker", "clear"})
        self.assertEqual(bugs["root"].edges["depends_on"], {"blocker"})
        self.assertEqual(bugs["blocker"].names["groups"], {"restricted"})
        self.assertFalse(bugs["clear"].edges.get("depends_on"))
        self.assertFalse(bugs["root"].names.get("groups"))
        self.assertFalse(bugs["clear"].names.get("groups"))
        self.assertEqual(bugs["blocker"].creator, "operator")
        self.assertFalse(bugs["blocker"].names.get("cc"))
        resources = {(r.kind, r.name): r.data for r in scenario.resources}
        self.assertEqual(resources["component", "uploads"]["default_assignee"].name, "operator")
        for name in ("member", "nonmember"):
            groups = {ref.name for ref in resources["actor", name]["groups"]}
            self.assertEqual("restricted" in groups, name == "member")
            self.assertNotIn("admin", groups)
        attachment, = bugs["root"].attachments
        self.assertEqual((attachment.alias, attachment.private), ("notes", False))
        self.assertEqual(resources["flag-type", "feedback"]["target"], "attachment")
        flags = []
        for event in scenario.events:
            if event.action == "bug.flag":
                p = event.payload
                flags.append((p["bug"].name, p["flag_type"].name, p["status"],
                              event.actor.name, p["requestee"] and p["requestee"].name))
        self.assertEqual(flags, [
            ("root", "review", "?", "member", "nonmember"),
            ("root", "signoff", "?", "operator", "observer"),
            ("clear", "review", "?", "member", "nonmember"),
            ("clear", "review", "X", "nonmember", None)])

    def test_reader_evidence(self):
        from tests import triage_live
        case = triage_live.TriageLive()
        with self.assertRaises(AssertionError):
            case.check_groups([{"name": "editbugs"}, {"name": None}], "nonmember")
        blocker = dict(id=5, groups=["restricted"], status="CONFIRMED",
                       creator="operator@example.test", assigned_to="operator@example.test",
                       qa_contact=None, cc=[])
        case.check_blocker(blocker, 5)
        for change in (dict(status="RESOLVED"), dict(creator=None), dict(assigned_to=None),
                       dict(cc=["nonmember@example.test"])):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                case.check_blocker(blocker | change, 5)
