from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from decimal import Decimal
from types import MappingProxyType

from ..provision.executor import custom_field_name
from ..replay.actions import DEFAULT_MILESTONE, render_attachment_summary
from ..scenario import PlannedEvent, Reference, ValidatedScenario

# containers/bugzilla/checksetup_answers.txt:31 sets $answer{'insidergroup'} = 'admin',
# so only a member of that group reads or writes a private comment. `editbugs` is not a
# proxy for it: stock Bugzilla grants editbugs by userregexp '.*'
# (Bugzilla/Install.pm:134-138), so every account on this image holds one regardless of
# what the scenario declares -- the premise commit 3f3f035 withdrew.
INSIDER_GROUP = "admin"

# bzr history fields whose old_value/new_value chain head to tail, so an ordering can be
# reconstructed from the values instead of from the reply's order.
CHAIN_FIELDS = frozenset(
    {"status", "resolution", "assigned_to", "target_milestone", "summary"})

# Measured at bzr v0.11.0 (issue #78). Bugzilla stores a value over 254 characters as two
# bugs_activity rows, and get_activity joins one actor's same-second rows for one field, in
# no fixed order. A 255-byte summary read back whole, reversed, or as two records, and two
# quick updates read back as one. The attachment's final summary is asserted instead.
DESCRIPTION_CHANGE_UNVERIFIABLE = (
    "Bugzilla splits a long description's history record and merges same-second ones, so "
    "who changed it is not reliably readable; the attachment's final summary is asserted "
    "instead")
IMPLIED_CC_UNVERIFIABLE = (
    "a duplicate marking adds the duplicate's reporter to a restricted bug's CC list only if "
    "they can see it, which is not worked out here, so a cc change that names them has no known "
    "history record; the final CC list is asserted instead")

# For such a component the provisioner names the fixture's admin account
# (_create_component in src/bzr_live/provision/executor.py), which no scenario declares.
DEFAULT_ASSIGNEE_UNVERIFIABLE = (
    "the component declares no default assignee, so who a reset assigns the bug to is not "
    "known; neither the reset nor its history record is checked")

# Declared update field -> the bzr bug view key and bzr history field name it lands in.
_SCALARS: Mapping[str, tuple[str, str]] = {
    "summary": ("summary", "summary"),
    "status": ("status", "status"),
    "resolution": ("resolution", "resolution"),
    "assignee": ("assigned_to", "assigned_to"),
    "milestone": ("target_milestone", "target_milestone"),
    "version": ("version", "version"),
}
# The closed statuses among Bugzilla's stock five; the fixture adds none.
_CLOSED = frozenset({"RESOLVED", "VERIFIED"})
# Declared hours -> the bzr bug view key, also the bzr history field name, they land in.
ESTIMATE_KEY = "estimated_time"
REMAINING_KEY = "remaining_time"
_HOURS = {"estimated_hours": ESTIMATE_KEY, "remaining_hours": REMAINING_KEY}
# Set-valued declared fields that compare by name or email.
_NAME_SETS = ("cc", "keywords", "groups")
# Set-valued declared fields whose members are bug aliases.
_EDGE_SETS = ("depends_on", "blocks")
# The inverse Bugzilla materializes on the other endpoint. dupe_of has no stock inverse:
# `bzr bug view 1` returns no `duplicates` field for the target of a duplicate.
_INVERSE = {"depends_on": "blocks", "blocks": "depends_on"}
_DIRECTION = {"depends_on": "out", "blocks": "in", "dupe_of": "out"}


@dataclass(frozen=True, slots=True)
class ExpectedFlag:
    name: str                       # flag-type alias
    status: str
    requestee: str | None           # actor alias


@dataclass(frozen=True, slots=True)
class ExpectedComment:
    marker: str | None              # None for comment 0, the create description
    author: str                     # actor alias
    private: bool
    text: str | None                # the exact body, for comment 0 only


