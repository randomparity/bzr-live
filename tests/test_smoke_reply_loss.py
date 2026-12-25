"""`make smoke` must tell its own discarded reply from a real bzr failure (issue #115).

The engine settles both the same way, so the script needs evidence of which one happened.
These cases run the real `tests/smoke_scenario.sh`, with its wrapper and its journal check,
against the real replay engine. Only the outside is stood in for: a `uv` earlier on `PATH`
skips provisioning and journals every event but the last as already executed, and a stand-in
bzr holds the one bug the last event restricts. The stub ends the script at its verify stage
with `CHECK_PASSED`, so that status means the reconciled-event check let the run through.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bzr_live.provision import KeyStore
from bzr_live.replay.__main__ import main as replay_main
from bzr_live.scenario import (
    CompletedRecord,
    InFlightRecord,
    InvocationMetadata,
    JournalStore,
    load_scenario,
)

ROOT = Path(__file__).resolve().parent.parent
RESTRICT_EVENT = "restrict-refund-rounding"
CHECK_PASSED = 42

# Called as `uv run --python 3.11 python <args>`.
UV = f"""#!/bin/sh
shift 4
case "$1 $2 $3" in
  "-m bzr_live.provision "*) exit 0 ;;
  "-m bzr_live.replay replay") shift 3
    exec "{sys.executable}" -c \\
      'from tests.test_smoke_reply_loss import replay_last_event; replay_last_event()' "$@" ;;
  "-m bzr_live.replay verify") exit {CHECK_PASSED} ;;
esac
exec "{sys.executable}" "$@"
"""

# STANDIN_COMMITTED is a path whose existence is the restriction having reached the server.
BZR = """#!/bin/sh
case " $* " in
  *" --version "*) echo "bzr stand-in" ;;
  *" --groups-add=restricted "*)
    if [ "$STANDIN_COMMITS" = yes ]; then : >"$STANDIN_COMMITTED"; fi
    echo '{}'
    exit "$STANDIN_EXIT" ;;
  *" bug view "*)
    groups=
    if [ -e "$STANDIN_COMMITTED" ]; then groups='"restricted"'; fi
    printf '{"id": 1, "groups": [%s], "estimated_time": 1.5, "remaining_time": 0.5}\\n' \\
      "$groups" ;;
  *) echo "bzr stand-in does not model: $*" >&2; exit 64 ;;
esac
"""


def replay_last_event() -> None:
    """Journal every other event as executed, then have the engine run the last one.

    STANDIN_SETTLED names an event to journal as reconciled instead.
    """
    scenario_dir, _, state_root, _, wrapper, *_ = sys.argv[1:]
    scenario = load_scenario(scenario_dir)
    *earlier, last = scenario.events
    assert last.name == RESTRICT_EVENT, last.name
    settled = os.environ["STANDIN_SETTLED"]
    KeyStore(state_root).store_actor_key(last.actor.name, "stand-in-key")
    journal = Path(state_root) / "journal" / scenario.name
    journal.parent.mkdir(mode=0o700)
    target = last.expected_postcondition["target"].name
    with JournalStore(journal) as store:
        for event in scenario.events if settled else earlier:
            common = (scenario.digest, event.name, 1, event.actor, event.action_class,
                      event.expected_postcondition, event.reconciliation_marker)
            boundary = ("bugzilla-rest-custom-field"
                        if event.action == "bug.custom-field-set" else "bzr")
            ids = ({f"bug:{target}": 1}
                   if event.creates is not None and event.creates.name == target else {})
            output = {"groups": ["restricted"], "estimated_time": 1.5, "remaining_time": 0.5}
            store.write_in_flight(InFlightRecord(*common), known_secrets=())
            store.replace_completed(
                CompletedRecord(
                    *common, InvocationMetadata(boundary, event.action, (), ()), output,
                    -1 if event.name == settled else 0, ids, "advance"),
                known_secrets=())
    if settled:
        subprocess.run([wrapper, "--groups-add=restricted"], check=False)
    sys.exit(replay_main(["resume", *sys.argv[1:]]))


class SmokeReplyLossTest(unittest.TestCase):
    def _smoke(self, *, commits: bool, exit_status: int, settled: str = ""):
        with tempfile.TemporaryDirectory() as directory:
            sandbox = Path(directory)
            for name, body in (("uv", UV), ("bzr", BZR)):
                (sandbox / name).write_text(body, encoding="utf-8")
                (sandbox / name).chmod(0o755)
            env = dict(
                os.environ, PATH=f"{sandbox}{os.pathsep}{os.environ['PATH']}",
                TMPDIR=directory, BZ_PORT="8080", BZR_LIVE_BZR=str(sandbox / "bzr"),
                STANDIN_COMMITTED=str(sandbox / "committed"),
                STANDIN_COMMITS="yes" if commits else "no",
                STANDIN_EXIT=str(exit_status), STANDIN_SETTLED=settled)
            done = subprocess.run(
                ["bash", str(ROOT / "tests" / "smoke_scenario.sh")], cwd=ROOT, env=env,
                capture_output=True, text=True, timeout=120, check=False)
            return done, f"exit {done.returncode}\n{done.stdout}\n{done.stderr}"

    def test_a_discarded_reply_passes(self) -> None:
        done, context = self._smoke(commits=True, exit_status=0)
        self.assertIn(f"reconciled {RESTRICT_EVENT}", done.stdout, context)
        self.assertEqual(done.returncode, CHECK_PASSED, context)

    def test_a_committed_write_whose_bzr_failed_does_not_pass(self) -> None:
        done, context = self._smoke(commits=True, exit_status=7)
        # The engine recovers, as it should. The smoke check is what must refuse.
        self.assertIn(f"reconciled {RESTRICT_EVENT}", done.stdout, context)
        self.assertEqual(done.returncode, 1, context)
        self.assertIn("never discarded a reply", done.stderr, context)

    def test_a_failure_that_committed_nothing_does_not_pass(self) -> None:
        done, context = self._smoke(commits=False, exit_status=7)
        self.assertEqual(done.returncode, 1, context)
        self.assertIn(f"event '{RESTRICT_EVENT}' failed", done.stderr, context)

    def test_another_event_reconciling_does_not_pass(self) -> None:
        other = load_scenario(ROOT / "scenarios" / "smoke").events[0].name
        done, context = self._smoke(commits=True, exit_status=0, settled=other)
        self.assertEqual(done.returncode, 1, context)
        self.assertIn(f"found ['{other}']", done.stderr, context)


if __name__ == "__main__":
    unittest.main()
