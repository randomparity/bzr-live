from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import replace

from ..provision.keys import KeyStore
from ..replay.context import ReplayContext
from ..replay.engine import require_declared
from ..scenario import (
    CompletedRecord,
    JournalStore,
    PlannedEvent,
    Reference,
    ValidatedScenario,
)
from . import Finding, ReadNotFound, VerifyError
from .checks import (
    check_attachments,
    check_comments,
    check_fields,
    check_history,
    check_links,
    check_visibility,
)
from .expected import (
    ESTIMATE_KEY,
    INSIDER_GROUP,
    REMAINING_KEY,
    ExpectedBug,
    ExpectedScenario,
    fold,
    link_edges,
    reachable,
)
from .observed import LINKS_MAX_DEPTH, LINKS_MAX_NODES, VIEW_FIELDS, ServerReader


# Finding D8, the ending each refusal below shares when a declared value is missing from a
# read that answered 200.
ANONYMOUS_READ = (
    "A bzr without the bzr#713 fix reads without authenticating, so the reader's own key is "
    "not applied (finding D8). Verify with bzr v0.11.0 or later, the revision this repository "
    "has checked")

# Finding D12 (bzr#719), printed when a group restriction is why a links read was refused.
# Worded so a reader learns the cause and which bzr fixes it, because ServerReader's own
# message blames the journal for naming a bug the fixture does not hold -- the opposite of
# what happened. No waiver and no transport swap: `--api xmlrpc` would make this read
# succeed, and adopting it would leave `make smoke` green over a read that bzr older than
# v0.10.0 cannot perform on its default transport, which is the compensation AGENTS.md forbids.
LINKS_RESTRICTED = (
    "bug {alias!r} is declared restricted to {groups} and `bzr bug links` reports it not "
    "found, which is finding D12 (bzr#719), fixed in bzr v0.10.0. An older bzr reads links "
    "through Bugzilla's search endpoint, which filters a bug the caller cannot see into an "
    "empty 200 rather than faulting, so no status fires the alternate-auth retry -- the retry "
    "that recovered this same bug for the `bug view` this run issued moments earlier. The "
    "fixture and the scenario are both correct; the read is not available. Verify with bzr "
    "v0.11.0 or later, the revision this repository has checked")


def check_reader_keys(expected: ExpectedScenario, keys: KeyStore) -> None:
    """Every reader role the scenario declares must have a key, before any read.

    Left to `ReplayContext.client`, this surfaces as a `ReplayError` naming provisioning,
    raised from inside the first read -- after the insider's reads have already gone out
    for the outsider's case. The spec promises a refusal before any read, so the check is
    explicit and its message names the verify precondition.
    """
    for role, alias in (("insider", expected.insider), ("outsider", expected.outsider)):
        if alias is not None and keys.actor_key(alias) is None:
            raise VerifyError(
                f"the {role} reader {alias!r} has no API key under this state root; "
                "provision the scenario here before verifying it")


def check_roles(expected: ExpectedScenario) -> list[Finding]:
    """A role no declared actor fills is unverifiable, never a refusal.

    A scenario is free to declare only insiders, so the checks needing the missing role
    are reported with the reason instead of failing the run.
    """
    reasons = {
        "insider": (
            f"the scenario declares no actor in the {INSIDER_GROUP!r} group, so no read "
            "is issued as one and a declared private comment cannot be read back"),
        "outsider": (
            f"the scenario declares no actor outside the {INSIDER_GROUP!r} group, so no "
            "read can prove a private comment is withheld"),
    }
    return [
        Finding("unverifiable", role, "roles", reasons[role])
        for role, alias in (
            ("insider", expected.insider), ("outsider", expected.outsider))
        if alias is None]


def resolve_ids(scenario: ValidatedScenario, store: JournalStore) -> dict[str, int]:
    """Every server identity, taken only from completed journal records."""
    resolved: dict[str, int] = {}
    previous: str | None = None
    for event in scenario.events:
        record = store.read(event.name)
        if record is None or not isinstance(record, CompletedRecord):
            # An interrupted event has a record, which `verify --through` an earlier
            # event refuses, so the stop point is offered only when there is none.
            checked = (f"check what has replayed with verify --through {previous}, or "
                       if record is None and previous is not None else "")
            raise VerifyError(
                f"event {event.name!r} has no completed journal record under this state "
                f"root; replay the scenario here before verifying it ({checked}resume a "
                "partial replay, with --through to stop at an event)")
        if record.scenario_digest != scenario.digest:
            raise VerifyError(
                f"event {event.name!r} was journalled under scenario digest "
                f"{record.scenario_digest} but this scenario hashes to "
                f"{scenario.digest}; verify the scenario the journal was written for")
        if record.next_safe_action != "advance":
            raise VerifyError(
                f"event {event.name!r} is journalled with next safe action "
                f"{record.next_safe_action!r}, so the replay did not complete; resume "
                "it before verifying")
        resolved.update(record.resolved_ids)
        previous = event.name
    return resolved


