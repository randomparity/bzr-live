"""Offline guards and graph helpers shared by the committed-scenario tests.

Each guard catches, with no server, something a live replay or verify would fail on. A test
class mixes `ScenarioGuards` in and names its scenario directory as `SCENARIO`.
"""

from __future__ import annotations

from bzr_live.replay.actions import ATTACHMENT_SUMMARY_BYTE_LIMIT, render_attachment_summary
from bzr_live.scenario import load_scenario
from bzr_live.verify.expected import INSIDER_GROUP


def blocks_graph(scenario):
    """The graph the scenario leaves behind, over bug aliases, oriented as `blocks`.

    An edge (a, b) means "a blocks b". `depends_on` is the inverse relation, so it
    contributes a reversed edge. Both orientations must land in one graph: the
    diamond's apex edges are declared as `blocks` and its sink edges as
    `depends_on`, so a graph built from either alone contains no path through it.

    Each declaration replaces rather than extends, because that is what replay does:
    `BugUpdateHandler.build` diffs the declared list against the observed one and
    emits `--depends-on-remove` / `--blocks-remove` for the difference
    (`src/bzr_live/replay/actions.py`), so a later `set` naming fewer refs
    deletes edges on the server. Accumulating instead would make the assertions
    below blind to exactly that: a removal would leave the final graph unchanged
    here while shrinking it on the fixture.
    """
    latest: dict[tuple[str, str], tuple] = {}
    for event in scenario.events:
        if event.action not in {"bug.create", "bug.update"}:
            continue
        postcondition = event.expected_postcondition
        target = postcondition["target"]
        if target.kind != "bug":
            continue
        values = postcondition["values"]
        for field in ("blocks", "depends_on"):
            # A create's postcondition carries every field, an update's only the
            # ones its `set` block names, so presence is what marks a declaration.
            if field in values:
                latest[target.name, field] = tuple(values[field] or ())
    edges: set[tuple[str, str]] = set()
    for (name, field), refs in latest.items():
        for ref in refs:
            edges.add((name, ref.name) if field == "blocks" else (ref.name, name))
    return edges


def paths(edges, start, end):
    """Every distinct simple path from start to end. The graph must be acyclic."""
    found = []

    def walk(node, seen):
        if node == end:
            found.append(tuple(seen))
            return
        for source, target in edges:
            if source == node and target not in seen:
                walk(target, (*seen, target))

    walk(start, (start,))
    return found


