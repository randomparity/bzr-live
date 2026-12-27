# Verified canonical checkpoints

Prepare once and restore a named verified checkout for local CLI changes.
One Python module sequences the commands in the demo runbook. Storage and
compatibility stay with checkpoint. The stack uses uv, Docker Compose and bzr.

Expected implementation size: 250–400 changed lines (M) — command 110–155, tests 85–145 and operator guidance with live results 55–100

## Global Constraints

Python 3.11+ via uv, standard library only. Support x86_64 Linux and arm64
macOS. Use the existing Docker Compose v2 lifecycle and selected bzr v0.11.0
or later. Keep keys and bundles private and out of ordinary output.

## Task 1. Drive and prove a single checkout

Create `src/bzr_live/demo.py` and `tests/test_demo.py`. Update
`docs/demo-runbook.md` with the invocation and measured result.

### Interfaces

`main(argv=None) -> int` owns prepare and restore. Use the existing runbook
commands, `compose_project_name(root: str) -> str` with the physical path,
`load_scenario` and `acceptance.BASELINES`. No other task or caller changes.

### Verification

For the three focused entries, start with the tests below. Each expects
ImportError for the missing demo module before implementation. Run
`uv run --python 3.11 python -m unittest tests.test_demo -v` for red and
green. Expect the named cases to pass after implementation.

- Mode: focused-test — `test_sequence` checks ordered preparation and routing.
- Mode: focused-test — `test_failed_acceptance` checks the save barrier and
  redacted diagnostics. `test_occupied` and `test_port` cover isolation.
- Mode: focused-test — `test_restore` checks refusal and direct replacement.
- Mode: task-test-not-applicable — runbook explanation and recorded timings
  have no machine consumer. Prove the example on the actual fixture below.

### 1. Add the offline checks

```python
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
        self.enterContext(patch.object(demo, "load_scenario",
                                      return_value=demo.load_scenario("scenarios/canonical")))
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
            return subprocess.CompletedProcess(args, 1, "", "bundle: stack fingerprint is incompatible")
        if "port" in args:
            output = self.port
        elif "verify" in args:
            event = args[args.index("--through") + 1]
            digest = demo.load_scenario("scenarios/canonical").digest
            output = (f"acceptance passed: canonical {event} {digest}"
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
        digest = demo.load_scenario("scenarios/canonical").digest
        padded = f"acceptance passed: canonical intake-closed {digest} "
        for self.marker, self.code in [("", 0), (padded, 0), ("acceptance passed: wrong", 0), (None, 1)]:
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
        os.environ["BZ_LIVE_ROOT"] = "other"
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
```

### 2. Implement the driver

