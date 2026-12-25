"""The CI path filters, asserted without a YAML parser.

Two workflows gate this repository and `make check` does not read either: it runs
`bash -n`, shellcheck, `compileall` and `docker compose config`. A dropped
`scenarios/**` entry is therefore invisible to every other test in the suite, which
is exactly the gap issue #25 closes. The parse below is line-oriented on purpose --
the package carries no runtime dependencies, and the `paths:` blocks it reads are
flat lists of scalars at a fixed indent.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"

_TRIGGER = re.compile(r"^  (pull_request|push):$")
_PATHS = re.compile(r"^    paths:$")
_ENTRY = re.compile(r'^      - "?([^"]+?)"?$')
_STEP_NAME = re.compile(r"^      - name: (.+)$")


def path_filters(workflow: Path) -> dict[str, list[str]]:
    """Map each trigger name to the entries of its `paths:` list.

    Collection stops at the first line under a `paths:` block that is not an entry,
    so a sibling key at the same indent -- `branches: [main]` sits between `push:`
    and its `paths:` -- ends the list rather than being read as one.
    """
    filters: dict[str, list[str]] = {}
    trigger: str | None = None
    collecting = False
    for line in workflow.read_text(encoding="utf-8").splitlines():
        matched = _TRIGGER.match(line)
        if matched is not None:
            trigger, collecting = matched.group(1), False
            continue
        if trigger is not None and _PATHS.match(line):
            filters[trigger] = []
            collecting = True
            continue
        if collecting:
            entry = _ENTRY.match(line)
            if entry is None:
                collecting = False
                continue
            filters[trigger].append(entry.group(1))
    return filters


class ScenarioTreeIsGated(unittest.TestCase):
    def test_the_parse_sees_the_filters_it_is_asked_about(self) -> None:
        """Guard the parser itself: a regex that matched nothing would pass every
        `assertIn` below by never running one."""
        for name in ("scenario-contract.yml", "container-lifecycle.yml"):
            filters = path_filters(WORKFLOWS / name)
            self.assertEqual(sorted(filters), ["pull_request", "push"], name)
            for trigger, entries in filters.items():
                self.assertIn(
                    f".github/workflows/{name}", entries, f"{name}:{trigger}")

    def test_both_workflows_gate_the_scenarios_tree(self) -> None:
        for name in ("scenario-contract.yml", "container-lifecycle.yml"):
            for trigger, entries in path_filters(WORKFLOWS / name).items():
                self.assertIn("scenarios/**", entries, f"{name}:{trigger}")

    def test_the_live_workflow_gates_the_script_it_now_runs(self) -> None:
        filters = path_filters(WORKFLOWS / "container-lifecycle.yml")
        for trigger, entries in filters.items():
            self.assertIn("tests/smoke_scenario.sh", entries, trigger)
        self.assertTrue((ROOT / "tests/smoke_scenario.sh").is_file())

    def test_the_offline_workflow_gates_the_scenario_generator(self) -> None:
        """A generator-only edit must still run the regeneration test (issue #80)."""
        filters = path_filters(WORKFLOWS / "scenario-contract.yml")
        for trigger, entries in filters.items():
            self.assertIn(
                "scripts/generate-canonical-scenario", entries, trigger)
        self.assertTrue((ROOT / "scripts/generate-canonical-scenario").is_file())

    def test_the_offline_workflow_gates_records_by_glob_not_by_name(self) -> None:
        """The per-record enumeration this replaces had already missed all three of
        issue #20's records, in both lists, without anyone noticing -- `src/**` and
        `tests/**` kept the job running on code changes and masked it. A single
        re-added named record would be the class coming back, so it fails here.
        """
        for trigger, entries in path_filters(
                WORKFLOWS / "scenario-contract.yml").items():
            self.assertIn("docs/adr/**", entries, trigger)
            self.assertIn("docs/workflow/**", entries, trigger)
            named = [entry for entry in entries
                     if entry.startswith(("docs/adr/", "docs/workflow/"))
                     and entry.endswith(".md")]
            self.assertEqual(named, [], f"{trigger}: enumerated records are back")

    def test_the_offline_workflow_gates_the_findings_register(self) -> None:
        """`docs/bzr-findings.md` sits directly under `docs/` -- outside both
        `docs/adr/**` and `docs/workflow/**` -- so it was the one file under `docs/`
        the #25 glob switch did not cover (issue #40). A `docs/*.md` glob closes it
        and, unlike a `docs/bzr-findings.md` entry, cannot miss a future sibling file
        added directly under `docs/` the way the pre-#25 per-record enumeration did.
        """
        for trigger, entries in path_filters(
                WORKFLOWS / "scenario-contract.yml").items():
            self.assertIn("docs/*.md", entries, trigger)

    def test_the_live_workflow_does_not_gate_the_findings_register(self) -> None:
        """ADR 0010 decision #2's asymmetry is deliberate: the offline job is a
        two-minute Python job, so gating it broadly is nearly free, while the live
        job costs roughly 20 minutes and compiles a second repository, so a prose-only
        edit must not trigger it. A `docs/*.md` glob on the live workflow would erase
        that asymmetry, so its absence there is asserted, not merely left unstated.
        """
        for trigger, entries in path_filters(
                WORKFLOWS / "container-lifecycle.yml").items():
            self.assertNotIn("docs/*.md", entries, trigger)
            self.assertNotIn("docs/bzr-findings.md", entries, trigger)


class LiveJobSteps(unittest.TestCase):
    def test_the_smoke_step_runs_before_the_checkpoint_round_trip(self) -> None:
        """The ordering is a design decision, not an accident: `make smoke` documents a
        fresh fixture as its precondition, so it runs against the one `make up` just
        installed rather than whatever `make checkpoint-smoke` leaves behind. Asserted as
        a relation rather than against a literal step list, so adding an unrelated step
        later does not fail a test that is not about it.
        """
        lines = (WORKFLOWS / "container-lifecycle.yml").read_text(
            encoding="utf-8").splitlines()
        names = [match.group(1)
                 for match in map(_STEP_NAME.match, lines) if match is not None]
        for step in ("Install the pinned bzr build", "Start the fixture",
                     "Exercise the live scenario smoke path",
                     "Exercise checkpoint round trip"):
            self.assertIn(step, names)
        self.assertLess(names.index("Install the pinned bzr build"),
                        names.index("Exercise the live scenario smoke path"))
        self.assertLess(names.index("Start the fixture"),
                        names.index("Exercise the live scenario smoke path"))
        self.assertLess(names.index("Exercise the live scenario smoke path"),
                        names.index("Exercise checkpoint round trip"))


# Issue #50 moved CI's pin to bzr v0.11.0; restamping README is issue #51. This exact
# (CI pin, README revision) pair is the one permitted divergence. Delete it, and its
# branch in _pin_is_proven, when README names the new revision.
_AWAITING_RESTAMP = ("5137b98f34f5222d001e8fa9fc6d5a507602c4c8", "63abb94e")


def _pin_is_proven(pin: str, proven: str) -> bool:
    return pin.startswith(proven) or (pin, proven) == _AWAITING_RESTAMP


class PinnedBzrRevision(unittest.TestCase):
    """CI's pin and the revision README claims the scenario is proven at are one fact.

    They live in two files, so nothing but this test stops them drifting apart -- and a
    CI run against an unproven revision reports a green gate for a claim nobody made.
    """

    def test_ci_pins_the_revision_the_readme_proves(self) -> None:
        workflow = (WORKFLOWS / "container-lifecycle.yml").read_text(encoding="utf-8")
        pins = re.findall(r"--rev ([0-9a-f]{40})", workflow)
        self.assertEqual(len(pins), 1, "expected exactly one pinned bzr revision")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        proven = re.search(r"proven at `bzr` `([0-9a-f]{8,40})`", readme)
        self.assertIsNotNone(proven, "README no longer states a proven bzr revision")
        self.assertTrue(
            _pin_is_proven(pins[0], proven.group(1)),
            f"CI pins {pins[0]}, README proves {proven.group(1)}")

    def test_the_restamp_exception_admits_only_its_own_pair(self) -> None:
        pin, stale = _AWAITING_RESTAMP
        self.assertTrue(_pin_is_proven(pin, stale))
        self.assertFalse(_pin_is_proven("0" * 40, stale))
        self.assertFalse(_pin_is_proven(pin, "b80303b7"))


if __name__ == "__main__":
    unittest.main()