@dataclass(frozen=True, slots=True)
class ExpectedAttachment:
    alias: str
    bug: str
    marker: str
    author: str                     # actor alias
    summary: str                    # as it should stand after every attachment.update
    content_type: str
    private: bool
    obsolete: bool
    sha256: str


@dataclass(frozen=True, slots=True)
class ExpectedChange:
    actor: str                      # actor alias
    field: str                      # bzr history field name
    # A frozenset for a _NAME_SETS field (the added members, compared as a set against the
    # observed value split on ", "), a string for a scalar, a Decimal for hours, and the number of
    # ids added for an _EDGE_SETS field, whose ids are generated. The representation follows the
    # field, never the rule behind it.
    value: str | frozenset[str] | int | Decimal
    chain: bool
    # What a flag or custom field write took away: the only trace a write that added nothing
    # leaves when Bugzilla joins it to another.
    removed: str | frozenset[str] = ""


@dataclass(frozen=True, slots=True)
class ExpectedBug:
    alias: str
    creator: str
    description: str
    scalars: Mapping[str, str]
    names: Mapping[str, frozenset[str]]
    edges: Mapping[str, frozenset[str]]
    duplicate_of: str | None
    custom_fields: Mapping[str, object]
    flags: tuple[ExpectedFlag, ...]
    comments: tuple[ExpectedComment, ...]
    attachments: tuple[ExpectedAttachment, ...]
    history: tuple[ExpectedChange, ...]
    unverifiable: tuple[tuple[str, str], ...]
    unasserted: frozenset[str]      # bzr bug view keys the server owns, not the scenario


@dataclass(frozen=True, slots=True)
class ExpectedScenario:
    bugs: Mapping[str, ExpectedBug]
    insider: str | None             # actor alias
    outsider: str | None            # actor alias
    custom_field_keys: tuple[str, ...]
    actor_emails: Mapping[str, str]


@dataclass
class _Bug:
    """Mutable fold state for one bug. Frozen into an ExpectedBug at the end."""

    alias: str
    creator: str
    description: str
    scalars: dict[str, str] = field(default_factory=dict)
    names: dict[str, set[str]] = field(default_factory=dict)
    edges: dict[str, set[str]] = field(default_factory=dict)
    duplicate_of: str | None = None
    custom_fields: dict[str, object] = field(default_factory=dict)
    flags: list[ExpectedFlag] = field(default_factory=list)
    comments: list[ExpectedComment] = field(default_factory=list)
    attachments: list[ExpectedAttachment] = field(default_factory=list)
    history: list[ExpectedChange] = field(default_factory=list)
    unverifiable: list[tuple[str, str]] = field(default_factory=list)
    unasserted: set[str] = field(default_factory=set)
    # Emails Bugzilla put on the CC list itself, for a duplicate marking or a flag request, and
    # whether that is certain.
    # Kept out of `names`, whose members check_fields asserts.
    implied_cc: dict[str, bool] = field(default_factory=dict)
    # What Bugzilla gives a new bug, by bzr bug view key, where a scenario can declare the same
    # value. Kept out of `scalars`, which check_fields asserts. Every reporter here has editbugs,
    # so the status is CONFIRMED.
    defaults: dict[str, str] = field(default_factory=lambda: {
        "status": "CONFIRMED", "target_milestone": DEFAULT_MILESTONE})


def _project(value: Reference, emails: Mapping[str, str]) -> str:
    """A declared reference as the string bzr reads back: an email for an actor."""
    return emails[value.name] if value.kind == "actor" else value.name


