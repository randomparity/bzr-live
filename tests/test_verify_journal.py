from __future__ import annotations

import base64
import json
import os
import subprocess
import tempfile
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from bzr_live.provision import KeyStore
from bzr_live.provision.adapters import ProvisionError
from bzr_live.replay import ReplayContext, ReplayError
from bzr_live.replay.context import KEY_ENV
from bzr_live.scenario import (
    CompletedRecord,
    InFlightRecord,
    InvocationMetadata,
    JournalStore,
    Reference,
    load_scenario,
)
from bzr_live.verify import VerifyError
from bzr_live.verify.acceptance import check as check_acceptance
from bzr_live.verify.expected import (
    ExpectedAttachment,
    ExpectedBug,
    ExpectedComment,
    ExpectedScenario,
    fold,
    link_edges,
    reachable,
)
from bzr_live.verify.observed import (
    LINKS_MAX_DEPTH,
    LINKS_MAX_NODES,
    VIEW_FIELDS,
    ServerReader,
)
from bzr_live.verify.runner import (
    Verifier,
    check_attachment_transport,
    check_comment_transport,
    check_link_bound,
    check_reader_keys,
    check_roles,
    resolve_ids,
)

from tests.test_verify_checks import (
    ALIAS_OF, ATTACHMENTS_1, ATTACHMENT_BYTES, BUG_VIEW_1, COMMENTS_1, LINKS_1, SMOKE, WALK_1,
)

# Anchored to this file, not the CWD, matching tests/test_replay.py:32. The fixture
# declares no actor in the insider group, which is what the missing-role cases need.
FIXTURE = Path(__file__).parent / "fixtures" / "replay-scenario"
_OTHER_DIGEST = "0" * 64
# bzr v0.11.0's stderr for a not-found, trimmed to the fields BzrClient.read uses.
NOT_FOUND = b'{"error": {"type": "not_found", "exit_code": 2}}'


class _FakeRun:
    """Stands in for subprocess.run: records calls, returns queued CompletedProcess."""

    def __init__(self, replies=None):
        self.calls: list[dict] = []
        # (exit_code, stdout_payload_or_None, api_code_or_raw_stderr_or_None), as
        # tests/test_replay.py, plus raw bytes as the payload.
        self.replies = list(replies or [])

    def __call__(self, argv, capture_output=False, env=None, shell=False, input=None):
        self.calls.append({"argv": list(argv), "env": dict(env or {})})
        code, payload, api_code = (
            self.replies.pop(0) if self.replies else (0, {}, None))
        if isinstance(payload, bytes):
            stdout = payload        # a download writes the content, with no envelope
        else:
            stdout = b"" if payload is None else json.dumps(
                {"schema_version": "3.0.10", "data": payload}).encode("utf-8")
        if isinstance(api_code, bytes):
            stderr = api_code
        else:
            stderr = b"" if api_code is None else json.dumps(
                {"error": {"api_code": api_code}}).encode("utf-8")
        return subprocess.CompletedProcess(argv, code, stdout, stderr)


def _bug(alias: str, *, edges=None, comments=()) -> ExpectedBug:
    """An ExpectedBug carrying only the fields the check under test reads."""
    return ExpectedBug(
        alias=alias, creator="reporter", description="", scalars={}, names={},
        edges=edges or {}, duplicate_of=None, custom_fields={}, flags=(),
        comments=tuple(comments), attachments=(), history=(), unverifiable=(),
        unasserted=frozenset())


def _star(leaves: int) -> ExpectedScenario:
    """One root depending on `leaves` bugs, with the inverse edge fold materializes."""
    names = [f"leaf-{index:04d}" for index in range(leaves)]
    bugs = {"root": _bug("root", edges={"depends_on": frozenset(names)})}
    for name in names:
        bugs[name] = _bug(name, edges={"blocks": frozenset({"root"})})
    return ExpectedScenario(
        bugs=bugs, insider="admin-ops", outsider="triager", custom_field_keys=(),
        actor_emails={})


def _chain(hops: int) -> ExpectedScenario:
    """A path graph whose first bug's eccentricity is `hops`, with both inverse edges."""
    names = [f"link-{index}" for index in range(hops + 1)]
    bugs = {}
    for index, name in enumerate(names):
        edges = {}
        if index + 1 < len(names):
            edges["depends_on"] = frozenset({names[index + 1]})
        if index:
            edges["blocks"] = frozenset({names[index - 1]})
        bugs[name] = _bug(name, edges=edges)
    return ExpectedScenario(
        bugs=bugs, insider="admin-ops", outsider="triager", custom_field_keys=(),
        actor_emails={})


class _JournalFixture(unittest.TestCase):
    """The replay fixture with a real journal, as tests/test_replay.py builds one."""

    def setUp(self) -> None:
        state = tempfile.TemporaryDirectory()
        self.addCleanup(state.cleanup)
        self.root = Path(state.name) / "state"
        self.keys = KeyStore(self.root)
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.workspace = workspace.name
        self.scenario = load_scenario(FIXTURE)
        self.expected = fold(self.scenario)
        # The spec puts the journal at <state-root>/journal/<scenario name>/;
        # JournalStore creates only the leaf, so the parent is made here.
        self.journal_dir = self.root / "journal" / self.scenario.name
        os.mkdir(self.journal_dir.parent, 0o700)
        self.store = JournalStore(self.journal_dir)
        self.addCleanup(self.store.close)

    def _event(self, name: str):
        return next(event for event in self.scenario.events if event.name == name)

    def _complete(self, event, *, next_action: str = "advance", resolved_ids=(),
                  digest: str | None = None) -> None:
        """Journal one event exactly as a completed earlier run would have."""
        digest = self.scenario.digest if digest is None else digest
        self.store.write_in_flight(InFlightRecord(
            digest, event.name, 1, event.actor, event.action_class,
            event.expected_postcondition, event.reconciliation_marker))
        self.store.replace_completed(CompletedRecord(
            digest, event.name, 1, event.actor, event.action_class,
            event.expected_postcondition, event.reconciliation_marker,
            InvocationMetadata("bzr", "earlier run", (), (KEY_ENV,)),
            {}, 0, dict(resolved_ids), next_action))

    def _journal_every_event(self) -> None:
        identities = {
            "create-checkout-race": {"bug:checkout-race": 41},
            "attach-notes": {"attachment:triage-notes": 7},
        }
        for event in self.scenario.events:
            self._complete(event, resolved_ids=identities.get(event.name, ()))


