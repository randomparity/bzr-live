import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bzr_live.replay.__main__ import main
from bzr_live.scenario import load_scenario
from bzr_live.verify.runner import Verifier

SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"


class AcceptanceTest(unittest.TestCase):
    def invoke(self, name, event, *options):
        with TemporaryDirectory() as state, redirect_stdout(StringIO()) as out, \
                redirect_stderr(StringIO()) as err:
            args = ["verify", str(SCENARIOS / name), "--state-root", state, *options]
            if event is not None:
                args += ["--through", event]
            status = main(args)
            return status, out.getvalue() + err.getvalue()

    def test_floors(self):
        for name, event, floor in (
                ("smoke", None, 73),
                ("triage", None, 13),
                ("canonical", "intake-closed", 722),
                ("canonical", "active-triage-closed", 998),
                ("canonical", "release-blocker-analysis-closed", 1130),
                ("canonical", "post-release-cleanup-closed", 1174)):
            scenario = load_scenario(SCENARIOS / name)
            for delta in (-1, 0, 1):
                with self.subTest(event=event, delta=delta), patch.object(
                        Verifier, "report", return_value=(floor + delta, Counter())):
                    status, output = self.invoke(name, event, "--acceptance")
                    self.assertEqual(status, int(delta < 0), output)
                    for value in (name, event or scenario.events[-1].name, scenario.digest,
                                  "deficit=1" if delta < 0 else "acceptance passed"):
                        self.assertIn(value, output)

    def test_findings_and_missing_report(self):
        for report, detail in (
                (None, "missing verification"),
                ((73, Counter(divergence=1)), "divergences=1"),
                ((73, Counter(unverifiable=1)), "unverifiable=1")):
            with self.subTest(detail=detail), patch.object(Verifier, "report", return_value=report):
                status, output = self.invoke("smoke", None, "--acceptance")
                self.assertEqual(status, 1)
                self.assertIn(detail, output)
                self.assertNotIn("acceptance passed", output)

    def test_unreviewed_boundary(self):
        first = load_scenario(SCENARIOS / "smoke").events[0].name
        status, output = self.invoke("smoke", first, "--acceptance")
        self.assertEqual(status, 1)
        self.assertIn("no reviewed baseline", output)

    def test_changed_digest(self):
        scenario = replace(load_scenario(SCENARIOS / "smoke"), digest="0" * 64)
        with patch("bzr_live.replay.__main__.load_scenario", return_value=scenario):
            status, output = self.invoke("smoke", None, "--acceptance")
        self.assertEqual(status, 1)
        self.assertIn("no reviewed baseline", output)
        self.assertIn(scenario.digest, output)

    def test_state_parent_is_a_file(self):
        with TemporaryDirectory() as directory, redirect_stderr(StringIO()) as err:
            parent = Path(directory) / "occupied"
            parent.touch()
            status = main(["verify", str(SCENARIOS / "smoke"), "--acceptance",
                           "--state-root", str(parent / "state")])
            self.assertEqual(status, 1)
            self.assertIn("occupied", err.getvalue())
            self.assertIn("missing verification, deficit=73", err.getvalue())
            self.assertIn(load_scenario(SCENARIOS / "smoke").digest, err.getvalue())

    def test_refusal(self):
        status, output = self.invoke("smoke", None, "--acceptance")
        self.assertEqual(status, 1)
        self.assertIn("no API key", output)
        self.assertIn("missing verification", output)
        self.assertIn(load_scenario(SCENARIOS / "smoke").digest, output)

    def test_only_verify(self):
        for command in ("replay", "resume"):
            with redirect_stderr(StringIO()) as err, self.assertRaises(SystemExit):
                main([command, "missing", "--acceptance"])
            self.assertIn("only", err.getvalue())