class ScenarioGuards:
    @classmethod
    def setUpClass(cls):
        cls.scenario = load_scenario(cls.SCENARIO)
        cls.creates = [e for e in cls.scenario.events if e.action == "bug.create"]
        cls.product_of = {
            event.creates.name: event.expected_postcondition["values"]["product"].name
            for event in cls.creates
        }
        cls.actors = {
            resource.name: resource
            for resource in cls.scenario.resources
            if resource.kind == "actor"
        }
        cls.attachment_bugs = {
            event.creates.name: event.expected_postcondition["values"]["bug"].name
            for event in cls.scenario.events if event.action == "bug.attach"
        }

    def _groups(self, actor_name):
        return {ref.name for ref in self.actors[actor_name].data["groups"]}

    def _touched_bug(self, event):
        """The bug alias an event acts on.

        `expected_postcondition["target"]` is the bug for every action but the two
        attachment ones; `bug.attach` names its bug in `values`, and
        `attachment.update` reaches it through the attachment its attach event
        registered.
        """
        target = event.expected_postcondition["target"]
        if target.kind == "bug":
            return target.name
        return self.attachment_bugs[target.name]

    @staticmethod
    def _declared_groups(event):
        """The group set an event declares on its bug, or None where it declares none.

        The two payload forms differ, and collapsing them loses a real declaration. A
        create's postcondition carries every key, so an empty `groups` there cannot be
        told from an omitted one -- and need not be, since both leave the bug
        unrestricted. An update's carries only the keys its `set` block names, and
        `loader._update_set` accepts an empty list, so `{"set": {"groups": []}}` is a
        valid event meaning *remove every group*, which the replay sends as one
        `--groups-remove` per current member. Reading that as a non-declaration would
        leave the guards below asserting a restriction the scenario had just lifted.
        """
        values = event.expected_postcondition["values"]
        if event.action == "bug.create":
            return {ref.name for ref in values["groups"]} or None
        if "groups" not in values:
            return None
        return {ref.name for ref in values["groups"]}

    def _restrictions(self):
        """alias -> the groups the last declaring event leaves the bug in, when any.

        A declaration replaces rather than extends, exactly as `BugUpdateHandler.build`'s
        add/remove delta does on the server, so the last one wins -- including a declared
        empty set, which lifts the restriction and drops the bug from this mapping.
        """
        final: dict[str, set[str]] = {}
        for event in self.scenario.events:
            alias, declared = self._touched_bug(event), self._declared_groups(event)
            if declared is not None:
                final[alias] = declared
        return {alias: groups for alias, groups in final.items() if groups}

    def _restricted_bugs(self):
        """The aliases of every bug left carrying a group by the events that declare one."""
        return set(self._restrictions())

    # --- guards ----------------------------------------------------------------

    def test_private_comment_author_is_an_insider(self):
        """Guard: private comments need the insidergroup, pinned to `admin`."""
        private = [
            event for event in self.scenario.events
            if event.action == "bug.comment"
            and event.expected_postcondition["values"]["private"]
        ]
        self.assertTrue(private, "no private comment declared")
        for event in private:
            self.assertIn(
                "admin", self._groups(event.actor.name),
                f"{event.name!r} posts a private comment as {event.actor.name!r}, "
                "who is not in the insider group")

    def test_group_restricted_bugs_are_only_touched_by_members(self):
        """Guard: only a member restricts a bug to a group, or acts on it afterwards.

        Two ways of restricting a bug reach Bugzilla, and it treats them differently:

        - An update goes through `Bugzilla/Bug.pm::add_group`, which refuses a group
          the acting user is not a member of, outside a product change.
        - A create goes through `_check_groups`, which asks only `group_is_settable`.
          The fixture's control values satisfy that for a non-member (ADR 0013), so
          the server accepts the create and this guard is the stricter of the two.

        Once the bug carries the group, a non-member's later events on it are refused,
        including the `bug view` that `BugUpdateHandler.build` issues to compute its
        delta, unless that actor keeps access another way, as the bug's reporter does.
        The guard makes no such exception. A refusal aborts a replay that has already
        mutated the fixture, and a `bzr` older than v0.10.0 reports a refused group as
        `410 "You must log in"`, which does not name the real cause (finding D11).

        `group_is_settable` also refuses a group that is not mapped to the bug's
        product (ADR 0013). For a group that declares `products`, that is already a
        load-time failure on both paths, in `loader._create_payload` and
        `loader._update_set`. A group that declares none passes the loader, and this
        guard does not check for it.

        `attachment.update` is covered through the attachment its `bug.attach`
        registered.
        """
        restricted: dict[str, set[str]] = {}
        for event in self.scenario.events:
            alias = self._touched_bug(event)
            held = self._groups(event.actor.name)
            for name in sorted(restricted.get(alias, set())):
                self.assertIn(
                    name, held,
                    f"{event.name!r} acts on {alias!r} as {event.actor.name!r}, who "
                    f"is not a member of group {name!r} an earlier event restricted "
                    "the bug to")
            declared = self._declared_groups(event)
            for name in sorted(declared or ()):
                self.assertIn(
                    name, held,
                    f"{event.name!r} restricts {alias!r} to group {name!r} as "
                    f"{event.actor.name!r}, who is not a member of it")
            if declared is not None:
                restricted[alias] = declared      # replaces, per `_restrictions`

    def test_group_restricted_bugs_declare_no_private_comment(self):
        """Guard: the verifier's outsider read cannot open a group-restricted bug.

        `check_visibility` proves a private comment is withheld by re-reading the
        thread as an actor outside the insider group (`verify/runner.py`). That actor
        is outside the restricting group too, so Bugzilla refuses the whole read
        rather than returning a thread with the private comment dropped. The refusal
        raises out of `BzrClient.read` -- api_code 102 at exit 4, which
        `BUG_ABSENT_CODES` deliberately excludes -- before `ServerReader` inspects a
        payload at all. Declaring both on one bug asserts comment privacy through a
        bug the reader may not open, which reads as a fixture fault rather than the
        scenario's own.
        """
        private = {
            event.expected_postcondition["target"].name
            for event in self.scenario.events
            if event.action == "bug.comment"
            and event.expected_postcondition["values"]["private"]
        }
        for alias in sorted(self._restricted_bugs()):
            self.assertNotIn(
                alias, private,
                f"{alias!r} is declared group-restricted and also carries a private "
                "comment, so the outsider visibility read cannot reach it")

    def test_the_verifier_reader_holds_every_restricted_bugs_group(self):
        """Guard: the reader every check reads through must be able to open the bug.

        `Verifier._read_all` reads each bug as `insider or outsider`, and
        `check_reader_keys` proves only that the pick has an API key -- never that it
        can see a restricted bug. Nothing else covers this: the membership guard above
        iterates event *actors*, and the reader is chosen from the resource list by
        `expected._reader`, so it need not act on any event at all. Left unguarded,
        `bug view` on the restricted bug answers api_code 102 and the run aborts in the
        live tier, which is the cost these guards exist to avoid.

        The pick is reproduced here rather than imported because `_reader` returns the
        first matching actor in declaration order, which is the property under test.
        """
        insider = next(
            (name for name in self.actors if INSIDER_GROUP in self._groups(name)), None)
        outsider = next(
            (name for name in self.actors
             if INSIDER_GROUP not in self._groups(name)), None)
        reader = insider or outsider
        self.assertIsNotNone(reader, "the scenario declares no actor to read it back")
        held = self._groups(reader)
        for alias, groups in sorted(self._restrictions().items()):
            for name in sorted(groups):
                self.assertIn(
                    name, held,
                    f"{alias!r} is restricted to group {name!r}, which the verifier's "
                    f"reader {reader!r} does not hold, so every check on that bug "
                    "reads as an actor the server will refuse")

    def test_attachment_summaries_fit(self):
        """Guard: Bugzilla truncates an over-length description instead of refusing."""
        for event in self.scenario.events:
            if event.action != "bug.attach":
                continue
            values = event.expected_postcondition["values"]
            rendered = render_attachment_summary(
                values["description"], event.reconciliation_marker, values["asset_sha256"])
            size = len(rendered.encode("utf-8"))
            self.assertLessEqual(
                size, ATTACHMENT_SUMMARY_BYTE_LIMIT,
                f"{event.name!r} renders a {size}-byte summary")

    def test_creates_declaring_assignee_or_edges_are_privileged(self):
        """Guard: Bugzilla silently discards these from a filer without editbugs.

        `_check_assigned_to` substitutes the component default (Bugzilla/Bug.pm:1449-1454)
        and `_check_dependencies` drops the edges entirely (:1707-1709), both without an
        error, so a mis-filed create makes the scenario stop proving what it declares
        while every other gate stays green.
        """
        for event in self.creates:
            values = event.expected_postcondition["values"]
            privileged_fields = [
                name for name in ("assignee", "depends_on", "blocks") if values.get(name)
            ]
            if not privileged_fields:
                continue
            self.assertIn(
                "editbugs", self._groups(event.actor.name),
                f"{event.name!r} declares {privileged_fields} but is filed by "
                f"{event.actor.name!r}, who lacks editbugs")