def _bug_of(event: PlannedEvent, values: Mapping[str, object],
            bugs: dict[str, _Bug],
            attachments: Mapping[str, ExpectedAttachment]) -> _Bug:
    """The bug an event's postcondition targets, by alias.

    `expected_postcondition["target"]` is a bug reference for every action except
    bug.attach and attachment.update, where it is the attachment
    (`src/bzr_live/scenario/journal.py:330`). bug.attach declares its bug in `values`;
    attachment.update reaches it through the attachment registered by the attach event.
    """
    target = event.expected_postcondition["target"]
    if target.kind == "bug":
        return bugs[target.name]
    if event.action == "bug.attach":
        return bugs[values["bug"].name]
    return bugs[attachments[target.name].bug]


def _create(event: PlannedEvent, values: Mapping[str, object], bugs: dict[str, _Bug],
            attachments: dict[str, ExpectedAttachment],
            emails: Mapping[str, str]) -> None:
    bug = _Bug(event.creates.name, event.actor.name, values["description"])
    bug.scalars["summary"] = values["summary"]
    for key, view_key in (("product", "product"), ("component", "component"),
                          ("version", "version"), ("milestone", "target_milestone"),
                          ("assignee", "assigned_to")):
        if values[key] is not None:
            bug.scalars[view_key] = _project(values[key], emails)
    if values["estimated_hours"] is not None:
        # run_create_validators in Bugzilla/Bug.pm copies the estimate over the remaining time.
        # check_supported refuses the one declared remaining time that would change.
        bug.scalars[ESTIMATE_KEY] = bug.scalars[REMAINING_KEY] = values["estimated_hours"]
    if values["remaining_hours"] is not None:
        bug.scalars[REMAINING_KEY] = values["remaining_hours"]
    for assignment in values["custom_fields"]:
        raw = assignment["value"]
        bug.custom_fields[custom_field_name(assignment["field"].name)] = (
            frozenset(raw) if isinstance(raw, tuple) else raw)
    for key in _NAME_SETS:
        if values[key]:
            bug.names[key] = {_project(ref, emails) for ref in values[key]}
    bugs[bug.alias] = bug
    for key in _EDGE_SETS:
        if values[key]:
            _link(bug, key, {ref.name for ref in values[key]}, bugs)
    # Bugzilla writes no bugs_activity row for a creation, so create contributes no
    # ExpectedChange -- only the state the later events fold on top of.
    bug.comments.append(ExpectedComment(None, bug.creator, False, bug.description))


def _link(bug: _Bug, key: str, declared: set[str], bugs: dict[str, _Bug]) -> int:
    """Replace one edge set, maintaining the inverse Bugzilla writes on each endpoint.

    Returns the number of edges added.
    """
    current = bug.edges.get(key, set())
    for other in current - declared:
        bugs[other].edges.get(_INVERSE[key], set()).discard(bug.alias)
    for other in declared - current:
        bugs[other].edges.setdefault(_INVERSE[key], set()).add(bug.alias)
    bug.edges[key] = declared
    return len(declared - current)


def _update_scalar(bug: _Bug, actor: str, key: str, raw: object,
                   emails: Mapping[str, str]) -> None:
    view_key, history_field = _SCALARS[key]
    value = _project(raw, emails) if isinstance(raw, Reference) else raw
    default = bug.defaults.get(view_key)
    if raw is None:
        # Bugzilla resets to the component's default assignee, or to the default milestone,
        # and records that value. Only an assignee can have no known default.
        if default is None:
            bug.scalars.pop(view_key, None)
            _waive(bug, view_key, DEFAULT_ASSIGNEE_UNVERIFIABLE)
            return
        value = default
    held = bug.scalars.get(view_key) or default
    bug.scalars[view_key] = value
    # Bugzilla writes no row for a value that does not change.
    if value != held:
        bug.history.append(ExpectedChange(
            actor, history_field, value, history_field in CHAIN_FIELDS))


