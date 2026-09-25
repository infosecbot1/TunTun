# Exact production subject read — implementation report

2026-09-24. Bounded approved intermediate task implemented; all runtime terminal.
Runtime ownership is returned to ROOT. No worker/test/linter/session remains
owned or running by this subagent.

## Scope and authority

Followed docs/superpowers/plans/2026-09-24-search-exact-subject-read-first.md
and ROOT preflight bf019f11d997ca15378d8e725bd9431fba35027c64aea3226ba228f7d8a63c71
(plan hash). Production edit is confined to
_ProductionSearchTurnAuthorityProvider._subject_authority. The only test edit
is the new tests/integration/search/test_production_search_subject_read.py.
No migration, service API, installed composition, dependency, Git, network,
provider, listener, robot or VPN action occurred. Existing dirty tree retained.

Existing exact primitive SQL return/rollback and profile-class comparison are
preserved. Stored values are now parsed without str/int coercion, active scoped
subject and positive signed-64-bit generation are required, and a correlated
EXISTS denies any exact profile.delete target-scope job independent of state/TTL.
It is denial evidence only, not accepted deletion authority.

## TDD evidence

- Before any production change, exact RED selection: 9 failed in 6.81s.
  All failed as DID NOT RAISE PermissionError: eight deletion state/TTL cases and
  real stored Arabic-Indic TEXT generation. No fixture/collection error.
- Exact planned production replacement then applied.
- GREEN deletion/scope: 11 passed in 7.59s.
- GREEN stored-type/subject/native-read compatibility: 8 passed in 5.06s.
- GREEN explicit guest/non-search/session cleanup: 8 passed in 0.37s.
- Ruff check exact two paths: passed.
- Initial format check: new test needed two whitespace-layout adjustments;
  production was already formatted. Only those two test formatting adjustments
  were applied; no behavior, fixture, assertion, selector or production change.
- Final Ruff check: passed. Final format check: 2 files already formatted.
- Strict mypy production path, no incremental cache: Success, no issues found
  in 1 source file.

27 selected tests passed across the three gates. These gates preceded only the
two whitespace-layout changes; final formatted test text was source-reviewed and
lint/format checked, with no semantic deviation from the audited code. No broad
suite was run. Each pytest gate emitted the existing LangChainPendingDeprecationWarning
about allowed_objects. Mypy noted the unused LocalAuthentication config section.
Neither was suppressed or changed.

Every runtime command used the approved 180-second process-group wrapper and
existing .venv. All child processes exited normally, without timeout or forced
termination. SQL fixtures completed their native close/dispose and exact
temporary DB/WAL/SHM cleanup without reported error; no installed/user database
was opened or deleted. No extra broad cleanup was performed.

## Preservation and hashes

Before container.py:
783837597b5a6dd098a1b9fdf8d71c68d0bffa5ed51d2bdd502d4a195dd4f677

Final hashes:
```text
bd65faabfd26b52d0795c58915a4ff6ac8a5eb5253b15c58286f605f4415390a  apps/core/src/tuntun_core/bootstrap/container.py
18b877384faf8bafe6d4e94bd9e4df5791533eafe43b941551668934182ec72b  tests/integration/search/test_production_search_subject_read.py
8450bb1891741d6aee3e175d8e9ac978e3477287b93fe315dd6330820f1cfc48  -
```

The last hash is the outside-method hash, unchanged from ROOT's required
8450bb1891741d6aee3e175d8e9ac978e3477287b93fe315dd6330820f1cfc48.
Review diff uses the exact ROOT beforeimage, never Git HEAD or the unrelated
dirty-file baseline. No source change beyond this method is included.

## Artifacts and limits

- search-exact-subject-read-terminal.md: verbatim raw command/result objects.
- search-exact-subject-read-review-diff.patch: exact task-only method delta and
  complete new test file.
- This report: claims scoped to observed finite evidence.

Implementation self-review: exact code matches the audited method; tests match
the audited source except formatter-only layout. Skills used: executing-plans,
test-driven-development (including anti-pattern reference), and
verification-before-completion. Existing isolated workspace was preserved;
worktree setup, dependency setup, broad baseline, commits and finish/merge/cleanup
actions were excluded by ROOT's narrower explicit instructions.

This does NOT complete shared exact-context capture, admission ordering,
same-writer status fencing, one-shot capture lifetime, restart attribution,
quiesce or deletion completion. The read's transaction still ends before start.
The persona-A/search-B and start/delete races remain mandatory follow-on work.
Independent ROOT review is pending.
