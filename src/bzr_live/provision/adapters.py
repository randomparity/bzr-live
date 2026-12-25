from __future__ import annotations

import hashlib
import json
import os
import subprocess
import urllib.error
import urllib.request


class ProvisionError(Exception):
    """Actionable provisioning failure; str(exc) is the operator-facing message."""


class KeyRejectedError(ProvisionError):
    """bzr reported that Bugzilla did not accept the API key for the login."""


# Resource kind -> mutation boundary. Fixed by issue #4's implementation boundaries.
# A group's optional product-control mapping is a bridge sub-step of a "bzr" kind
# (ADR 0013); the table records each kind's own boundary, not its sub-steps.
BOUNDARIES: dict[str, str] = {
    "group": "bzr",
    "actor": "bzr",
    "product": "bzr",
    "component": "bzr",
    "version": "bridge",
    "milestone": "bridge",
    "custom-field": "bridge",
    "keyword": "bridge",
    "flag-type": "bridge",
}

# Per-bug custom-field assignment is the sole stock-REST operation (journal boundary
# vocabulary, ADR 0002).
BUG_CUSTOM_FIELD_BOUNDARY = "bugzilla-rest-custom-field"


def compose_project_name(root: str) -> str:
    """Derive the compose project name exactly as scripts/lifecycle does.

    `root` must already be the physical path (os.path.realpath), matching the
    script's `pwd -P`.
    """
    return "bzr-live-" + hashlib.sha256(root.encode("utf-8")).hexdigest()[:12]


_KEY_ENV = "BZR_LIVE_API_KEY"

# Bugzilla per-resource fault codes. 51/105/106 are provisioning's not-found set; a bug
# lookup answers 100 (invalid alias) or 101 (invalid ID) when the bug is not there, and 102
# when the caller may not see it, which is deliberately NOT absence — see ADR 0006.
_NOT_FOUND_CODES = frozenset({51, 105, 106})
BUG_ABSENT_CODES = frozenset({100, 101})

# docker compose's messages when the exec target does not exist. Matching them maps
# a wrong --project-root to an actionable message instead of a generic failure.
_NO_CONTAINER_MARKERS = ("is not running", "no such service", "no container found")


