"""`make replay-smoke` passes its alias probe only on the duplicate-alias refusal (#117), and
its alias read only on bzr's success envelope (#116).

Runs the real script with `uv` and `bzr` stubbed, so no fixture is involved.
"""

import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# `uv run --python 3.11 python ...`: the provision, replay and scenario reads are
# faked; every other `python -c` in the script runs for real.
UV_STUB = """\
import json, os, sys
from pathlib import Path
assert sys.executable == os.environ["STUB_PYTHON"]
args = sys.argv[5:]
if args[0] == "-m":
    state = Path(args[args.index("--state-root") + 1])
    keys, journal = state / "actor-keys", state / "journal" / "demo"
    keys.mkdir(parents=True, exist_ok=True)
    journal.mkdir(parents=True, exist_ok=True)
    for actor in ("triager", "reporter"):
        (keys / f"{actor}.key").write_text("stub-key")
    (journal / "create.1.json").write_text(json.dumps({"resolved_ids": {"bug:a": 7}}))
elif "server_alias" in args[1]:
    print("demo-alias demo create bug:a")
elif "actors" in args[1]:
    print("triager@example.invalid reporter@example.invalid")
else:
    os.execv(sys.executable, [sys.executable, *args])
"""

BZR_STUB = """\
import os, sys
assert sys.executable == os.environ["STUB_PYTHON"]
if "create" in sys.argv:
    sys.stderr.write(os.environ["DUP_STDERR"])
    sys.exit(int(os.environ["DUP_STATUS"]))
print(os.environ["VIEW_REPLY"])
"""

VIEW_REPLY = '{"schema_version": "3.0.10", "data": {"id": 7}}'

WARNING = "WARN bzr::client::auth: server URL is not HTTPS\n"


def error(api_code, kind="api"):
    return json.dumps({"error": {"type": kind, "api_code": api_code}}) + "\n"


class ReplaySmokeDuplicateAliasTest(unittest.TestCase):
    def run_smoke(self, status, stderr, view_reply=VIEW_REPLY, *, python=sys.executable):
        with tempfile.TemporaryDirectory() as sandbox_name:
            sandbox = Path(sandbox_name)
            for name, body in (("uv", UV_STUB), ("bzr", BZR_STUB)):
                stub = sandbox / name
                stub.with_suffix(".py").write_text(body)
                stub.write_text(f'#!/bin/sh\nexec {shlex.quote(str(python))} "$0.py" "$@"\n')
                stub.chmod(0o755)
            env = dict(os.environ, BZ_PORT="8080", TMPDIR=sandbox_name,
                       BZR_LIVE_BZR=str(sandbox / "bzr"),
                       PATH=os.pathsep.join([sandbox_name, os.environ["PATH"]]),
                       DUP_STATUS=str(status), DUP_STDERR=stderr,
                       VIEW_REPLY=view_reply, STUB_PYTHON=str(python))
            return subprocess.run(
                ["bash", str(ROOT / "tests" / "replay_smoke.sh")], cwd=ROOT, env=env,
                capture_output=True, text=True, timeout=60, check=False)

    def test_selected_python_paths(self):
        with tempfile.TemporaryDirectory() as interpreter_dir:
            for name in ("python", "python with spaces"):
                python = Path(interpreter_dir) / name
                python.symlink_to(sys.executable)
                with self.subTest(python=name):
                    done = self.run_smoke(4, error(103), python=python)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertIn("replay smoke: OK", done.stdout)
                    done = self.run_smoke(4, error(102), python=python)
                    self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
                    self.assertIn("expected exit 4 with api_code 103", done.stderr)
                    done = self.run_smoke(4, error(103), '{"id": 7}', python=python)
                    self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
                    self.assertIn("missing schema_version and data", done.stderr)

    def test_the_duplicate_alias_refusal_passes(self):
        for stderr in (error(103), WARNING + error(103)):
            with self.subTest(stderr=stderr):
                done = self.run_smoke(4, stderr)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn("replay smoke: OK", done.stdout)

    def test_any_other_outcome_fails(self):
        cases = {
            "success": (0, ""),
            "usage error": (2, "error: unexpected argument\n"),
            "another exit with code 103": (9, error(103)),
            "another API code": (4, WARNING + error(102)),
            "not an API error": (4, error(103, kind="http")),
            "no error JSON": (4, WARNING),
            "empty stderr": (4, ""),
            "malformed JSON": (4, '{"error": \n'),
            "JSON of another shape": (4, '{"error": true}\n'),
            "error JSON not last": (4, error(103) + "later line\n"),
        }
        for name, (status, stderr) in cases.items():
            with self.subTest(name):
                done = self.run_smoke(status, stderr)
                self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
                self.assertIn(f"exited {status}, expected exit 4 with api_code 103",
                              done.stderr)

    def test_a_view_reply_without_the_envelope_fails(self):
        cases = {
            '{"data": {"id": 7}}': "missing schema_version",
            '{"schema_version": "3.0.10", "id": 7}': "missing data",
            '{"id": 7}': "missing schema_version and data",
        }
        for reply, problem in cases.items():
            with self.subTest(reply):
                done = self.run_smoke(4, error(103), reply)
                self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
                self.assertRegex(done.stderr, f"(?m)bzr bug view: .*{problem}$")


if __name__ == "__main__":
    unittest.main()