def _update_names(bug: _Bug, actor: str, key: str, raw: object,
                  emails: Mapping[str, str]) -> None:
    declared = {_project(ref, emails) for ref in raw}
    held = bug.names.get(key, set())
    bug.names[key] = declared
    if key == "cc":
        implied, bug.implied_cc = bug.implied_cc, {}
        held = held | {email for email, certain in implied.items() if certain}
        if (declared - held) & implied.keys():
            _waive(bug, key, IMPLIED_CC_UNVERIFIABLE)
            return
    added = declared - held
    # One record per field per event, not one per member: Bugzilla comma-joins the added
    # members into a single bugs_activity row, and nothing establishes the join order.
    if added:
        bug.history.append(ExpectedChange(actor, key, frozenset(added), False))


def _update_edges(bug: _Bug, actor: str, key: str, raw: object,
                  bugs: dict[str, _Bug]) -> None:
    if added := _link(bug, key, {ref.name for ref in raw}, bugs):
        # The history value is a comma-joined list of generated bug ids, so no assertion
        # can rest on more than their number; check_links proves the edge itself.
        bug.history.append(ExpectedChange(actor, key, added, False))


def _set_hours(bug: _Bug, actor: str, key: str, hours: str) -> None:
    """Set an estimate or remaining time, both 0 on a new bug, with the row a change writes."""
    changed = Decimal(hours) != Decimal(bug.scalars.get(key, "0"))
    bug.scalars[key] = hours
    if changed:
        bug.history.append(ExpectedChange(actor, key, Decimal(hours), False))


def _zeroes_remaining(bug: _Bug, values: Mapping[str, object]) -> bool:
    """Whether an update makes Bugzilla set the remaining time to 0.

    set_bug_status in Bugzilla/Bug.pm does so for a closed status the bug does not hold, and
    set_dup_id reaches it only on a bug that is not a duplicate yet. Both run after a remaining
    time in the same update is set, so the 0 wins.
    """
    status = values.get("status")
    return (status in _CLOSED and status != bug.scalars.get("status", bug.defaults["status"])
            or "duplicate_of" in values and bug.scalars.get("resolution") != "DUPLICATE")


def _waive(bug: _Bug, key: str, reason: str) -> None:
    if (key, reason) not in bug.unverifiable:
        bug.unverifiable.append((key, reason))


def _imply_cc(duplicate: _Bug, target: _Bug, emails: Mapping[str, str]) -> None:
    """Put a new duplicate's reporter on the target's CC list, as Bugzilla does.

    _check_dup_id in Bugzilla/Bug.pm at 644c66f4 skips a repeated marking, a reporter who also
    filed the target, and one who cannot see it. Anyone can see a bug that is in no group.
    """
    if duplicate.duplicate_of != target.alias and duplicate.creator != target.creator:
        email = emails[duplicate.creator]
        target.implied_cc[email] = (
            target.implied_cc.get(email, False) or not target.names.get("groups"))


def _update_other(bug: _Bug, key: str, raw: object, declared: Mapping[str, object],
                  bugs: dict[str, _Bug], emails: Mapping[str, str]) -> None:
    """The declared update keys that are neither a scalar, hours, a name set, nor an edge set.

    A key the contract gains needs an arm here or in one of those tables. Without one the
    verifier would confirm a bug on a field it never checked.
    """
    if key == "duplicate_of":
        _imply_cc(bug, bugs[raw.name], emails)
        bug.duplicate_of = raw.name
        # Bugzilla drives both itself on a duplicate (finding G5), and writes no dupe_of
        # activity row, so neither is the scenario's to claim.
        if "status" not in declared:
            # set_dup_id in Bugzilla/Bug.pm leaves a bug that is already a duplicate as it is.
            if bug.scalars.get("resolution") != "DUPLICATE":
                bug.scalars.update(status="RESOLVED", resolution="DUPLICATE")
            bug.unasserted.update({"status", "resolution"})


