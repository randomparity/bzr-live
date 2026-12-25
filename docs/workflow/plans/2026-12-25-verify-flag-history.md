# Plan: repeated flags, same-second history and failed flag clears (issue #103)

Goal: `verify` answers correctly for the three cases in the
[spec](../specs/2026-12-25-verify-flag-history-design.md).
Architecture: `verify/expected.py` folds the declared events into expected flags and changes;
`verify/checks.py` compares them with one history reply. Ownership does not change.
Tech stack: Python 3.11+, standard library only.

Expected implementation size: 230–330 changed lines (M) — `expected.py` ~70, `checks.py` ~90, tests ~120, ADR ~10

## Global Constraints

- No runtime dependency. Lines at most 100 characters. Comments state what is not obvious.
- No change to the scenario format or the committed scenarios.
- Branch `feat/verify-flag-history-103`, base `main`. Guardrails: `make test`, `make check`, each
  under the shared suite lock.
- Rollback: revert the commit; nothing is persisted.

## Task 1: fold and check

Files: `src/bzr_live/verify/expected.py`, `src/bzr_live/verify/checks.py`,
`tests/test_verify_expected.py`, `tests/test_verify_checks.py`, `docs/adr/0008-*.md`.
The two halves share `ExpectedChange`, so they land together.

**Interfaces.** `check_history(bug, records, observed_fields, emails)` keeps its signature;
`runner.py` calls it when `bug.history` is not empty.

```python
@dataclass(frozen=True, slots=True)
class ExpectedChange:
    actor: str
    field: str
    value: str | frozenset[str] | int | None   # int: ids added; None: unknown value
    chain: bool
    removed: str = ""       # flags, custom fields and a cleared resolution
    implied: bool = False   # a row Bugzilla may write beside a declared one, never asserted
```

### Verification

Green command for every focused entry:
`uv run --python 3.11 python -m unittest tests.test_verify_expected tests.test_verify_checks`

| Contract | Mode | Test | Expected red |
|---|---|---|---|
| Repeated flag set; changed requestee | focused-test | `NetChangeHistoryTest` | an extra `flagtypes.name` change |
| A clear, a repeated clear and a later set fold to the right flag | focused-test | `NetChangeHistoryTest` | flags hold no `X` entry |
| Implied changes and `removed` | focused-test | `NetChangeHistoryTest` | `ExpectedChange` has no `implied` |
| Joined records accepted, wrong ones refused | focused-test | `JoinedHistoryTest` | "observed 0 of 1 records" |
| Order of a joined chain field | focused-test | `JoinedHistoryTest` | `unlinked` divergence |
| ADR note and corrected comments | task-test-not-applicable | — | prose; no consumer reads it |

### Steps

1. Write the tests above, folding the smoke scenario with extra events as `_fold_after` does, and
   building joined records with `_record`. Refusals: a word no write explains, a missing second set,
   a clear whose removal no old value shows, and a write credited to another actor. Also a second whose implied row is
   absent, and a duplicate marking's CC row joined on the other bug. Run; see red.
2. `expected.py`, `_flag`: find the held flag (`name` equal, status not `X`). Return early when its
   status and requestee equal the declared ones. Append `ExpectedFlag(name, "X", None)` on a clear,
   Every flag change sets `removed` to the held flag's text. When the requestee is not in the folded
   CC set, append an implied `cc` change. Every implied change has `chain=False`.
3. `expected.py`, the other writers:
   - `_update_names`: a removal-only write appends an implied `frozenset()` change.
   - `_update_edges`: `_link` returns the number of ids added; use it as `value`.
   - `_update`: when a status change clears a held resolution, append an implied `resolution` change
     with that resolution in `removed`.
   - `_update_other` also takes `actor`, `bugs` and `emails`. A duplicate marking appends implied
     `status` `RESOLVED` and `resolution` `DUPLICATE`, folds the resolution (still unasserted), and
     appends the reporter's implied `cc` change to the other bug when the reporters differ.
   - `_custom`: `removed` holds the members a multi-select write drops, or the value
     another write replaces.
   - `_freeze`: an implied-only history becomes `()`.