class ScalarVerifierTest(_JournalFixture):
    """Decoded smoke observations through every verifier family and acceptance."""

    def _report(self, field=None, value=None, *, omit_history=False):
        scenario = load_scenario(SMOKE)
        self.keys.store_actor_key("triager", "SECRET-KEY-triager")
        # Constructed valid history, independently transcribed from smoke events.
        rows = [
            ("triager", "depends_on", "", "12"),
            ("triager", "assigned_to", "triager@example.test", "developer@example.test"),
            ("triager", "cc", "reporter@example.test", "triager@example.test"),
            ("developer", "estimated_time", "0", "8"),
            ("developer", "remaining_time", "0", "6"),
            ("releaser", "target_milestone", "checkout-m1", "checkout-m2"),
            ("releaser", "keywords", "regression", "perf"),
            ("triager", "attachments.isobsolete", "0", "1"),
            ("developer", "work_time", "0", "2.5"),
            ("developer", "remaining_time", "6", "3.5"),
            ("admin-ops", "cf_risk", "low", "high"),
            ("admin-ops", "cf_subsystem", "", "cart, payment"),
            ("admin-ops", "cf_tracker", "", "OPS-1042"),
        ]
        history = [{"when": f"2026-12-25T11:00:{index:02}Z",
                    "who": f"{actor}@example.test", "field": key,
                    "old_value": old, "new_value": new}
                   for index, (actor, key, old, new) in enumerate(rows)
                   if not (omit_history and key == field)]
        context = ReplayContext(
            scenario, self.keys, bzr_path="bzr", base_url="http://127.0.0.1:8080/",
            workspace=self.workspace,
            run=_FakeRun([(0, payload, None) for payload in (
                BUG_VIEW_1, history, LINKS_1, WALK_1, COMMENTS_1,
                ATTACHMENTS_1, ATTACHMENT_BYTES)]))
        verifier = Verifier(scenario, context, self.store, str(SMOKE), self.keys)
        reader = ServerReader(context, Reference("actor", "triager"))
        observed = reader.bug(1, VIEW_FIELDS)
        if field is not None:
            observed[field] = value
        edges = link_edges(verifier._expected.bugs)
        with patch.object(reader, "bug", return_value=observed):
            findings, executed = verifier._one_bug(
                verifier._expected.bugs["cart-double-charge"], 1, reader, None,
                ALIAS_OF, edges["cart-double-charge"], reachable(edges, "cart-double-charge"))
        self.assertEqual(executed, 5)
        return findings, (executed, Counter(f.kind for f in findings))

    def test_invalid_history_anchors_reach_strict_acceptance(self):
        for field in ("assigned_to", "target_milestone"):
            for value in ([BUG_VIEW_1[field]], 8, True, False, None, {}):
                with self.subTest(field=field, value=value):
                    findings, control = self._report()
                    self.assertEqual(findings, [])
                    check_acceptance(control, 5)
                    try:
                        findings, report = self._report(field, value)
                    except TypeError as exc:
                        self.fail(f"verifier crashed instead of reporting {field}: {exc}")
                    self.assertEqual([(f.kind, f.subject, f.check) for f in findings],
                                     [("divergence", "cart-double-charge", field)])
                    with self.assertRaisesRegex(VerifyError, "divergences=1"):
                        check_acceptance(report, 5)

    def test_invalid_anchor_still_checks_history_attribution(self):
        findings, report = self._report("assigned_to", ["developer@example.test"],
                                        omit_history=True)
        self.assertEqual(report, (5, Counter(divergence=2)))
        self.assertTrue(any("observed 0 of 1 records" in f.detail for f in findings))


class ResolveIdsTest(_JournalFixture):
    def test_a_complete_journal_resolves_every_created_identity(self) -> None:
        self._journal_every_event()
        self.assertEqual(
            resolve_ids(self.scenario, self.store),
            {"bug:checkout-race": 41, "attachment:triage-notes": 7})

    def test_an_absent_record_names_the_event_and_the_state_root(self) -> None:
        self._complete(self._event("create-checkout-race"),
                       resolved_ids={"bug:checkout-race": 41})
        with self.assertRaises(VerifyError) as caught:
            resolve_ids(self.scenario, self.store)
        message = str(caught.exception)
        self.assertIn("'update-triage'", message)
        self.assertIn("no completed journal record under this state root", message)
        self.assertIn("replay the scenario here", message)
        self.assertIn("verify --through create-checkout-race", message)
        self.assertLess(message.index("verify --through"), message.index("resume"))

    def test_an_interrupted_event_suggests_no_stop_point(self) -> None:
        self._complete(self._event("create-checkout-race"),
                       resolved_ids={"bug:checkout-race": 41})
        event = self._event("update-triage")
        self.store.write_in_flight(InFlightRecord(
            self.scenario.digest, event.name, 1, event.actor, event.action_class,
            event.expected_postcondition, event.reconciliation_marker))
        with self.assertRaises(VerifyError) as caught:
            resolve_ids(self.scenario, self.store)
        self.assertNotIn("verify --through", str(caught.exception))

    def test_a_foreign_digest_names_both_digests(self) -> None:
        self._complete(self._event("create-checkout-race"), digest=_OTHER_DIGEST,
                       resolved_ids={"bug:checkout-race": 41})
        with self.assertRaises(VerifyError) as caught:
            resolve_ids(self.scenario, self.store)
        message = str(caught.exception)
        self.assertIn("'create-checkout-race'", message)
        self.assertIn(_OTHER_DIGEST, message)
        self.assertIn(self.scenario.digest, message)

    def test_a_retry_record_names_the_event_and_the_recorded_action(self) -> None:
        self._complete(self._event("create-checkout-race"), next_action="retry",
                       resolved_ids={"bug:checkout-race": 41})
        with self.assertRaises(VerifyError) as caught:
            resolve_ids(self.scenario, self.store)
        message = str(caught.exception)
        self.assertIn("'create-checkout-race'", message)
        self.assertIn("'retry'", message)
        self.assertIn("did not complete", message)