def _update(event: PlannedEvent, values: Mapping[str, object], bugs: dict[str, _Bug],
            attachments: dict[str, ExpectedAttachment],
            emails: Mapping[str, str]) -> None:
    bug = _bug_of(event, values, bugs, attachments)
    actor = event.actor.name
    zeroed = _zeroes_remaining(bug, values)
    for key, raw in values.items():
        if key in _SCALARS:
            _update_scalar(bug, actor, key, raw, emails)
        elif key in _HOURS:
            _set_hours(bug, actor, _HOURS[key],
                       "0" if zeroed and key == "remaining_hours" else raw)
        elif key in _NAME_SETS:
            _update_names(bug, actor, key, raw, emails)
        elif key in _EDGE_SETS:
            _update_edges(bug, actor, key, raw, bugs)
        else:
            _update_other(bug, key, raw, values, bugs, emails)
    if zeroed and REMAINING_KEY in bug.scalars:
        _set_hours(bug, actor, REMAINING_KEY, "0")
    # A status or resolution declared after a duplicate marking is the scenario's again.
    bug.unasserted.difference_update(values)
    reopened = "status" in values and values["status"] not in _CLOSED
    if reopened and "resolution" not in values:
        # Bugzilla clears the resolution on a transition to an open status only.
        bug.scalars.pop("resolution", None)
    if reopened or values.get("resolution", "DUPLICATE") != "DUPLICATE":
        # Leaving the DUPLICATE resolution clears the duplicate link with it.
        bug.duplicate_of = None


def _comment(event: PlannedEvent, values: Mapping[str, object], bugs: dict[str, _Bug],
             attachments: dict[str, ExpectedAttachment],
             emails: Mapping[str, str]) -> None:
    bug = _bug_of(event, values, bugs, attachments)
    bug.comments.append(ExpectedComment(
        event.reconciliation_marker, event.actor.name, values["private"], None))


def _worktime(event: PlannedEvent, values: Mapping[str, object], bugs: dict[str, _Bug],
              attachments: dict[str, ExpectedAttachment],
              emails: Mapping[str, str]) -> None:
    bug = _bug_of(event, values, bugs, attachments)
    bug.comments.append(ExpectedComment(
        event.reconciliation_marker, event.actor.name, False, None))
    hours = Decimal(values["hours"])
    if hours:
        bug.history.append(ExpectedChange(event.actor.name, "work_time", hours, False))
    # add_comment in Bugzilla/Bug.pm takes logged hours off the remaining time, down to 0.
    left = Decimal(bug.scalars.get(REMAINING_KEY, "0")) - hours
    _set_hours(bug, event.actor.name, REMAINING_KEY, str(max(left, Decimal(0))))


def _attach(event: PlannedEvent, values: Mapping[str, object], bugs: dict[str, _Bug],
            attachments: dict[str, ExpectedAttachment],
            emails: Mapping[str, str]) -> None:
    bug = _bug_of(event, values, bugs, attachments)
    attachment = ExpectedAttachment(
        alias=event.creates.name,
        bug=bug.alias,
        marker=event.reconciliation_marker,
        author=event.actor.name,
        summary=render_attachment_summary(
            values["description"], event.reconciliation_marker, values["asset_sha256"]),
        content_type=values["content_type"],
        private=values["private"],
        obsolete=False,
        sha256=values["asset_sha256"])
    attachments[attachment.alias] = attachment
    bug.attachments.append(attachment)


def _attachment_update(event: PlannedEvent, values: Mapping[str, object],
                       bugs: dict[str, _Bug],
                       attachments: dict[str, ExpectedAttachment],
                       emails: Mapping[str, str]) -> None:
    current = attachments[values["attachment"].name]
    summary = current.summary
    if "description" in values:
        summary = render_attachment_summary(
            values["description"], current.marker, current.sha256)
    updated = replace(current, obsolete=values["obsolete"], summary=summary)
    attachments[current.alias] = updated
    bug = bugs[current.bug]
    bug.attachments[bug.attachments.index(current)] = updated
    # Bugzilla writes one row per column whose value changed, and none for the others.
    if updated.obsolete != current.obsolete:
        bug.history.append(ExpectedChange(
            event.actor.name, "attachments.isobsolete",
            "1" if updated.obsolete else "0", False))
    row = ("attachments.description", DESCRIPTION_CHANGE_UNVERIFIABLE)
    if updated.summary != current.summary and row not in bug.unverifiable:
        bug.unverifiable.append(row)