def _structured_error(stderr: str) -> dict:
    """bzr's `--json` error object off stderr's last JSON line, or {} without one."""
    for line in reversed(stderr.strip().splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            continue
        error = parsed.get("error") if isinstance(parsed, dict) else None
        if isinstance(error, dict):
            return error
    return {}


def _key_rejected(error: dict) -> bool:
    """Whether bzr's error is the one it gives for an API key Bugzilla refused.

    Exit 9 with type `auth` is not enough: bzr v0.11.0 also gives it when every request
    gets an HTTP error or a reply is not JSON, and only the message differs. A wrong
    admin email, a wrong URL path, or an HTTP error from rest/valid_login alone cannot be
    told apart from a refused key, so callers must not rule those out.
    """
    message = str(error.get("message"))
    return (error.get("type") == "auth"
            and "rest/valid_login did not confirm your credentials" in message
            and "malformed auth probe" not in message)


def _payload(raw: bytes, context: str) -> object:
    """The `data` of bzr's `--json` success envelope; a reply without the envelope raises.

    bzr's schemas/envelope.json requires both fields on every success reply. Accepting a
    bare payload would hide a client that stopped sending them (issue #116).
    """
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ProvisionError(f"{context}: reply was not JSON") from None
    present = value if isinstance(value, dict) else {}
    missing = [field for field in ("schema_version", "data") if field not in present]
    if missing:
        raise ProvisionError(
            f"{context}: success reply is missing {' and '.join(missing)}")
    return value["data"]


class BzrClient:
    """Stateless bzr subprocess seam. The key rides the environment, never argv."""

    def __init__(self, bzr_path: str, base_url: str, api_key: str,
                 admin_email: str, run=subprocess.run) -> None:
        self._bzr = bzr_path
        self._base_url = base_url
        self._api_key = api_key
        # The pinned Bugzilla has no rest/whoami; bzr's identity fallback
        # (rest/valid_login) needs the login email, passed via --server-email.
        self._admin_email = admin_email
        self._run = run

    def _invoke(self, args: list[str], positionals: list[str] | None):
        argv = [self._bzr, "--json", "--server-url", self._base_url,
                "--server-api-key-env", _KEY_ENV,
                "--server-email", self._admin_email, *args]
        if positionals:
            argv += ["--", *positionals]
        env = dict(os.environ)
        env[_KEY_ENV] = self._api_key
        try:
            return self._run(argv, capture_output=True, env=env, shell=False)
        except OSError as exc:
            raise ProvisionError(
                f"cannot run bzr binary {self._bzr!r} ({exc}); point --bzr at a "
                "bzr executable") from None

    def read(self, args: list[str], positionals: list[str] | None = None, *,
             absent_codes: frozenset[int] = _NOT_FOUND_CODES):
        """A `not_found` exit 2, or an exit 4 with an `absent_codes` API code, is absent.

        Exit status alone does not say not-found: clap also exits 2 for a usage error,
        with plain text on stderr even under --json. That is an argument this repository
        built wrong, so it raises with bzr's message (issue #68, measured at v0.11.0).

        Live-verified: a missing object is a server-side API error (exit 4)
        whose structured code rides stderr's last line. 51 (object), 105
        (unknown component), and 106 (unknown/inaccessible product) are the
        not-found codes at the pinned Bugzilla (WebService/Constants.pm), and
        stay the default so provisioning is unchanged. A bug lookup passes
        BUG_ABSENT_CODES instead.
        """
        done = self._invoke(args, positionals)
        if done.returncode == 0:
            return _payload(done.stdout, f"bzr {' '.join(args)}")
        stderr = done.stderr.decode("utf-8", "replace")
        error = _structured_error(stderr)
        if done.returncode == 2 and error.get("type") == "not_found":
            return None
        if done.returncode == 4 and error.get("api_code") in absent_codes:
            return None
        failure = KeyRejectedError if _key_rejected(error) else ProvisionError
        raise failure(
            f"bzr boundary failure (exit {done.returncode}) running "
            f"{' '.join(args)}: {stderr.strip()}")

    def read_bytes(self, args: list[str], positionals: list[str] | None = None) -> bytes:
        """The stdout of a command that writes file content, exactly as bzr wrote it.

        Every nonzero exit raises, not-found included, so an empty result is empty content.
        """
        done = self._invoke(args, positionals)
        if done.returncode != 0:
            raise ProvisionError(
                f"bzr boundary failure (exit {done.returncode}) running "
                f"{' '.join(args)}: {done.stderr.decode('utf-8', 'replace').strip()}")
        return done.stdout

    def write(self, args: list[str], positionals: list[str] | None = None):
        done = self._invoke(args, positionals)
        if done.returncode != 0:
            raise ProvisionError(
                f"bzr boundary failure (exit {done.returncode}) running "
                f"{' '.join(args)}: {done.stderr.decode('utf-8', 'replace').strip()}")
        return _payload(done.stdout, f"bzr {' '.join(args)}")

    def whoami(self) -> str:
        payload = self.read(["whoami"])
        if payload is None:
            raise ProvisionError("bzr whoami reported not-found; fixture unreachable")
        for key in ("name", "login", "email"):
            value = payload.get(key) if isinstance(payload, dict) else None
            if isinstance(value, str) and value:
                return value
        raise ProvisionError("bzr whoami reply carried no login")


class BridgeClient:
    """Fixed-operation container-local Perl bridge over docker compose exec."""

    OPERATIONS = frozenset({
        "create-version", "create-milestone", "create-custom-field",
        "create-keyword", "create-flag-type", "create-api-key",
        "get-custom-field", "get-keyword", "get-flag-type",
        "set-group-control", "get-group-control", "set-search-policy",
    })
    SEARCH_POLICIES = ("permissive", "restrictive")

    def __init__(self, argv_prefix: list[str], project: str,
                 run=subprocess.run) -> None:
        self._prefix = list(argv_prefix)
        self._project = project
        self._run = run

    def call(self, operation: str, payload: dict) -> object:
        if operation not in self.OPERATIONS:
            raise ProvisionError(f"bridge operation {operation!r} is not allowlisted")
        try:
            done = self._run(
                [*self._prefix, operation],
                input=json.dumps(payload).encode("utf-8"),
                capture_output=True, shell=False,
            )
        except OSError as exc:
            raise ProvisionError(
                f"cannot run {self._prefix[0]!r} ({exc}); the bridge needs docker "
                "compose on PATH") from None
        stderr = done.stderr.decode("utf-8", "replace")
        if any(marker in stderr.lower() for marker in _NO_CONTAINER_MARKERS):
            raise ProvisionError(
                f"bridge cannot reach the fixture: compose project {self._project} has "
                "no running bugzilla container. Pass --project-root <checkout root> "
                "(or run from the checkout) so the derived project matches make up.")
        secret = operation == "create-api-key"
        if done.returncode not in (0, 1):
            detail = "" if secret else f": {stderr.strip()}"
            raise ProvisionError(
                f"bridge boundary failure (exit {done.returncode}) in {operation}{detail}")
        try:
            reply = json.loads(done.stdout.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            detail = "" if secret else f": {stderr.strip()}"
            raise ProvisionError(
                f"bridge reply for {operation} was not JSON{detail}") from None
        if not isinstance(reply, dict) or "ok" not in reply:
            raise ProvisionError(f"bridge reply for {operation} was malformed")
        if not reply["ok"]:
            if secret:
                # never echo any part of a create-api-key reply (spec: failure modes)
                raise ProvisionError(
                    "bridge create-api-key failed; check the fixture and rerun")
            raise ProvisionError(
                f"bridge {operation} failed: {reply.get('error', 'unknown')}")
        return reply.get("result")

    def set_search_policy(self, policy: str) -> None:
        """Choose whether Bugzilla accepts a search without criteria (ADR 0017)."""
        if policy not in self.SEARCH_POLICIES:
            raise ProvisionError(
                f"unknown search policy {policy!r}; use one of: "
                f"{', '.join(self.SEARCH_POLICIES)}")
        reply = self.call("set-search-policy", {"policy": policy})
        if reply != {"policy": policy}:
            raise ProvisionError(
                f"bridge did not confirm the {policy} search policy: {reply!r}")


def assign_bug_custom_fields(base_url: str, api_key: str, bug_id: int,
                             values: dict, opener=urllib.request.urlopen) -> object:
    """The sole stock-REST operation: per-bug custom-field assignment.

    The key rides the JSON body (`api_key` param) — the pinned Bugzilla has no auth
    header, and a query-string key would land in the container's access log.
    """
    if not isinstance(bug_id, int) or isinstance(bug_id, bool):
        raise ProvisionError("bug id must be an integer")
    body = dict(values)
    body["api_key"] = api_key
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/rest/bug/{bug_id}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="PUT",
    )
    try:
        with opener(request) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        # Bugzilla returns error bodies with 4xx/5xx; read the body, never the key.
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise ProvisionError(
            f"REST custom-field assignment failed (HTTP {exc.code}): {detail}") from None
    except urllib.error.URLError as exc:
        raise ProvisionError(
            f"REST custom-field assignment failed: {exc.reason}") from None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ProvisionError("REST custom-field reply was not JSON") from None
    if isinstance(payload, dict) and payload.get("error"):
        raise ProvisionError(
            f"REST custom-field assignment failed: {payload.get('message', 'unknown')}")
    return payload