def check_nothing_after(through: str | None, later: tuple[PlannedEvent, ...],
                        store: JournalStore) -> None:
    """A journalled event past the stop point means the fixture may hold its state."""
    for event in later:
        if store.read(event.name) is not None:
            raise VerifyError(
                f"event {event.name!r}, declared after --through {through!r}, already "
                "has a journal record, so the fixture may be past that point; verify "
                "through a later event, or reset the fixture, remove the journal "
                "directory and replay --through")


def check_link_bound(expected: ExpectedScenario) -> None:
    """Both of bzr's link-walk ceilings, against the declared graph, before any read.

    The node bound protects a silent truncation. An out-of-range `--depth` is a clap
    usage error, which would stop the run partway through its reads; refusing here means
    that argument is never built and the message names the declared bug.
    """
    edges = link_edges(expected.bugs)
    for alias in expected.bugs:
        hops = reachable(edges, alias)
        count = len(hops)
        if count > LINKS_MAX_NODES:
            raise VerifyError(
                f"bug {alias!r} reaches {count} bugs, above bzr's LINKS_MAX_NODES of "
                f"{LINKS_MAX_NODES}; a recursive walk would truncate and the "
                "verification would be incomplete")
        depth = max(hops.values(), default=0)
        if depth > LINKS_MAX_DEPTH:
            raise VerifyError(
                f"bug {alias!r} reaches {depth} hops, above bzr's --depth ceiling of "
                f"{LINKS_MAX_DEPTH}; bzr would reject the walk as a usage error")


def check_hours_readable(bug: ExpectedBug, observed: Mapping[str, object]) -> None:
    """An expected estimate or remaining time missing from the read is a refusal.

    `resolve_ids` has already established that the write completed, and Bugzilla never
    leaves the fields out for a caller it recognises as a member of timetrackinggroup, so
    an absence describes the read and not the bug (ADR 0015). It leaves the hours rows out of
    `bug history` for the same callers, and each bug whose fold expects such a row expects one of
    these fields, so the later history read by the same actor needs no check of its own. The
    check reaches only a bug with hours, so an anonymous read of a scenario declaring none can pass
    silently. Three other checks notice one through other data: check_comment_transport and
    check_attachment_transport refuse a missing declared private comment or attachment, and
    `Verifier._links` refuses a restricted bug's links read on a bzr older than v0.10.0.
    """
    for key in (ESTIMATE_KEY, REMAINING_KEY):
        if key in bug.scalars and observed.get(key) is None:
            raise VerifyError(
                f"bug {bug.alias!r} should hold {key} {bug.scalars[key]}, from events "
                "journalled as written, but `bzr bug view` returned no value for it. Bugzilla "
                "withholds that field, while still answering 200, from a caller outside "
                f"timetrackinggroup ('editbugs' here). {ANONYMOUS_READ}")


def check_comment_transport(alias: str, bug: ExpectedBug, comments: list) -> None:
    """A declared private comment missing from the insider's read is a refusal, not a divergence.

    `resolve_ids` has already established that the bug.comment event holds a completed
    record, so the comment is on the server. An insider read that does not carry its
    marker therefore says the read path cannot reach it, as when bzr reads anonymously
    (finding D8) and Bugzilla returns the public comments alone. Reporting that as a
    divergence would claim the replay wrote the wrong thing against a correctly replayed
    fixture.
    """
    text = "".join(str(entry.get("text", "")) for entry in comments)
    for comment in bug.comments:
        if comment.private and comment.marker and f"[{comment.marker}]" not in text:
            raise VerifyError(
                f"bug {alias!r} declares private comment [{comment.marker}], journalled as "
                "written, but `bzr comment list` did not return it to the insider. Bugzilla "
                "withholds a private comment, while still answering 200, from a caller "
                f"outside the {INSIDER_GROUP!r} group. {ANONYMOUS_READ}")