```python
"""Build or restore the four canonical demo checkpoints from this checkout."""

import argparse
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
import time

from .provision.adapters import compose_project_name
from .scenario import ScenarioValidationError, load_scenario
from .verify import acceptance

ROOT = Path(__file__).resolve().parents[2]
EVENTS = ("intake-closed", "active-triage-closed",
          "release-blocker-analysis-closed", "post-release-cleanup-closed")


def run(stage, *args):
    print(stage, flush=True)
    start = time.monotonic()
    result = subprocess.run(args, capture_output=True, text=True, errors="replace")
    if result.returncode:
        if stage.startswith("restore ") and "incompatible" in result.stderr:
            raise ValueError(f"{stage} incompatible, return to the original pins or rebuild")
        raise ValueError(f"{stage} failed (exit {result.returncode})")
    print(f"{stage} completed in {time.monotonic() - start:.1f}s", flush=True)
    return result.stdout.rstrip("\r\n")


def endpoint():
    env = ROOT / ".env"
    info = env.lstat()
    if info.st_uid != os.getuid() or info.st_mode != stat.S_IFREG | 0o600:
        raise ValueError("need a private .env from make init")
    ports = [line[8:] for line in env.read_text().splitlines() if line.startswith("BZ_PORT=")]
    if (len(ports) != 1 or not re.fullmatch("[1-9][0-9]{0,4}", ports[0])
            or int(ports[0]) > 65535):
        raise ValueError("set one valid BZ_PORT in .env")
    return "127.0.0.1", int(ports[0])


def execute(options):
    if Path.cwd() != ROOT or any(k.startswith(("BZ_", "MARIADB_", "COMPOSE_")) for k in os.environ):
        raise ValueError("use the checkout root without BZ_, MARIADB_ or COMPOSE_ overrides")
    if run("check checkout", "git", "status", "--porcelain"):
        raise ValueError("use a clean dedicated checkout")
    print("fixture", run("revision", "git", "rev-parse", "HEAD"))
    scenario = load_scenario("scenarios/canonical")
    if set(acceptance.BASELINES.get(("canonical", scenario.digest), {})) != set(EVENTS):
        raise ValueError("missing reviewed canonical baselines")
    print("canonical", scenario.digest)
    state = str(ROOT / "state")
    store = ROOT.with_name(ROOT.name + "-checkpoints")
    project = compose_project_name(str(ROOT))
    host, port = endpoint()
    address = f"{host}:{port}"
    checkpoint = (sys.executable, "scripts/checkpoint")
    paths = ("--store", str(store), "--runner-state", state)
    if options.action == "prepare":
        if os.path.lexists(state) or os.path.lexists(store):
            raise ValueError("state or checkpoint store occupied")
        volumes = run("volumes", "docker", "volume", "ls", "-q").splitlines()
        if any(v.startswith(project + "_") for v in volumes) or run(
                "containers", "docker", "ps", "-aq", "--filter",
                f"label=com.docker.compose.project={project}"):
            raise ValueError("fixture project occupied")
        with socket.socket() as sock:
            try:
                sock.bind((host, port))
            except OSError:
                raise ValueError("choose a free BZ_PORT in .env") from None
        run("bzr version", options.bzr, "--version")
        store.mkdir(mode=0o700)
        run("start", "./scripts/lifecycle", "up")

    actual = run("check running project port", "docker", "compose", "--project-name",
                 project, "--file", "compose.yaml", "port", "bugzilla", "80")
    if actual != address:
        raise ValueError("running project port differs from .env")
    if options.action == "restore":
        run(f"restore {options.event}", *checkpoint, "restore", options.event, *paths)
        return

    common = ("scenarios/canonical", "--state-root", state, "--bzr", options.bzr,
              "--base-url", f"http://{address}/")
    run("provision", sys.executable, "-m", "bzr_live.provision", *common)
    replay = (sys.executable, "-m", "bzr_live.replay")
    for i, event in enumerate(EVENTS):
        verb = "resume" if i else "replay"
        args = (*common, "--through", event)
        run(f"{verb} {event}", *replay, verb, *args)
        output = run(f"verify {event}", *replay, "verify", "--acceptance", *args)
        marker = f"acceptance passed: canonical {event} {scenario.digest}"
        if marker not in output.splitlines():
            raise ValueError(f"missing acceptance for {event}")
        print(marker)
        run(f"save {event}", *checkpoint, "save", event, *paths)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("prepare").add_argument("--bzr", required=True)
    restore = actions.add_parser("restore", allow_abbrev=False)
    restore.add_argument("event", choices=EVENTS)
    restore.add_argument("--replace", action="store_true", required=True,
                         help="discard this checkout's active volumes and state")
    options = parser.parse_args(argv)
    try:
        execute(options)
    except (OSError, ValueError, ScenarioValidationError) as error:
        print(f"{error}. Stop writers. See docs/demo-runbook.md for recovery.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

### 3. Prove the example

Run focused green and commit the command and tests before saving. In an idle
dedicated checkout use `make init` and edit only `BZ_PORT` to a free port.
Set `BZR` to the selected release binary, record `"$BZR" --version` and the
release commit. Run `uv run --python 3.11 python -m bzr_live.demo prepare
--bzr "$BZR"` and expect four matching pass lines and completed saves.
Run `uv run --python 3.11 python -m bzr_live.demo restore intake-closed
--replace`. Use the runbook's Intake update and view on that port, expect
Priya and 4.0, repeat the restore and run the Intake acceptance command
with `--base-url` set to the same endpoint. Expect acceptance again.
Before changing HEAD, record fixture SHA, stage timings, digest, tools and
Linux results. Follow Full cleanup only for the dedicated project and
owned state. Document fresh setup, interruption, explicit replacement,
pin rebuilds and results. If a failed restore leaves the stack down, keep
writers stopped and retry directly with `scripts/checkpoint restore EVENT
--store "$STORE" --runner-state "$STATE"` at the original paths. Run `make test && make check` and expect exit 0.