class ReaderKeysTest(_JournalFixture):
    def test_a_declared_reader_without_a_key_names_the_actor_in_one_line(self) -> None:
        # The fixture declares no insider, so the outsider is the only role checked.
        self.assertIsNone(self.expected.insider)
        self.assertEqual(self.expected.outsider, "triager")
        with self.assertRaises(VerifyError) as caught:
            check_reader_keys(self.expected, self.keys)
        message = str(caught.exception)
        self.assertIn("'triager'", message)
        self.assertIn("has no API key under this state root", message)
        # The CLI prints one `verify failed: <reason>` line, so the reason is one line.
        self.assertNotIn("\n", message)

    def test_a_declared_reader_with_a_key_passes(self) -> None:
        self.keys.store_actor_key("triager", "SECRET-KEY-triager")
        self.assertIsNone(check_reader_keys(self.expected, self.keys))

    def test_an_undeclared_role_is_not_a_precondition_failure(self) -> None:
        findings = check_roles(self.expected)
        self.assertEqual([finding.kind for finding in findings], ["unverifiable"])
        self.assertEqual(findings[0].subject, "insider")


class LinkBoundTest(unittest.TestCase):
    def test_a_graph_at_the_bound_passes(self) -> None:
        self.assertIsNone(check_link_bound(_star(LINKS_MAX_NODES)))

    def test_a_graph_above_the_bound_cites_the_constant(self) -> None:
        with self.assertRaises(VerifyError) as caught:
            check_link_bound(_star(LINKS_MAX_NODES + 1))
        message = str(caught.exception)
        self.assertIn("'root'", message)
        self.assertIn(str(LINKS_MAX_NODES + 1), message)
        self.assertIn(f"LINKS_MAX_NODES of {LINKS_MAX_NODES}", message)

    def test_a_chain_at_the_depth_ceiling_passes(self) -> None:
        self.assertIsNone(check_link_bound(_chain(LINKS_MAX_DEPTH)))

    def test_a_chain_past_the_depth_ceiling_is_refused_before_any_read(self) -> None:
        # bzr's --depth is clap-bounded 1..=10. Unbounded, `_one_bug` would build a rejected
        # argument from the declared graph and the run would stop partway through its reads.
        with self.assertRaises(VerifyError) as caught:
            check_link_bound(_chain(LINKS_MAX_DEPTH + 1))
        message = str(caught.exception)
        self.assertIn("'link-0'", message)
        self.assertIn(f"--depth ceiling of {LINKS_MAX_DEPTH}", message)
        self.assertIn("usage error", message)


class CommentTransportTest(unittest.TestCase):
    ALIAS = "pay-token-leak"
    MARKER = "bzr-live:smoke:comment-token-leak"

    def _bug_with_private_comment(self) -> ExpectedBug:
        return _bug(self.ALIAS, comments=(
            ExpectedComment(None, "reporter", False, "The token leaks."),
            ExpectedComment(self.MARKER, "admin-ops", True, None)))

    def test_a_thread_carrying_every_declared_marker_passes(self) -> None:
        reply = [
            {"text": "The token leaks."},
            {"text": f"[{self.MARKER}] rotated, restricted to the insider group"},
        ]
        self.assertIsNone(check_comment_transport(
            self.ALIAS, self._bug_with_private_comment(), reply))

    def test_a_missing_private_marker_names_the_anonymous_read(self) -> None:
        with self.assertRaises(VerifyError) as caught:
            check_comment_transport(
                self.ALIAS, self._bug_with_private_comment(),
                [{"text": "The token leaks."}])
        message = str(caught.exception)
        self.assertIn(f"'{self.ALIAS}'", message)
        self.assertIn(f"[{self.MARKER}]", message)
        # The operator is sent to a bzr that does not authenticate its reads, not to debug
        # the replay or the image, which no longer affects this read (issue #145).
        self.assertNotIn("libxmlrpc-lite-perl", message)
        self.assertIn("finding D8", message)
        self.assertIn("bzr#713", message)
        self.assertIn("v0.11.0", message)

    def test_a_missing_public_marker_is_not_a_transport_gap(self) -> None:
        # A public comment the insider cannot see is check 4's divergence to report;
        # reporting it here would claim a bzr defect that does not exist.
        public = _bug(self.ALIAS, comments=(
            ExpectedComment(None, "reporter", False, "The token leaks."),
            ExpectedComment(self.MARKER, "triager", False, None)))
        self.assertIsNone(check_comment_transport(
            self.ALIAS, public, [{"text": "The token leaks."}]))


class AttachmentTransportTest(unittest.TestCase):
    ALIAS = "pay-token-leak"
    MARKER = "bzr-live:smoke:attach-token-log"

    def _bug(self, *, private: bool) -> ExpectedBug:
        return replace(_bug(self.ALIAS), attachments=(ExpectedAttachment(
            alias="token-log", bug=self.ALIAS, marker=self.MARKER, author="admin-ops",
            summary=f"Token log [{self.MARKER}]", content_type="text/plain",
            private=private, obsolete=False, sha256=""),))

    def test_a_listed_private_attachment_passes_however_often(self) -> None:
        # More than once is check_attachments' divergence to report.
        entry = {"id": 7, "summary": f"Token log [{self.MARKER}]"}
        for reply in ([entry], [entry, entry]):
            with self.subTest(entries=len(reply)):
                self.assertIsNone(
                    check_attachment_transport(self._bug(private=True), reply))

    def test_a_missing_private_attachment_names_the_anonymous_read(self) -> None:
        with self.assertRaises(VerifyError) as caught:
            check_attachment_transport(
                self._bug(private=True), [{"id": 8, "summary": "Another file"}])
        for part in (f"'{self.ALIAS}'", "'token-log'", f"[{self.MARKER}]", "finding D8",
                     "bzr#713", "v0.11.0"):
            self.assertIn(part, str(caught.exception))

    def test_a_missing_public_attachment_is_not_a_transport_gap(self) -> None:
        self.assertIsNone(check_attachment_transport(self._bug(private=False), []))