4. `checks.py`: replace `_shapes`, `_observed_key`, `_declared_key` and the counter in `_attribution`:

```python
def _words(*values) -> Counter:
    """The words of history values. A frozenset is split member by member."""

def _states(change, record) -> bool:
    """Whether one record holds one change: any value for None or a count, else equal, with a
    frozenset compared to the value split on ", "."""

def _recorded(run, records) -> bool:
    """Whether each declared change in the run has a record of its own."""
    left = list(records)
    for change in sorted(_declared(run), key=lambda c: c.value is None):
        match = next((r for r in left if _states(change, r)), None)
        if match is None:
            return False
        left.remove(match)
    return True


def _joined(run, records) -> bool:
    """Whether the records of one second hold the words of a run that Bugzilla joined."""
    if len(run) < 2:
        return False
    declared = _declared(run)
    known = _words(*(c.value for c in declared if isinstance(c.value, (str, frozenset))))
    unknown = sum(1 if c.value is None else c.value
                  for c in declared if not isinstance(c.value, (str, frozenset)))
    added = _words(*(r["new_value"] for r in records))
    spare = added - known
    return (known <= added
            and (spare.total() >= unknown if unknown
                 else spare <= _words(*(c.value for c in run if c.implied)))
            and _words(*(c.removed for c in declared))
            <= _words(*(r["old_value"] for r in records)))


def _unexplained(changes, seconds) -> tuple:
    """The fewest declared changes no assignment of runs to seconds explains."""
    @cache
    def best(i: int, j: int) -> tuple:
        if i == len(changes):
            return ()
        skipped = () if changes[i].implied else (changes[i],)
        options = [skipped + best(i + 1, j)]
        if j < len(seconds):
            options.append(best(i, j + 1))
            options += [best(k, j + 1) for k in range(i + 1, len(changes) + 1)
                        if _recorded(changes[i:k], seconds[j]) or _joined(changes[i:k], seconds[j])]
        return min(options, key=len)
    return best(0, 0)
```

   `_declared(run)` drops the implied changes. `_attribution` keeps its message, with `seen` as the
   declared count less the unexplained count. `_ordering` reports `joined` instead of a
   divergence when `_joined_seconds` finds, for some actor and second, fewer records than the
   `_joined` run has changes, with all of the run's words present, implied ones included, and
   `_links_around` finds that the other seconds still link.
5. Update what this makes untrue: `test_a_cleared_flag_claims_an_empty_value`,
   `test_clearing_one_flag_type_leaves_the_others`,
   `test_flag_requestee_is_modelled_in_cc_but_never_asserted` (now: no asserted `cc` change), the
   `_flag` and `_attachment_update` comments, the `check_history` docstring and the comments the
   issue lists. Add the dated ADR 0008 note, which also says that every field's declared changes are
   now matched in declaration order. Run the green command, then both
   guardrails. Commit.

Acceptance: spec Success 1 to 5.

## Task 2: live proof

No file changes. `task-test-not-applicable`: evidence is the run itself, recorded in the PR.

1. Outside the repository, write a scenario with repeated flag sets, rapid pairs of writes by one
   actor to a flag, a multi-select field, an attachment's obsolete flag and a chain field, and a
   clear. Replay it on this worktree's fixture and confirm joined records exist in `bug history`.
2. Run `verify` from the base source, then from the branch, on that same replay. Expect divergences
   from the base and none from the branch.
3. Set the cleared flag again with `bzr`. Expect the base to miss it and the branch to report it.
   Edit one joined value in the database; expect the branch to report it.
4. `CONFIRM_RESET=1 make reset`, then `make smoke`. Expect 0 divergences. Then `make clean`.

Acceptance: spec Success 6.
