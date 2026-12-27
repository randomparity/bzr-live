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
    if os.environ.keys() & {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"}:
        raise ValueError("unset Git checkout and index overrides")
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
