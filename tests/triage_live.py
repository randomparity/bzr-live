import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from bzr_live.provision.__main__ import main as provision
from bzr_live.provision.executor import _login_of, _user_rows
from bzr_live.provision.keys import KeyStore
from bzr_live.replay.__main__ import main as replay
from bzr_live.replay.context import ReplayContext
from bzr_live.scenario import JournalStore, Reference, load_scenario
from bzr_live.verify.observed import ServerReader
from bzr_live.verify.runner import resolve_ids


class TriageLive(unittest.TestCase):
    def test_triage(self):
        bzr = os.environ["BZR_LIVE_BZR"]
        port = int(os.environ["BZ_PORT"])
        self.assertTrue(0 < port <= 65535)
        url = f"http://127.0.0.1:{port}/"
        directory = "scenarios/triage"
        scenario = load_scenario(directory)
        subprocess.run(["git", "rev-parse", "HEAD"], check=True)
        subprocess.run([bzr, "--version"], check=True)
        print("triage", scenario.digest, scenario.events[-1].name)
        with tempfile.TemporaryDirectory() as state:
            args = [directory, "--bzr", bzr, "--base-url", url, "--state-root", state]
            self.assertEqual(provision(args), 0)
            self.assertEqual(replay(["replay", *args]), 0)
            self.assertEqual(replay(["verify", "--acceptance", *args]), 0)
            with JournalStore(Path(state) / "journal/triage") as store:
                ids = resolve_ids(scenario, store)
            context = ReplayContext(scenario, KeyStore(state), bzr_path=bzr,
                                    base_url=url, workspace=state)
            self.check_readers(context, ids)
            self.check_attachment(context, ids)

    def check_readers(self, context, ids):
        root, blocker, clear = (ids[f"bug:{name}"] for name in ("root", "blocker", "clear"))
        admin = context.client(Reference("actor", "operator"))
        fields = ("id", "groups", "depends_on", "flags", "status", "creator",
                  "assigned_to", "qa_contact", "cc")
        for name in ("member", "nonmember"):
            actor = Reference("actor", name)
            client = context.client(actor)
            email = context.actor_email(actor)
            self.assertEqual(client.whoami(), email)
            users = admin.read(["user", "search", "--details"], [email])
            user, = [row for row in _user_rows(users) if _login_of(row) == email]
            self.check_groups(user["groups"], name)
            reader = ServerReader(context, actor)
            public = reader.bug(root, fields)
            self.assertEqual((public["id"], public["groups"], public["depends_on"]),
                             (root, [], [blocker]))
            self.assertCountEqual(public["flags"], [
                {"name": "review", "status": "?", "setter": "member@example.test",
                 "requestee": "nonmember@example.test"},
                {"name": "signoff", "status": "?", "setter": "operator@example.test",
                 "requestee": "observer@example.test"}])
            control = reader.bug(clear, fields)
            self.assertEqual((control["id"], control["groups"], control["depends_on"],
                              control["flags"]), (clear, [], [], []))
        hidden = ServerReader(context, Reference("actor", "member")).bug(blocker, fields)
        self.check_blocker(hidden, blocker)
        nonmember = context.client(Reference("actor", "nonmember"))
        denied = nonmember.read(["bug", "adjacency"], [str(blocker)])
        self.assertEqual(denied, {"bugs": [], "requests": [{"requested": str(blocker),
                         "error": {"type": "inaccessible", "api_code": 102}}]})

    def check_groups(self, rows, name):
        groups = {row["name"] for row in rows}
        self.assertTrue(all(isinstance(g, str) and g.strip() for g in groups))
        self.assertIn("editbugs", groups)
        self.assertNotIn("admin", groups)
        self.assertEqual("restricted" in groups, name == "member")

    def check_blocker(self, hidden, blocker):
        self.assertEqual((hidden["id"], hidden["groups"]), (blocker, ["restricted"]))
        self.assertEqual(hidden["status"], "CONFIRMED")
        self.assertEqual(hidden["creator"], "operator@example.test")
        self.assertEqual(hidden["assigned_to"], "operator@example.test")
        self.assertFalse(hidden["qa_contact"])
        self.assertEqual(hidden["cc"], [])

    def check_attachment(self, context, ids):
        reader = ServerReader(context, Reference("actor", "member"))
        root, notes = ids["bug:root"], ids["attachment:notes"]
        before, = reader.attachments(root)
        self.assertEqual((before["id"], before["bug_id"], before["is_private"],
                          before["flags"]), (notes, root, False, []))
        context.client(Reference("actor", "nonmember")).write(
            ["attachment", "update", "--flag=feedback?(member@example.test)"], [str(notes)])
        after, = reader.attachments(root)
        self.assertEqual((after["id"], after["bug_id"]), (notes, root))
        self.assertEqual(after["flags"], [{"name": "feedback", "status": "?",
                          "setter": "nonmember@example.test", "requestee": "member@example.test"}])