def check_attachment_transport(bug: ExpectedBug, attachments: list) -> None:
    """The same refusal for a declared private attachment missing from the insider's read.

    A missing public attachment, and one listed more than once, are left for
    `check_attachments` to report as divergences.
    """
    text = "".join(str(entry.get("summary", "")) for entry in attachments)
    for attachment in bug.attachments:
        if attachment.private and f"[{attachment.marker}]" not in text:
            raise VerifyError(
                f"bug {bug.alias!r} declares private attachment {attachment.alias!r} "
                f"[{attachment.marker}], journalled as written, but `bzr attachment list` did "
                "not return it to the insider. Bugzilla withholds a private attachment, while "
                f"still answering 200, from a caller outside the {INSIDER_GROUP!r} group. "
                f"{ANONYMOUS_READ}")


class Verifier:
    """One replayed scenario checked against the fixture its journal was written for."""

    def __init__(self, scenario: ValidatedScenario, context: ReplayContext,
                 store: JournalStore, scenario_dir: str, keys: KeyStore, *,
                 through: str | None = None,
                 out: Callable[[str], None] = print) -> None:
        # The events past `through` are cut from what resolve_ids and the fold see. The
        # digest stays the whole scenario's, which is what the journal was written under.
        self._later: tuple[PlannedEvent, ...] = ()
        if through is not None:
            require_declared(scenario, through)
            end = [event.name for event in scenario.events].index(through) + 1
            self._later = scenario.events[end:]
            scenario = replace(scenario, events=scenario.events[:end])
        self._through = through
        self._scenario = scenario
        self._context = context
        self._store = store
        self._scenario_dir = scenario_dir
        self._keys = keys
        self._out = out
        self._expected = fold(scenario)

    def report(self) -> tuple[int, Counter[str]]:
        # One wrapping site, so every precondition refusal and every unreadable bug names
        # the scenario path without threading it through each message.
        try:
            check_reader_keys(self._expected, self._keys)
            check_nothing_after(self._through, self._later, self._store)
            resolved = resolve_ids(self._scenario, self._store)
            check_link_bound(self._expected)
            self._context.adopt(resolved)
            findings, executed = self._read_all(resolved)
        except VerifyError as exc:
            raise VerifyError(f"{self._scenario_dir}: {exc}") from exc
        findings = check_roles(self._expected) + findings
        for finding in findings:
            self._out(f"verify: {self._scenario_dir}: {finding.subject}: "
                      f"{finding.check}: {finding.detail}")
        kinds = Counter(finding.kind for finding in findings)
        self._out(f"verify: {executed} checks, {kinds['divergence']} divergences, "
                  f"{kinds['unverifiable']} unverifiable")
        return executed, kinds

    def run(self) -> int:
        _, kinds = self.report()
        return int(bool(kinds["divergence"]))

    def _reader(self, alias: str | None) -> ServerReader | None:
        if alias is None:
            return None
        return ServerReader(self._context, Reference("actor", alias))

    def _read_all(self, resolved: Mapping[str, int]) -> tuple[list[Finding], int]:
        # An id the scenario never named still renders symbolically, so the inverse map
        # covers only the bugs; attachment identities are located by marker, never by id.
        alias_of = {value: key.split(":", 1)[1] for key, value in resolved.items()
                    if key.startswith("bug:")}
        # The insider sees everything the scenario declares; with no insider declared the
        # outsider is the widest reader there is, and check_roles has already reported
        # what that costs. check_reader_keys has proven whichever one this picks has a key.
        reader = self._reader(self._expected.insider or self._expected.outsider)
        if reader is None:
            raise VerifyError("the scenario declares no actor, so nothing can read it "
                              "back; declare at least one actor resource")
        # The outsider reader exists only to prove a private comment is withheld. It
        # costs nothing to build -- the per-bug guard below is what decides whether a
        # read is issued as it -- so a scenario declaring no private comment never pays.
        outsider = self._reader(self._expected.outsider)
        edges = link_edges(self._expected.bugs)
        findings: list[Finding] = []
        executed = 0
        for alias, bug in self._expected.bugs.items():
            bug_id = resolved.get(f"bug:{alias}")
            if bug_id is None:
                # resolve_ids has already refused an incomplete journal, so this is a
                # journal edited by hand rather than an unfinished replay. Say so as a
                # verify failure, not as a KeyError traceback out of the CLI.
                raise VerifyError(
                    f"the journal under this state root resolved no server id for bug "
                    f"{alias!r}; replay the scenario here before verifying it")
            found, ran = self._one_bug(
                bug, bug_id, reader, outsider, alias_of, edges[alias],
                reachable(edges, alias))
            findings += found
            executed += ran
        return findings, executed

    def _comment_findings(self, bug: ExpectedBug, comments: list,
                          emails: Mapping[str, str]) -> list[Finding]:
        """check_comments against the thread the reader was entitled to see.

        With no insider declared, the widest reader is the outsider, who cannot see a
        private comment by construction. Asserting one against their reply would report
        the scenario's own configuration as a divergence, and `check_comment_transport`
        would blame an anonymous read for a thread the reader was never entitled to
        read. `check_roles` has already reported the missing role, once for the scenario
        rather than once per bug.
        """
        if self._expected.insider is None:
            bug = replace(bug, comments=tuple(
                comment for comment in bug.comments if not comment.private))
        else:
            check_comment_transport(bug.alias, bug, comments)
        return check_comments(bug, comments, emails)

    def _links(self, bug: ExpectedBug, reader: ServerReader, bug_id: int,
               depth: int | None = None) -> list:
        """`bug links`, with finding D12 named when a group restriction is why it failed.

        The attribution is established rather than guessed: `_one_bug` has already read
        this same bug through `reader.bug` before reaching here, so a links read that
        reports not-found is reporting it about a bug this actor has just been served.
        `check_comment_transport` draws the same line, on the same kind of evidence.

        A bug declaring no group keeps `ServerReader`'s own message, because there the
        not-found is the ordinary absent-bug case and citing an upstream defect would
        send the reader somewhere the cause is not.

        Only `ReadNotFound` is rewritten. `ServerReader` also raises plain `VerifyError`
        for a reply whose shape it does not recognise, which says nothing about whether
        the bug is visible -- calling that D12 would reintroduce, in the other
        direction, exactly the misattribution this method exists to remove, and would
        keep doing so after bzr#719 is closed.
        """
        try:
            return reader.links(bug_id, depth=depth)
        except ReadNotFound:
            groups = bug.names.get("groups")
            if not groups:
                raise
            raise VerifyError(LINKS_RESTRICTED.format(
                alias=bug.alias, groups=", ".join(sorted(groups)))) from None

    def _one_bug(self, bug: ExpectedBug, bug_id: int, reader: ServerReader,
                 outsider: ServerReader | None, alias_of: Mapping[int, str],
                 edges: frozenset[tuple[str, str, str]],
                 hops: Mapping[str, int]) -> tuple[list[Finding], int]:
        """The six check families on one bug, and how many of them ran.

        Every skip is decided from the fold, never from a reply, so a family is never
        dropped on the strength of what the server happened to return -- and the count
        this returns is the summary's claim that an executed family asserted something.
        """
        emails = self._expected.actor_emails
        observed = reader.bug(bug_id, (*VIEW_FIELDS, *self._expected.custom_field_keys))
        check_hours_readable(bug, observed)
        findings = check_fields(bug, observed, alias_of, emails)
        executed = 1
        if bug.history:
            findings += check_history(bug, reader.history(bug_id), observed, emails)
            executed += 1
        # At an eccentricity of 1 or 0 the direct read already covers the neighbourhood.
        # The skip takes declared_hops with it: a populated one beside an empty walk
        # reports every node absent.
        depth = max(hops.values(), default=0)
        recursive = depth >= 2
        findings += check_links(
            bug.alias, edges, hops if recursive else {}, self._links(bug, reader, bug_id),
            self._links(bug, reader, bug_id, depth) if recursive else [], alias_of)
        executed += 1
        findings += self._comment_findings(bug, reader.comments(bug_id), emails)
        executed += 1
        if outsider is not None and any(c.private for c in bug.comments):
            findings += check_visibility(bug, outsider.comments(bug_id))
            executed += 1
        if bug.attachments:
            attachments = reader.attachments(bug_id)
            # Without an insider the reader was never entitled to a private attachment.
            if self._expected.insider is not None:
                check_attachment_transport(bug, attachments)
            findings += check_attachments(
                bug, attachments, emails, reader.attachment_bytes)
            executed += 1
        return findings, executed
