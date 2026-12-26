import unittest
from dataclasses import replace
from unittest.mock import Mock, patch

from bzr_live.scenario import CompletedRecord, InvocationMetadata, JournalStore, load_scenario
from bzr_live.verify import VerifyError, canonical
from bzr_live.verify.expected import fold, link_edges, reachable
from bzr_live.verify.runner import split_at
from tests.test_canonical_scenario import CANONICAL, STOPS


class ReleaseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenario = load_scenario(CANONICAL)
        cls.records = {}
        for number, event in enumerate(cls.scenario.events, 501):
            ids = {f"bug:{event.creates.name}": number} if event.action == "bug.create" else {}
            cls.records[event.name] = CompletedRecord(
                cls.scenario.digest, event.name, 1, event.actor, event.action_class,
                event.expected_postcondition, event.reconciliation_marker,
                InvocationMetadata("bzr", "replay", (), ()), {}, 0, ids, "advance")

    def journal(self, stop):
        records = {}
        for name, record in self.records.items():
            records[name] = record
            if name == stop:
                break
        store = Mock(spec=JournalStore)
        store.read.side_effect = records.get
        return store, records

    def test_release(self):
        payments = []
        for stop in STOPS:
            store, records = self.journal(stop)
            ids = canonical.resolve(self.scenario, store, stop)
            self.assertEqual(ids, {
                key.removeprefix("bug:"): value
                for r in records.values() for key, value in r.resolved_ids.items()})
            if stop in STOPS[2:]:
                groups = canonical.PAYMENTS[stop]
                payments.append(tuple({ids[a] for a in group} for group in groups))
        (before, empty), (kept, moved) = payments
        self.assertEqual(tuple(map(len, (before, empty, kept, moved))), (37, 0, 27, 10))
        self.assertEqual(before - kept, moved)
        self.assertEqual(kept | moved, before)

    def state(self, stop):
        prefix, _ = split_at(self.scenario, stop)
        expected = fold(prefix)
        self.assertEqual(expected.insider, "rosa-marin")
        return expected

    def test_intake_report(self):
        report = self.state(STOPS[0]).bugs[canonical.REPORT].scalars
        self.assertEqual(report["summary"],
                         "Product page shows the list price after a sale has started")
        self.assertEqual(report.get("status", "CONFIRMED"), "CONFIRMED")

    def test_triaged_cart(self):
        expected = self.state(STOPS[1])
        cart = expected.bugs[canonical.CART]
        self.assertEqual(cart.scalars["summary"], "Merged guest cart loses quantities at sign-in")
        self.assertEqual(cart.scalars["assigned_to"], expected.actor_emails["priya-raman"])
        self.assertEqual(cart.scalars["status"], "IN_PROGRESS")
        self.assertEqual(cart.scalars["target_milestone"], "store-m-4-0")
        self.assertIn("data-loss", cart.names["keywords"])

    def test_storefront_dependency(self):
        analysis = self.state(STOPS[2]).bugs
        self.assertEqual(reachable(link_edges(analysis), canonical.STOREFRONT)[canonical.EXPORT], 3)
        self.assertEqual(analysis[canonical.EXPORT].scalars["summary"],
                         "Two schedules write to the same filename")

    def test_tracker_signoffs(self):
        cleanup = self.state(STOPS[3]).bugs
        self.assertEqual(len(canonical.TRACKERS), 6)
        self.assertEqual(canonical.TRACKERS, {
            a for a, b in cleanup.items()
            if b.scalars["summary"].startswith("Release 4.0 blockers for ")})
        for alias in canonical.TRACKERS:
            bug = cleanup[alias]
            self.assertIn(("signoff", "+"), [(f.name, f.status) for f in bug.flags])
            changes = [(c.field, c.value) for c in bug.history]
            self.assertLess(changes.index(("flagtypes.name", "signoff+")),
                            changes.index(("resolution", "FIXED")))
            self.assertEqual(bug.scalars["status"], "RESOLVED")
            self.assertEqual(bug.scalars["resolution"], "FIXED")

    def test_substitution(self):
        stop = STOPS[-1]
        kept, moved = canonical.PAYMENTS[stop]
        swap = {min(kept), min(moved)}
        with patch.dict(canonical.PAYMENTS, {stop: (kept ^ swap, moved ^ swap)}):
            with self.assertRaisesRegex(VerifyError, "pay-m-4-0"):
                canonical.resolve(self.scenario, self.journal(stop)[0], stop)

    def test_refusals(self):
        stop = STOPS[0]
        store, _ = self.journal(stop)
        with self.assertRaisesRegex(VerifyError, "reviewed"):
            canonical.resolve(replace(self.scenario, digest="0" * 64), store, stop)
        with self.assertRaisesRegex(VerifyError, "reviewed"):
            canonical.resolve(self.scenario, store, self.scenario.events[0].name)
        with self.assertRaisesRegex(VerifyError, "no completed"):
            canonical.resolve(self.scenario, store, STOPS[1])
        with self.assertRaisesRegex(VerifyError, "after"):
            canonical.resolve(self.scenario, self.journal(STOPS[1])[0], stop)
        prefix, _ = split_at(self.scenario, STOPS[2])
        with self.assertRaisesRegex(VerifyError, "complete canonical"):
            canonical.resolve(prefix, self.journal(STOPS[3])[0], STOPS[2])

    def test_defective_records(self):
        stop = STOPS[0]
        store, records = self.journal(stop)
        first, second = [r for r in records.values() if r.resolved_ids][:2]
        other = next(iter(second.resolved_ids.values()))
        for change, message in (
                ({"scenario_digest": "0" * 64}, "digest"),
                ({"next_safe_action": "stop"}, "resume"),
                ({"resolved_ids": {}}, "missing"),
                ({"resolved_ids": dict.fromkeys(first.resolved_ids, other)}, "repeated")):
            records[first.event] = replace(first, **change)
            with self.subTest(message), self.assertRaisesRegex(VerifyError, message):
                canonical.resolve(self.scenario, store, stop)