def _custom(event: PlannedEvent, values: Mapping[str, object], bugs: dict[str, _Bug],
            attachments: dict[str, ExpectedAttachment],
            emails: Mapping[str, str]) -> None:
    bug = _bug_of(event, values, bugs, attachments)
    for assignment in values["values"]:
        name = custom_field_name(assignment["field"].name)
        raw = assignment["value"]
        value = raw
        if isinstance(raw, tuple):
            held = bug.custom_fields.get(name, frozenset())
            bug.custom_fields[name] = frozenset(raw)
            if held == bug.custom_fields[name]:
                continue
            # Bugzilla records the added members only, in the order the write sent them,
            # so a write that only removes members has an empty new value.
            value = ", ".join(member for member in raw if member not in held)
            removed = held - bug.custom_fields[name]
        else:
            # An unset text field reads "", and an unset select a value no scenario can declare.
            removed = bug.custom_fields.get(name, "")
            bug.custom_fields[name] = raw
            if raw == removed:
                continue
        bug.history.append(ExpectedChange(event.actor.name, name, value, False, removed))


def _flag_text(flag: ExpectedFlag, emails: Mapping[str, str]) -> str:
    requestee = "" if flag.requestee is None else f"({emails[flag.requestee]})"
    return f"{flag.name}{flag.status}{requestee}"


def _flag(event: PlannedEvent, values: Mapping[str, object], bugs: dict[str, _Bug],
          attachments: dict[str, ExpectedAttachment],
          emails: Mapping[str, str]) -> None:
    bug = _bug_of(event, values, bugs, attachments)
    actor = event.actor.name
    name = values["flag_type"].name
    status = values["status"]
    requestee = None if values["requestee"] is None else values["requestee"].name
    declared = ExpectedFlag(name, status, requestee)
    held = next((flag for flag in bug.flags if flag.name == name and flag.status != "X"), None)
    if declared == held:
        # Bugzilla writes nothing when neither the status nor the requestee changes.
        return
    # A clear stays as an "X" entry, so that check_fields asserts the flag is gone.
    bug.flags[:] = [flag for flag in bug.flags if flag.name != name] + [declared]
    removed = "" if held is None else _flag_text(held, emails)
    if status == "X":
        # Bugzilla records a clear as a removal, and nothing when no flag was set.
        if held is not None:
            bug.history.append(ExpectedChange(actor, "flagtypes.name", "", False, removed))
        return
    if requestee is not None:
        # Bugzilla puts a requestee on the CC list. Modelled so that a later `cc`
        # declaration's delta matches the one BugUpdateHandler.build computes against
        # live server state. ADR 0008 excludes asserting the entry itself, so it stays
        # out of `names` and emits no ExpectedChange.
        bug.implied_cc[emails[requestee]] = True
    bug.history.append(ExpectedChange(
        actor, "flagtypes.name", _flag_text(declared, emails), False, removed))


_HANDLERS = {
    "bug.create": _create, "bug.update": _update, "bug.comment": _comment,
    "bug.attach": _attach, "bug.worktime": _worktime,
    "bug.custom-field-set": _custom, "bug.flag": _flag,
    "attachment.update": _attachment_update,
}


def _apply(event: PlannedEvent, bugs: dict[str, _Bug],
           attachments: dict[str, ExpectedAttachment],
           emails: Mapping[str, str]) -> None:
    _HANDLERS[event.action](
        event, event.expected_postcondition["values"], bugs, attachments, emails)