class ServerReaderTest(_JournalFixture):
    ACTOR = Reference("actor", "triager")
    KEY = "SECRET-KEY-triager"

    def _reader(self, replies) -> tuple[ServerReader, _FakeRun]:
        self.keys.store_actor_key(self.ACTOR.name, self.KEY)
        run = _FakeRun(replies)
        context = ReplayContext(
            self.scenario, self.keys, bzr_path="bzr",
            base_url="http://127.0.0.1:8080/", workspace=self.workspace, run=run)
        return ServerReader(context, self.ACTOR), run

    def test_view_fields_carry_the_two_fields_bzr_a7f6ab70_added(self) -> None:
        self.assertIn("groups", VIEW_FIELDS)
        self.assertIn("estimated_time", VIEW_FIELDS)
        self.assertIn("remaining_time", VIEW_FIELDS)

    def test_a_bug_read_requests_the_declared_fields_with_the_key_off_argv(self) -> None:
        reader, run = self._reader([(0, {"id": 41, "summary": "s"}, None)])
        self.assertEqual(reader.bug(41, VIEW_FIELDS), {"id": 41, "summary": "s"})
        argv = run.calls[0]["argv"]
        self.assertIn(f"--fields={','.join(VIEW_FIELDS)}", argv)
        self.assertEqual(argv[-2:], ["--", "41"])
        self.assertNotIn(self.KEY, " ".join(argv))
        self.assertEqual(run.calls[0]["env"][KEY_ENV], self.KEY)

    def test_an_absent_bug_names_the_journal_and_the_actor(self) -> None:
        reader, _ = self._reader([(4, None, 100)])
        with self.assertRaises(VerifyError) as caught:
            reader.bug(41, VIEW_FIELDS)
        message = str(caught.exception)
        self.assertIn("as triager reported not-found", message)
        self.assertIn("the fixture does not hold", message)

    def test_a_list_read_refuses_a_non_list_reply(self) -> None:
        reader, _ = self._reader([(0, {"id": 1}, None)])
        with self.assertRaises(VerifyError) as caught:
            reader.comments(41)
        self.assertIn("unrecognised shape", str(caught.exception))

    def test_a_recursive_link_read_carries_its_depth(self) -> None:
        reader, run = self._reader([(0, [], None)])
        self.assertEqual(reader.links(41, depth=2), [])
        argv = run.calls[0]["argv"]
        self.assertIn("--recursive", argv)
        self.assertIn("--depth=2", argv)

    def test_a_direct_link_read_is_not_recursive(self) -> None:
        reader, run = self._reader([(0, [], None)])
        self.assertEqual(reader.links(41), [])
        self.assertNotIn("--recursive", run.calls[0]["argv"])


class VerifierPreconditionTest(_JournalFixture):
    def _verifier(self, out: list[str]) -> Verifier:
        def forbid(*args, **kwargs):
            raise AssertionError("a read was issued before the preconditions held")

        context = ReplayContext(
            self.scenario, self.keys, bzr_path="bzr",
            base_url="http://127.0.0.1:8080/", workspace=self.workspace, run=forbid)
        return Verifier(self.scenario, context, self.store, str(FIXTURE), self.keys,
                        out=out.append)

    def test_a_precondition_refusal_names_the_scenario_directory(self) -> None:
        # Issue #20 requires every failure to name the scenario path.
        self.keys.store_actor_key("triager", "SECRET-KEY-triager")
        with self.assertRaises(VerifyError) as caught:
            self._verifier([]).run()
        message = str(caught.exception)
        self.assertIn(str(FIXTURE), message)
        self.assertIn("'create-checkout-race'", message)

    def test_a_missing_outsider_reports_the_visibility_check_unverifiable(self) -> None:
        # The fixture declares no insider, so the Verifier-level case below covers that
        # arm; this pins the other one, whose reason is what the visibility check needs.
        findings = check_roles(replace(self.expected, outsider=None))
        outsider = [f for f in findings if f.subject == "outsider"]
        self.assertEqual(len(outsider), 1, findings)
        self.assertEqual(outsider[0].kind, "unverifiable")
        self.assertEqual(outsider[0].check, "roles")
        self.assertIn("private comment is withheld", outsider[0].detail)


# The bug the replay fixture's journal resolves `bug:checkout-race` to.
BUG_ID = 41

# `bug view 41 --fields <VIEW_FIELDS + cf_risk>` as a fixture agreeing with
# tests/fixtures/replay-scenario would answer it. Composed from the fold rather than read
# live: this scenario is the unit suite's, and nothing replays it into the fixture. The
# three shapes that are not the scenario's own text -- component and version as arrays,
# the hours as an f64 -- follow bzr's serializer at v0.11.0, as
# tests/test_verify_checks.py records for the live reply it does transcribe.
BUG_VIEW_41 = {
    "id": BUG_ID,
    "summary": "Checkout races when two carts submit",
    "status": "CONFIRMED",
    "resolution": "",
    "dupe_of": None,
    "product": "checkout",
    "component": ["cart"],
    "version": ["v1"],
    "assigned_to": "triager@example.test",
    "keywords": ["regression"],
    "blocks": [],
    "depends_on": [],
    "cc": ["reporter@example.test"],
    "target_milestone": "m1",
    "flags": [{"name": "review", "status": "?",
               "requestee": "reporter@example.test"}],
    "groups": [],
    "estimated_time": 4.0,
    "remaining_time": 1.75,
    "cf_risk": "high",
}

