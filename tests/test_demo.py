import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from bzr_live import demo


class DemoTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "demo"
        self.root.mkdir()
        env = self.root / ".env"
        env.write_text("BZ_PORT=18167\n")
        env.chmod(0o600)
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch.object(demo, "ROOT", self.root))
        scenario = demo.load_scenario("scenarios/canonical")
        self.digest = scenario.digest
        self.enterContext(patch.object(demo, "load_scenario", return_value=scenario))
        self.enterContext(patch.object(Path, "cwd", return_value=self.root))
        self.enterContext(patch.object(demo.socket, "socket"))
        self.enterContext(patch.object(demo.subprocess, "run", side_effect=self.run_child))
        self.log = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.err = self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.calls = []
        self.port = "127.0.0.1:18167"
        self.incompatible = False
        self.prepare = ["prepare", "--bzr", "/bin/test-cli"]
        self.marker = None
        self.code = 0

    def run_child(self, args, **kwargs):
        self.calls.append(args)
        output, code = "", 0
        if self.incompatible and "restore" in args:
            return subprocess.CompletedProcess(
                args, 1, "", "bundle: stack fingerprint is incompatible")
        if "port" in args:
            output = self.port
        elif "verify" in args:
            event = args[args.index("--through") + 1]
            output = (f"acceptance passed: canonical {event} {self.digest}"
                      if self.marker is None else self.marker)
            code = self.code
        return subprocess.CompletedProcess(args, code, output, "private diagnostic")

    def test_sequence(self):
        self.assertEqual(demo.main(self.prepare), 0)
        actions = []
        for args in self.calls:
            if "scenarios/canonical" in args:
                self.assertIn("/bin/test-cli", args)
                self.assertIn("http://127.0.0.1:18167/", args)
                self.assertIn(str(self.root / "state"), args)
                if "verify" in args:
                    self.assertIn("--acceptance", args)
                actions.append("provision" if "bzr_live.provision" in args else args[3])
            if "save" in args:
                actions.append(args[3])
        expected = ["provision"]
        for event in ("intake-closed", "active-triage-closed",
                      "release-blocker-analysis-closed", "post-release-cleanup-closed"):
            expected.extend(["replay" if event == "intake-closed" else "resume", "verify", event])
        self.assertEqual(actions, expected)

    def test_failed_acceptance(self):
        padded = f"acceptance passed: canonical intake-closed {self.digest} "
        cases = [("", 0), (padded, 0), ("acceptance passed: wrong", 0), (None, 1)]
        for self.marker, self.code in cases:
            self.assertEqual(demo.main(self.prepare), 1)
            self.assertTrue(any("verify" in a for a in self.calls))
            self.assertFalse(any("save" in a for a in self.calls))
            self.assertNotIn("private diagnostic", self.err.getvalue() + self.log.getvalue())
            self.calls.clear()
            self.root.with_name("demo-checkpoints").rmdir()

    def test_occupied(self):
        (self.root / "state").symlink_to(self.root.parent / "other")
        self.assertEqual(demo.main(self.prepare), 1)
        self.assertFalse(any("up" in a for a in self.calls))

    def test_occupied_store(self):
        self.root.with_name("demo-checkpoints").mkdir()
        self.assertEqual(demo.main(self.prepare), 1)
        self.assertFalse(any("up" in a for a in self.calls))

    def test_override(self):
        for key in ("BZ_LIVE_ROOT", "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
            with self.subTest(key=key), patch.dict(os.environ, {key: "other"}):
                self.assertEqual(demo.main(["restore", "intake-closed", "--replace"]), 1)
                self.assertEqual(demo.main(self.prepare), 1)
                self.assertEqual(self.calls, [])

    def test_port(self):
        self.port = "127.0.0.1:8080"
        self.assertEqual(demo.main(self.prepare), 1)
        self.assertFalse(any("bzr_live.provision" in a for a in self.calls))

    def test_restore(self):
        args = ["restore", "intake-closed"]
        with self.assertRaises(SystemExit):
            demo.main(args)
        self.assertFalse(self.calls)
        self.assertEqual(demo.main(args + ["--replace"]), 0)
        self.assertEqual(self.calls[-1][1:4], ("scripts/checkpoint", *args))
        self.assertFalse(any("scenarios/canonical" in a for a in self.calls))
        self.incompatible = True
        self.assertEqual(demo.main(args + ["--replace"]), 1)
        self.assertIn("incompatible", self.err.getvalue())