def _freeze(bug: _Bug) -> ExpectedBug:
    return ExpectedBug(
        alias=bug.alias,
        creator=bug.creator,
        description=bug.description,
        scalars=MappingProxyType(dict(bug.scalars)),
        names=MappingProxyType(
            {key: frozenset(value) for key, value in bug.names.items()}),
        edges=MappingProxyType(
            {key: frozenset(value) for key, value in bug.edges.items()}),
        duplicate_of=bug.duplicate_of,
        custom_fields=MappingProxyType(dict(bug.custom_fields)),
        flags=tuple(bug.flags),
        comments=tuple(bug.comments),
        attachments=tuple(bug.attachments),
        history=tuple(bug.history),
        unverifiable=tuple(bug.unverifiable),
        unasserted=frozenset(bug.unasserted))


def _reader(scenario: ValidatedScenario, *, inside: bool) -> str | None:
    for resource in scenario.resources:
        if resource.kind != "actor":
            continue
        groups = {ref.name for ref in resource.data.get("groups") or ()}
        if (INSIDER_GROUP in groups) is inside:
            return resource.name
    return None


def fold(scenario: ValidatedScenario) -> ExpectedScenario:
    """Fold a scenario's events, in declaration order, into its expected end state."""
    emails = {
        resource.name: resource.data["email"]
        for resource in scenario.resources if resource.kind == "actor"}
    owners = {
        resource.name: resource.data["default_assignee"]
        for resource in scenario.resources if resource.kind == "component"}
    # Every bug starts with each declared bug flag type absent, so check_fields reports one the
    # scenario never sets there (issue #118). `bzr bug view` returns no attachment flags.
    unset = [
        ExpectedFlag(resource.name, "X", None) for resource in scenario.resources
        if resource.kind == "flag-type" and resource.data["target"] == "bug"]
    bugs: dict[str, _Bug] = {}
    attachments: dict[str, ExpectedAttachment] = {}
    for event in scenario.events:
        _apply(event, bugs, attachments, emails)
        if event.action == "bug.create":
            bugs[event.creates.name].flags.extend(unset)
            owner = owners[event.expected_postcondition["values"]["component"].name]
            if owner is not None:
                bugs[event.creates.name].defaults["assigned_to"] = emails[owner.name]
    return ExpectedScenario(
        bugs=MappingProxyType({alias: _freeze(bug) for alias, bug in bugs.items()}),
        insider=_reader(scenario, inside=True),
        outsider=_reader(scenario, inside=False),
        custom_field_keys=tuple(sorted(
            custom_field_name(resource.name) for resource in scenario.resources
            if resource.kind == "custom-field")),
        actor_emails=MappingProxyType(emails))


def link_edges(
        bugs: Mapping[str, ExpectedBug]) -> dict[str, frozenset[tuple[str, str, str]]]:
    """alias -> {(other alias, bzr relation, bzr direction)} for the declared graph."""
    out: dict[str, set[tuple[str, str, str]]] = {alias: set() for alias in bugs}
    for alias, bug in bugs.items():
        for relation in _EDGE_SETS:
            for other in bug.edges.get(relation, frozenset()):
                out[alias].add((other, relation, _DIRECTION[relation]))
        if bug.duplicate_of is not None:
            out[alias].add((bug.duplicate_of, "dupe_of", _DIRECTION["dupe_of"]))
    return {alias: frozenset(edges) for alias, edges in out.items()}


def reachable(edges: Mapping[str, frozenset[tuple[str, str, str]]],
              root: str) -> dict[str, int]:
    """Hop distance from `root` to every bug reachable through the declared edges."""
    hops: dict[str, int] = {}
    frontier = [root]
    seen = {root}
    depth = 0
    while frontier:
        depth += 1
        following: list[str] = []
        for alias in frontier:
            for other, _relation, _direction in sorted(edges.get(alias, frozenset())):
                if other in seen:
                    continue
                seen.add(other)
                hops[other] = depth
                following.append(other)
        frontier = following
    return hops