HISTORY_41 = [
    {"when": "2026-09-02T10:00:01Z", "who": "triager@example.test", "field": "status",
     "old_value": "UNCONFIRMED", "new_value": "CONFIRMED", "comment_id": None},
    {"when": "2026-09-02T10:00:01Z", "who": "triager@example.test",
     "field": "target_milestone", "old_value": "---", "new_value": "m1",
     "comment_id": None},
    {"when": "2026-09-02T10:00:02Z", "who": "triager@example.test", "field": "cf_risk",
     "old_value": "---", "new_value": "high", "comment_id": None},
    {"when": "2026-09-02T10:00:01Z", "who": "triager@example.test",
     "field": "remaining_time", "old_value": "0.00", "new_value": "3", "comment_id": None},
    {"when": "2026-09-02T10:00:06Z", "who": "triager@example.test",
     "field": "work_time", "old_value": "", "new_value": "1.25", "comment_id": None},
    {"when": "2026-09-02T10:00:06Z", "who": "triager@example.test",
     "field": "remaining_time", "old_value": "3.00", "new_value": "1.75", "comment_id": None},
    {"when": "2026-09-02T10:00:03Z", "who": "triager@example.test",
     "field": "flagtypes.name", "old_value": "",
     "new_value": "review?(reporter@example.test)", "comment_id": None},
    {"when": "2026-09-02T10:00:05Z", "who": "triager@example.test",
     "field": "attachments.isobsolete", "old_value": "0", "new_value": "1",
     "comment_id": None},
]

COMMENTS_41 = [
    {"id": 90, "bug_id": BUG_ID,
     "text": "Two concurrent submissions leave the cart double-charged.",
     "creator": "reporter@example.test", "creation_time": "2026-09-02T10:00:00Z",
     "count": 0, "is_private": False, "attachment_id": None},
    {"id": 91, "bug_id": BUG_ID,
     "text": "Confirmed on staging.\n\n[bzr-live:replay-demo:comment-triage]",
     "creator": "triager@example.test", "creation_time": "2026-09-02T10:00:04Z",
     "count": 1, "is_private": False, "attachment_id": None},
    {"id": 92, "bug_id": BUG_ID,
     "text": "Wrote up the repro.\n\n[bzr-live:replay-demo:worktime-triage]",
     "creator": "triager@example.test", "creation_time": "2026-09-02T10:00:06Z",
     "count": 2, "is_private": False, "attachment_id": None},
]

# What the server would hold: the loader derives the declared sha256 from these same bytes.
NOTES = (FIXTURE / "assets" / "notes.txt").read_bytes()

ATTACHMENTS_41 = [
    {"id": 7, "bug_id": BUG_ID, "file_name": "notes.txt",
     "summary": "Superseded triage notes [bzr-live:replay-demo:attach-notes] "
                "sha256=1c3de69e1fd22119333e3a6d48da405836f124529f998519345e44c3edb"
                "564b6",
     "content_type": "text/plain", "creator": "reporter@example.test",
     "creation_time": "2026-09-02T10:00:05Z",
     "last_change_time": "2026-09-02T10:00:05Z", "size": 94, "is_obsolete": True,
     "is_private": False, "is_patch": False, "flags": []},
]

# The reply order Verifier._one_bug issues for this fixture's single bug: the three
# unconditional families, then history (the fold carries three changes) and attachments
# (it carries one), whose content is a download of its own. The recursive links read is
# skipped -- the bug has no edges, so its eccentricity is 0 -- and so is the outsider read,
# the scenario declaring no private comment. Five families, six spawns.
AGREEING = [
    (0, BUG_VIEW_41, None),
    (0, HISTORY_41, None),
    (0, [], None),
    (0, COMMENTS_41, None),
    (0, ATTACHMENTS_41, None),
    (0, NOTES, None),
]
CHECKS_RUN = 5


