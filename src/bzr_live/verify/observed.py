from __future__ import annotations

from collections.abc import Sequence

from ..provision.adapters import BUG_ABSENT_CODES, ProvisionError
from ..replay.context import ReplayContext
from ..scenario import Reference
from . import ReadNotFound, VerifyError

# bzr's own ceiling on a recursive link walk (src/types/bug/links.rs at v0.11.0). Above it the
# walk truncates and warns on stderr, which BzrClient.read discards on exit 0, so the
# bound is checked against the declared graph rather than trusted at read time.
LINKS_MAX_NODES = 1000

# bzr's ceiling on --depth, declared by clap as `value_parser!(u32).range(1..=10)` on
# LinksArgs::depth (src/cli/bug/links.rs at v0.11.0). Above it bzr rejects the
# argument as a usage error, which BzrClient.read raises rather than reading as absent.
# Bounded against the declared graph before any read, so the refusal names the bug whose
# graph is too deep; measured at v0.11.0 (2026-12-24): `bug links --recursive --depth=11 -- 1`
# exits 2 with "11 is not in 1..=10".
LINKS_MAX_DEPTH = 10

# The explicit field list every bug read requests. Without it `bzr bug view` omits every
# cf_* field; with it, `bug view 1 --fields id,summary,cf_risk` returns them. Requesting
# a field bzr does not know costs only a stderr warning, so the list stays declarative.
# groups and the two time fields need bzr a7f6ab70 or later (PR #646, closing bzr#641; first
# released in v0.9.0); below that they warn and are dropped, which is finding D3.
VIEW_FIELDS = (
    "id", "summary", "status", "resolution", "dupe_of", "product", "component",
    "version", "assigned_to", "keywords", "blocks", "depends_on", "cc",
    "target_milestone", "flags", "groups", "estimated_time", "remaining_time",
)

# Every read below uses bzr's default API mode, which is rest on this fixture (Bugzilla 5.2+), so
# a run covers the reads bzr makes by default and can show a defect in one of them (issue #145).
# The other modes compared return the same checked values. Over the 20 smoke bugs at v0.11.0
# (2026-12-24), `bug view` and `bug links` are byte-identical under `--api hybrid`, and
# `bug history` returns the same rows. Its same-second rows come back in no fixed order, even
# from two identical default reads. At v0.11.0 and 0381ad21 (2026-12-25), under rest, hybrid
# and xmlrpc, `comment list` returns the same comments and private marks, apart from two
# leading newlines in one Bugzilla notice, and the attachment reads return the same
# attachments and bytes. Findings D8 and D9 say why an older bzr needed `--api hybrid`.


class ServerReader:
    """The six bzr read paths a verification needs, as one actor."""

    def __init__(self, context: ReplayContext, actor: Reference) -> None:
        self._client = context.client(actor)
        self._actor = actor.name

    def _object(self, args, positionals, absent_codes) -> object:
        payload = self._client.read(args, positionals=positionals,
                                    absent_codes=absent_codes)
        if payload is None:
            # ReadNotFound, not a bare VerifyError: a caller that can explain why an
            # object was not found must be able to select this case without also
            # catching the unrecognised-shape refusals below, which say nothing about
            # whether the object exists.
            raise ReadNotFound(
                f"{' '.join(args)} {' '.join(positionals)} as {self._actor} reported "
                "not-found; the journal names a bug the fixture does not hold")
        return payload

    def bug(self, bug_id: int, fields: Sequence[str]) -> dict:
        payload = self._object(
            ["bug", "view", f"--fields={','.join(fields)}"], [str(bug_id)],
            BUG_ABSENT_CODES)
        if not isinstance(payload, dict) or "id" not in payload:
            raise VerifyError(f"bzr bug view {bug_id} returned an unrecognised shape")
        return payload

    def _list(self, args: list[str], bug_id: int) -> list:
        payload = self._object(args, [str(bug_id)], frozenset())
        if not isinstance(payload, list):
            raise VerifyError(
                f"bzr {' '.join(args)} {bug_id} returned an unrecognised shape")
        return payload

    def history(self, bug_id: int) -> list:
        return self._list(["bug", "history"], bug_id)

    def links(self, bug_id: int, depth: int | None = None) -> list:
        args = ["bug", "links"]
        if depth is not None:
            args += ["--recursive", f"--depth={depth}"]
        return self._list(args, bug_id)

    def comments(self, bug_id: int) -> list:
        return self._list(["comment", "list"], bug_id)

    def attachments(self, bug_id: int) -> list:
        return self._list(["attachment", "list"], bug_id)

    def attachment_bytes(self, attachment_id: object) -> bytes:
        try:
            return self._client.read_bytes(
                ["attachment", "download", "--out=-"], [str(attachment_id)])
        except ProvisionError as exc:
            raise VerifyError(
                f"attachment {attachment_id} could not be downloaded as {self._actor}, so "
                f"its content is unchecked: {exc}") from exc
