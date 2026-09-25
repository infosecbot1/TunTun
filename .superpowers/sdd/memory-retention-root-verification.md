# Memory expiry repair — root verification

## Before implementation

Authoritative worktree is the existing linked
`Project_TunTun/.worktrees/live-cloud-production-composition`, branch
`feat/live-cloud-production-composition`, HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09`. Index is empty; no git writes authorized.

`TUNTUN_ARTIFACT_PREFIX=memory-retention node .superpowers/sdd/installed-loop-artifacts.mjs baseline`
captured all 197 pre-existing dirty paths before source or tracked-test edits.
Audit after spec/plan creation showed all 197 unchanged and exactly those two new
documents (199 dirty paths total). No source/lock/schema edits at capture.

Reproduction was independently run twice against the unmodified source:
3 expected failures / 1 control pass. Read memory-retention-reproduction.md for
the real private SQLCipher, HMAC-bound stage/decide and public-query evidence.

Root baseline static command:

```sh
MYPYPATH=apps/core/src:apps/edge/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --strict --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py tests/integration/memory/test_sql_memory.py
```

Session16757 exited1 with six existing test-only findings: five untyped local
fixture-double methods at original test lines1566,1574,1579,1585,1593, and an
`AssistantProposalStager` / `ProposalStagingPort` argument mismatch at1603.
Neither production file had a finding. The existing config additionally reports
an unused `LocalAuthentication` mypy override. These observations are not a claim
that full strict typing passes. Implementer was told to preserve the unrelated
test code and avoid scope-expanding cleanup; final comparison remains required.

## Acceptance status

The bounded repair is now accepted offline after independent task and integrated
reviews, root verification and preservation checks below. The full project goal
is not complete.

## Root integrated source verification

Root session62500 completed with exit0: **208 passed, 1 warning in 133.50s**.

```sh
.venv/bin/python -m pytest -q tests/integration/memory/test_sql_memory.py tests/unit/data_lifecycle/test_retention.py tests/property/test_memory_proposal_fuzz.py tests/e2e/test_memory_approval.py tests/unit/providers/test_proposal_staging.py tests/unit/deploy/test_service_application.py tests/integration/deploy/test_installed_service_loop.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_backup_views.py tests/integration/test_installed_guest_ptt_offline.py --tb=short
```

This run loaded test_sql_memory.py hash
ba6bcf85c0759302776139864915687d64dc525d09a615d80cd446eb07e4a0b3.
While it ran, the implementer added two test-only cases (explicit finite-to-
different-finite deadline and final proposal-status CAS rollback). The final
memory file therefore still needs a fresh root run; the source hashes stayed
unchanged throughout this integrated run:

- local_memory.py: 2748e4b7d8cdbb1ba2459540cdb661738bb59095c91e6242b7b9d02dbd414d68
- memory_repository.py: a7cc599d4efcdf7f1c425124196f35ecdfe11ad8a73c545de7ad6f5c5002e9fd

The sole warning is the pre-existing upstream LangChain `allowed_objects`
pending deprecation; no skip/deselection. This is private synthetic SQLCipher,
in-process/fake-socket runtime and offline PTT verification, not live readiness.

Root session65309 separately ran the exact original diagnostic command and
completed exit0: **4 passed in 2.52s**. Ordinary/edit finite-deadline replacement,
new episodic default and unchanged-record control all pass on the repaired source.

Three-file Ruff and format checks passed (session17072). Root strict mypy of the
two production files passed, with only the existing unused-override config note.
The three-file invocation (session43769) still reports exactly the same six
pre-existing test-only findings, now at1984,1992,1997,2003,2011,2021 (+418 lines);
no added type findings at that snapshot. Final test-only additions remain to be
checked. Scoped git whitespace check passed.

Preservation audit at this point: 195/197 prior dirty paths unchanged; exactly
the two authorized overlaps local_memory.py and test_sql_memory.py differ.
Newly dirty memory_repository.py plus the two new documents make200 total paths.
HEAD unchanged and index empty. No unrelated edits, dependencies or live systems.

## Final permanent test snapshot

After the implementer froze the added two tests, root session14144 ran:

```sh
.venv/bin/python -m pytest -q tests/integration/memory/test_sql_memory.py tests/unit/data_lifecycle/test_retention.py --tb=short
```

Exit0: **65 passed, 1 known upstream warning in 30.61s**. The prior integrated
batch included63 tests from these same two files. With the two added test cases,
root has exercised210 distinct permanent cases across the selected ten files,
plus the four separate diagnostic cases. This is scoped evidence, not the whole
repository suite or full acceptance.

Final three-file Ruff/format and scoped whitespace checks pass. Final three-file
strict mypy again reports only the six pre-existing test-helper errors, shifted
to2006,2014,2019,2025,2033,2043 (+440 lines), plus the same unused-override note.
No new source or test typing errors. The source-only strict run is green.

The exact source/test snapshot is memory-retention-task-1-v2-hashes.json.
Task reviewer is checking memory-retention-task-1-v2-diff.md against the written
brief/report; integrated review and final preservation/acceptance remain pending.

## Final review and acceptance

Task and integrated reviews are Approved, with no outstanding introduced
findings. The two final-review Minor observations were resolved: the plan's
ordinary-approval example now uses the claim commitment (edit approval uses the
decision HMAC), and the existing all-seven-kinds test explicitly asserts returned,
reopened and persisted episodic null expiry. Final reviewer confirmed final-v4
hashes and both corrections; production bytes never changed after root integration.

Root session68409 independently reran the strengthened exact all-seven-kinds
test: **1 passed, 1 known warning in0.56s**; three-file Ruff/format passed again.
Scoped whitespace check passed. Final three-file mypy (session31776) has exactly
the same six old findings at2018,2026,2031,2037,2045,2055 (+452 lines), with no
new findings. No dependency/config/source suppression was introduced.

The final reviewed source/test artifact is memory-retention-final-v4-hashes.json;
final-v5 differs only in the plan's Step5 completion checkbox. Final test hash:
ae14f2d3483e2bea755a37f1788bf6257fc6d30922e9db46ee8cc33c6b83352d.
Final preservation audit confirms195/197 prior paths byte-identical, precisely two
authorized overlaps and three newly dirty paths,200 total. All4 prior accepted
installed-loop hashes unchanged, HEAD unchanged and index empty. No commits,
installs, deployed service, installed data/Keychain/provider/robot/VPN operation.
Worktree is preserved. Full goal remains active, with live home-play readiness
and the pending server dependency proposal still separately unapproved/unverified.
