from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from ..provision.adapters import ProvisionError
from ..provision.keys import KeyStore
from ..scenario import JournalStore, ScenarioValidationError, load_scenario
from ..verify import VerifyError, acceptance
from ..verify.runner import Verifier
from .context import ReplayContext, ReplayError
from .engine import ReplayEngine


def _parse(argv):
    parser = argparse.ArgumentParser(
        prog="python -m bzr_live.replay",
        description="Replay a scenario's events into the local Bugzilla fixture, or "
                    "verify a replayed one against the fixture's live state.")
    parser.add_argument("command", choices=("replay", "resume", "verify"))
    parser.add_argument("scenario_dir")
    parser.add_argument("--state-root", default="./state")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080/")
    parser.add_argument("--bzr", default="bzr")
    parser.add_argument(
        "--through", metavar="EVENT",
        help="stop after this event; verify checks only up to it")
    parser.add_argument("--acceptance", action="store_true", help="require reviewed coverage")
    options = parser.parse_args(argv)
    if options.acceptance and options.command != "verify":
        parser.error("--acceptance is valid only for verify")
    return options


def main(argv=None) -> int:
    options = _parse(argv)
    label = f"{options.scenario_dir} {options.through or 'end'} digest unavailable"
    deficit = "missing verification, deficit unavailable"
    try:
        scenario = load_scenario(options.scenario_dir)
        if options.acceptance:
            event = options.through
            if event is None:
                event = scenario.events[-1].name if scenario.events else "end"
            label = f"{scenario.name} {event} {scenario.digest}"
            minimum = acceptance.BASELINES.get((scenario.name, scenario.digest), {}).get(event)
            if minimum is None:
                raise VerifyError("no reviewed baseline for this scenario and boundary")
            deficit = f"missing verification, deficit={minimum}"
        keys = KeyStore(options.state_root)
        journal = Path(options.state_root) / "journal" / scenario.name
        journal.parent.mkdir(mode=0o700, exist_ok=True)
        with tempfile.TemporaryDirectory() as workspace:
            Path(workspace).chmod(0o700)
            context = ReplayContext(
                scenario, keys, bzr_path=options.bzr, base_url=options.base_url,
                workspace=workspace)
            with JournalStore(journal) as store:
                if options.command == "verify":
                    verifier = Verifier(
                        scenario, context, store, options.scenario_dir, keys,
                        through=options.through)
                    if not options.acceptance:
                        return verifier.run()
                    report = verifier.report()
                    deficit = ""
                    acceptance.check(report, minimum)
                    print(f"acceptance passed: {label}")
                    return 0
                engine = ReplayEngine(scenario, context, store, journal)
                getattr(engine, options.command)(through=options.through)
    except (ReplayError, ProvisionError, ScenarioValidationError, VerifyError, OSError) as exc:
        if isinstance(exc, OSError) and not options.acceptance:
            raise
        if options.acceptance:
            print(f"acceptance failed: {label} {deficit}", file=sys.stderr)
        print(f"{options.command} failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