class VerifierRunTest(_JournalFixture):
    """Verifier.run over the replay fixture, driven by canned bzr replies."""

    KEY = "SECRET-KEY-triager"

    def setUp(self) -> None:
        super().setUp()
        self.keys.store_actor_key("triager", self.KEY)
        self._journal_every_event()
        self.out: list[str] = []

    def _run(self, replies) -> tuple[int, _FakeRun]:
        run = _FakeRun(replies)
        context = ReplayContext(
            self.scenario, self.keys, bzr_path="bzr",
            base_url="http://127.0.0.1:8080/", workspace=self.workspace, run=run)
        verifier = Verifier(self.scenario, context, self.store, str(FIXTURE), self.keys,
                            out=self.out.append)
        return verifier.run(), run

    @staticmethod
    def _swap(replies, index, payload):
        return [*replies[:index], (0, payload, None), *replies[index + 1:]]

    def test_an_agreeing_fixture_reports_no_divergence(self) -> None:
        code, run = self._run(AGREEING)
        self.assertEqual(code, 0)
        # The exact count, not a pattern: a pattern passes for an implementation that
        # skipped the bug entirely, which is the failure the summary exists to expose.
        # Two unverifiable: the missing insider role and the attachment description's history.
        self.assertEqual(
            self.out[-1], f"verify: {CHECKS_RUN} checks, 0 divergences, 2 unverifiable")
        # One spawn per executed family and one download; the two skipped families cost none.
        self.assertEqual(len(run.calls), CHECKS_RUN + 1)
        self.assertNotIn("--recursive", " ".join(sum((c["argv"] for c in run.calls), [])))

    def test_the_conditional_reads_are_decided_by_the_fold(self) -> None:
        _code, run = self._run(AGREEING)
        issued = [" ".join(call["argv"][8:]) for call in run.calls]
        self.assertEqual(len(issued), CHECKS_RUN + 1)
        self.assertTrue(issued[0].startswith("bug view"), issued)
        self.assertEqual(issued[1], f"bug history -- {BUG_ID}")
        self.assertEqual(issued[2], f"bug links -- {BUG_ID}")
        self.assertEqual(issued[3], f"comment list -- {BUG_ID}")
        self.assertEqual(issued[4], f"attachment list -- {BUG_ID}")
        self.assertEqual(issued[5], "attachment download --out=- -- 7")

    def test_one_divergence_prints_one_line_and_returns_one(self) -> None:
        replies = self._swap(AGREEING, 0,
                             dict(BUG_VIEW_41, summary="Something else"))
        code, _run = self._run(replies)
        self.assertEqual(code, 1)
        # The four unverifiable claims print alongside it, so the divergence is found
        # by its check name rather than by an index that would move with them.
        lines = [line for line in self.out if ": summary: " in line]
        self.assertEqual(
            lines,
            [f"verify: {FIXTURE}: checkout-race: summary: declared Checkout races when "
             "two carts submit, observed Something else"])
        self.assertEqual(
            self.out[-1], f"verify: {CHECKS_RUN} checks, 1 divergences, 2 unverifiable")

    def test_wrong_attachment_bytes_diverge_whatever_the_list_reply_carries(self) -> None:
        # An older bzr's list reply can carry `data`; only the download is compared.
        listed = [dict(ATTACHMENTS_41[0], data=base64.b64encode(NOTES).decode())]
        code, _run = self._run([*AGREEING[:4], (0, listed, None), (0, b"tampered", None)])
        self.assertEqual(code, 1)
        self.assertEqual(
            self.out[-1], f"verify: {CHECKS_RUN} checks, 1 divergences, 2 unverifiable")
        self.assertEqual(sum("sha256: declared" in line for line in self.out), 1)

    def test_the_insider_downloads_a_declared_attachment(self) -> None:
        self.keys.store_actor_key("reporter", "SECRET-KEY-reporter")
        verifier = self._verifier(AGREEING)
        verifier._expected = replace(self.expected, insider="reporter")
        self.assertEqual(verifier.run(), 0)
        download = verifier._context._run.calls[5]
        self.assertIn("download", download["argv"])
        self.assertEqual(download["env"][KEY_ENV], "SECRET-KEY-reporter")

    def test_a_private_comment_missing_from_the_insiders_read_stops_the_run(self) -> None:
        self.keys.store_actor_key("reporter", "SECRET-KEY-reporter")
        verifier = self._verifier(AGREEING)
        bug = self.expected.bugs["checkout-race"]
        marker = "bzr-live:replay-demo:comment-restricted"
        verifier._expected = replace(
            self.expected, insider="reporter",
            bugs={"checkout-race": replace(bug, comments=(
                *bug.comments, ExpectedComment(marker, "triager", True, None)))})
        with self.assertRaises(VerifyError) as caught:
            verifier.run()
        message = str(caught.exception)
        for part in (str(FIXTURE), f"[{marker}]", "finding D8"):
            self.assertIn(part, message)
        self.assertEqual(self.out, [])

    def _private_attachment_verifier(self, insider: str | None) -> Verifier:
        """A Verifier whose one attachment is private and missing from the list reply."""
        self.keys.store_actor_key("reporter", "SECRET-KEY-reporter")
        verifier = self._verifier(self._swap(AGREEING, 4, []))
        bug = self.expected.bugs["checkout-race"]
        verifier._expected = replace(self.expected, insider=insider, bugs={
            "checkout-race": replace(
                bug, attachments=(replace(bug.attachments[0], private=True),))})
        return verifier

    def test_a_private_attachment_missing_from_the_insiders_read_stops_the_run(self) -> None:
        with self.assertRaises(VerifyError) as caught:
            self._private_attachment_verifier("reporter").run()
        message = str(caught.exception)
        for part in (str(FIXTURE), "[bzr-live:replay-demo:attach-notes]", "finding D8"):
            self.assertIn(part, message)
        self.assertEqual(self.out, [])

    def test_a_private_attachment_with_no_insider_is_not_a_transport_gap(self) -> None:
        # The reader is the outsider, who may not see it, so its absence says nothing of bzr.
        self.assertEqual(self._private_attachment_verifier(None).run(), 1)
        self.assertIn("1 divergences", self.out[-1])

    def test_a_failed_download_stops_the_run_with_bzrs_message(self) -> None:
        refused = b'{"error": {"api_code": 304, "message": "not authorized"}}'
        with self.assertRaises(VerifyError) as caught:
            self._run([*AGREEING[:5], (4, None, refused)])
        message = str(caught.exception)
        for part in (str(FIXTURE), "attachment 7", "as triager", "exit 4",
                     "not authorized"):
            self.assertIn(part, message)
        self.assertNotIn(self.KEY, message)
        self.assertEqual(self.out, [])

    def test_a_missing_insider_is_unverifiable_and_the_run_still_succeeds(self) -> None:
        self.assertIsNone(self.expected.insider)
        code, _run = self._run(AGREEING)
        self.assertEqual(code, 0)
        self.assertIn("insider", self.out[0])
        self.assertIn(str(FIXTURE), self.out[0])

    def test_a_private_comment_with_no_insider_is_not_a_transport_gap(self) -> None:
        # No committed scenario declares a private comment with no actor in the insider
        # group, and building one would change a shared fixture's digest, so the fold is
        # substituted here instead. Reading such a thread as the outsider must not raise
        # check_comment_transport's refusal -- the reader was never entitled to the
        # comment -- and must not report it missing. check_roles says so once already.
        run = _FakeRun([
            (0, BUG_VIEW_41, None),
            (0, HISTORY_41, None),
            (0, [], None),
            (0, COMMENTS_41, None),
            (0, COMMENTS_41, None),      # the outsider read check_visibility now needs
            (0, ATTACHMENTS_41, None),
            (0, NOTES, None),
        ])
        context = ReplayContext(
            self.scenario, self.keys, bzr_path="bzr",
            base_url="http://127.0.0.1:8080/", workspace=self.workspace, run=run)
        verifier = Verifier(self.scenario, context, self.store, str(FIXTURE), self.keys,
                            out=self.out.append)
        bug = self.expected.bugs["checkout-race"]
        marker = "bzr-live:replay-demo:comment-restricted"
        verifier._expected = replace(
            self.expected, insider=None,
            bugs={"checkout-race": replace(bug, comments=(
                *bug.comments, ExpectedComment(marker, "triager", True, None)))})
        self.assertEqual(verifier.run(), 0)
        self.assertEqual([line for line in self.out if marker in line], [])
        # The visibility family still runs and still proves the outsider cannot see it.
        self.assertEqual(self.out[-1], "verify: 6 checks, 0 divergences, 2 unverifiable")

    def _verifier(self, replies):
        """A Verifier over canned replies, returned unrun so the fold can be substituted."""
        context = ReplayContext(
            self.scenario, self.keys, bzr_path="bzr",
            base_url="http://127.0.0.1:8080/", workspace=self.workspace,
            run=_FakeRun(replies))
        return Verifier(self.scenario, context, self.store, str(FIXTURE), self.keys,
                        out=self.out.append)

    def _estimate_verifier(self, view) -> Verifier:
        """A Verifier whose fold declares a 4-hour estimate this fixture does not."""
        verifier = self._verifier(self._swap(AGREEING, 0, view))
        bug = self.expected.bugs["checkout-race"]
        verifier._expected = replace(self.expected, bugs={"checkout-race": replace(
            bug, scalars={**bug.scalars, "estimated_time": "4"})})
        return verifier

    def test_a_declared_estimate_the_reply_carries_is_compared(self) -> None:
        self.assertEqual(self._estimate_verifier(BUG_VIEW_41).run(), 0)
        self.assertEqual(
            self._estimate_verifier(dict(BUG_VIEW_41, estimated_time=6.0)).run(), 1)
        self.assertIn(
            f"verify: {FIXTURE}: checkout-race: estimated_time: declared 4, observed 6.0",
            self.out)

    def test_a_declared_estimate_absent_from_the_reply_is_refused(self) -> None:
        withheld = {key: value for key, value in BUG_VIEW_41.items()
                    if key != "estimated_time"}
        for view in (withheld, dict(BUG_VIEW_41, estimated_time=None)):
            with self.subTest(view=view), self.assertRaises(VerifyError) as caught:
                self._estimate_verifier(view).run()
            message = str(caught.exception)
            self.assertIn("'checkout-race'", message)
            self.assertIn("estimated_time", message)
            self.assertIn("finding D8", message)
            self.assertIn("bzr#713", message)
            self.assertIn("without authenticating", message)
            self.assertIn("v0.11.0", message)

    def test_an_absent_remaining_time_the_scenario_fixes_is_refused(self) -> None:
        withheld = {key: value for key, value in BUG_VIEW_41.items()
                    if key != "remaining_time"}
        with self.assertRaises(VerifyError) as caught:
            self._run(self._swap(AGREEING, 0, withheld))
        self.assertIn("remaining_time", str(caught.exception))
        self.assertIn("finding D8", str(caught.exception))

    def test_an_absent_estimate_nobody_declared_is_not_refused(self) -> None:
        self.assertNotIn(
            "estimated_time", self.expected.bugs["checkout-race"].scalars)
        withheld = {key: value for key, value in BUG_VIEW_41.items()
                    if key != "estimated_time"}
        self.assertEqual(self._run(self._swap(AGREEING, 0, withheld))[0], 0)

    # `bug view` and `bug history` answer, then the `bug links` read exits 2 -- which is
    # what a bzr older than v0.10.0 returns for the search reply that came back empty
    # (finding D12).
    LINKS_REFUSED = [(0, BUG_VIEW_41, None), (0, HISTORY_41, None),
                     (2, None, NOT_FOUND)]

    def test_a_restricted_bug_whose_links_read_is_refused_names_d12(self) -> None:
        # D12: a bzr older than v0.10.0 reads links through Bugzilla's search endpoint,
        # which filters a bug the caller cannot see into an empty 200, so the read reports
        # not-found for a bug the caller demonstrably can read -- `bug view` served it two replies
        # earlier in this same sequence. The refusal has to say that, because
        # ServerReader's own message blames the journal for naming a bug the fixture
        # does not hold, which is exactly backwards here.
        verifier = self._verifier(self.LINKS_REFUSED)
        bug = self.expected.bugs["checkout-race"]
        # Same device, and the same reason, as the private-comment case above: the
        # committed scenarios that declare a group would either change a shared digest
        # or import a fixture this file is not written against.
        verifier._expected = replace(self.expected, bugs={"checkout-race": replace(
            bug, names={**bug.names, "groups": frozenset({"restricted"})})})
        with self.assertRaises(VerifyError) as caught:
            verifier.run()
        message = str(caught.exception)
        self.assertIn("D12", message)
        self.assertIn("bzr#719", message)
        self.assertIn("v0.10.0", message)
        self.assertIn("'checkout-race'", message)
        self.assertIn("restricted", message)
        self.assertNotIn("the fixture does not hold", message)

    def test_a_restricted_bug_whose_links_reply_is_malformed_is_not_d12(self) -> None:
        # The other half of the narrowing. `ServerReader` raises for an unrecognised
        # reply shape too, and that says nothing about whether the bug is visible.
        # Calling it D12 would reintroduce the misattribution `_links` exists to
        # remove -- and would keep doing so after bzr#719 is closed, because the shape
        # refusal has nothing to do with the defect.
        verifier = self._verifier(
            [(0, BUG_VIEW_41, None), (0, HISTORY_41, None), (0, {"not": "a list"}, None)])
        bug = self.expected.bugs["checkout-race"]
        verifier._expected = replace(self.expected, bugs={"checkout-race": replace(
            bug, names={**bug.names, "groups": frozenset({"restricted"})})})
        with self.assertRaises(VerifyError) as caught:
            verifier.run()
        message = str(caught.exception)
        self.assertIn("unrecognised shape", message)
        self.assertNotIn("D12", message)

    def test_a_usage_error_on_a_restricted_bugs_links_read_is_not_d12(self) -> None:
        # Issue #68: clap exits 2 too. Read as absent, an argument this repository built
        # wrong would be reported as an upstream defect.
        verifier = self._verifier(
            [*self.LINKS_REFUSED[:2],
             (2, None, b"error: unexpected argument '--nope' found\n")])
        bug = self.expected.bugs["checkout-race"]
        verifier._expected = replace(self.expected, bugs={"checkout-race": replace(
            bug, names={**bug.names, "groups": frozenset({"restricted"})})})
        with self.assertRaises(ProvisionError) as caught:
            verifier.run()
        self.assertIn("unexpected argument '--nope'", str(caught.exception))

    def test_an_unrestricted_bug_whose_links_read_is_refused_is_not_d12(self) -> None:
        # The narrowing that keeps the message honest. With no group declared, a
        # not-found links read is the ordinary absent-bug case and keeps ServerReader's
        # own wording; claiming D12 there would send a reader to an upstream defect for
        # a fixture that genuinely lost the bug.
        with self.assertRaises(VerifyError) as caught:
            self._verifier(self.LINKS_REFUSED).run()
        message = str(caught.exception)
        self.assertIn("the fixture does not hold", message)
        self.assertNotIn("D12", message)

    def test_a_journal_resolving_no_id_for_a_bug_fails_with_a_message(self) -> None:
        # Every record is complete, so resolve_ids passes; only the create's resolved_ids
        # are gone. A hand-edited journal must not reach the CLI as a KeyError traceback.
        for path in sorted(self.journal_dir.glob("*.json")):
            record = json.loads(path.read_text())
            if record.get("resolved_ids"):
                record["resolved_ids"] = {}
                path.write_text(json.dumps(record))
        with self.assertRaises(VerifyError) as caught:
            self._run(AGREEING)
        message = str(caught.exception)
        self.assertIn(str(FIXTURE), message)
        self.assertIn("'checkout-race'", message)
        self.assertIn("resolved no server id", message)

    def test_no_invocation_carries_an_api_key_in_its_argv(self) -> None:
        _code, run = self._run(AGREEING)
        for call in run.calls:
            self.assertNotIn(self.KEY, " ".join(call["argv"]))
            self.assertEqual(call["env"][KEY_ENV], self.KEY)


class VerifyThroughTest(_JournalFixture):
    """`verify --through <event>`: the journal and expectations stop at that event."""

    def setUp(self) -> None:
        super().setUp()
        self.keys.store_actor_key("triager", "SECRET-KEY-triager")

    def _through(self, through: str, replies=None) -> tuple[Verifier, _FakeRun]:
        run = _FakeRun(replies)
        context = ReplayContext(
            self.scenario, self.keys, bzr_path="bzr",
            base_url="http://127.0.0.1:8080/", workspace=self.workspace, run=run)
        verifier = Verifier(self.scenario, context, self.store, str(FIXTURE), self.keys,
                            through=through, out=lambda _line: None)
        return verifier, run

    def _journal(self, *names: str) -> None:
        for name in names:
            ids = {"bug:checkout-race": BUG_ID} if name == "create-checkout-race" else {}
            self._complete(self._event(name), resolved_ids=ids)

    def test_later_events_are_neither_required_nor_expected(self) -> None:
        self._journal("create-checkout-race")
        _, _history, links, comments, *_attachments = AGREEING
        # The flag is declared after the cut.
        view = (0, {**BUG_VIEW_41, "flags": []}, None)
        verifier, run = self._through("create-checkout-race", [view, links, comments])
        self.assertEqual(verifier.run(), 0)
        # view, links, comments: Bugzilla writes no history for a creation, so none is read, and
        # the attachment is declared after the cut.
        self.assertEqual(len(run.calls), 3)
        bug = verifier._expected.bugs["checkout-race"]
        self.assertEqual(bug.attachments, ())
        self.assertEqual([comment.marker for comment in bug.comments], [None])

    def test_history_is_read_for_a_change_before_the_cut_only(self) -> None:
        self._journal("create-checkout-race", "update-triage", "comment-triage",
                      "attach-notes", "worktime-triage", "custom-field-triage")
        before = [record for record in HISTORY_41
                  if record["field"] in ("cf_risk", "work_time", "remaining_time")]
        attachment = {
            **ATTACHMENTS_41[0], "is_obsolete": False,
            "summary": ATTACHMENTS_41[0]["summary"].replace("Superseded triage", "Triage")}
        # view, history, links, comments, attachments, download
        for history, status in ((before, 0), (before[1:], 1)):
            with self.subTest(status=status):
                verifier, run = self._through("custom-field-triage", [
                    (0, {**BUG_VIEW_41, "flags": []}, None), (0, history, None),
                    (0, [], None), (0, COMMENTS_41, None), (0, [attachment], None),
                    (0, NOTES, None)])
                # The flag and the obsolete mark are declared after the cut.
                self.assertEqual(verifier.run(), status)
                self.assertEqual(len(run.calls), 6)

    def test_a_record_after_the_named_event_refuses_before_any_read(self) -> None:
        self._journal("create-checkout-race", "update-triage")
        later = self._event("attach-notes")     # not adjacent to the cut
        self.store.write_in_flight(InFlightRecord(
            self.scenario.digest, later.name, 1, later.actor, later.action_class,
            later.expected_postcondition, later.reconciliation_marker))
        verifier, run = self._through("update-triage")
        with self.assertRaises(VerifyError) as caught:
            verifier.run()
        message = str(caught.exception)
        self.assertIn(str(FIXTURE), message)
        self.assertIn("'attach-notes'", message)
        self.assertIn("replay --through", message)
        self.assertEqual(run.calls, [])

    def test_a_journal_short_of_the_named_event_refuses(self) -> None:
        self._journal("create-checkout-race")
        verifier, run = self._through("update-triage")
        with self.assertRaises(VerifyError) as caught:
            verifier.run()
        self.assertIn("'update-triage' has no completed", str(caught.exception))
        self.assertIn("resume", str(caught.exception))
        self.assertEqual(run.calls, [])

    def test_an_undeclared_name_is_refused(self) -> None:
        for name in ("nope", ""):
            with self.subTest(through=name):
                with self.assertRaises(ReplayError) as caught:
                    self._through(name)
                self.assertIn(f"--through {name!r} names no event", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
