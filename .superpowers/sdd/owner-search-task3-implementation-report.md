# Owner Search Task3 implementation report

Status: DONE_WITH_CONCERNS (existing dependency warning and mypy configuration note only).
All released implementation and verification work is complete. Python/SQL runtime lane released.

Checkout: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

## Scope and authority

Implemented only the four released source/test paths, this report, and scaffold-before evidence.
Read the complete released implementation brief, staged initial test/report, independent staged
review, source preflight, TDD skill and verification-before-completion skill. No correction
report was present. Task2 and Task1 inputs were not changed. No Git, commit, install,
dependency sync, browser, listener, network, live/provider/device/robot/VPN/credentials or
real-database actions occurred. All SQL was the migrated private synthetic fixture using
the installed .venv. No public HTTP binding was run.

The root-supplied accepted Search before-copy baseline remains
owner-search-before.sha256 (cef9fe9e prefix). The two old snapshot modules were compared
against those before-copies with diff; their changes are additive enumerators only.

## TDD evidence and corrections

The promoted initial draft removed its UNEXECUTED preamble. The owner label is now
the decomposed string `AI Shalini 花 e\u0301 🌻`; the test oracle retains its exact label
after strict DTO construction and explicitly compares UTF-8 bytes.

The callable scaffold entered the real UoW, sampled the real clock, called production
require_sole_current_owner_in_uow, checked exact returned context equality, explicitly
rolled back, awaited real exit, and called the pure projector with empty storage tuples.
The initial two tests genuinely failed on missing storage candidates: 2 rather than 4
results and 0 rather than 1. No missing import/helper or fixture failure was used as this RED.

Preserved exact sources and terminal failure evidence:

- owner-search-task3-scaffold-before/owner_search_views.py
- owner-search-task3-scaffold-before/test_owner_search_views.py
- owner-search-task3-scaffold-before/red-terminal.md

The complete twelve named-node matrix was written and run against that scaffold before
production behavior. Initial matrix failures exposed fixture corrections: seed the foreign
household before its profile, use a whitespace query for normalized-empty (the public DTO
requires at least one character), use limit 8 for the positive sixteen-profile truncated
oracle, and bypass/re-enable CHECK constraints only while writing the deliberately corrupt
active+revoked private test row. These fixture failures are not behavioral RED.
The corrected matrix showed persisted-corruption DID NOT RAISE failures, missing storage
results, missing terminal reauthorization, and absent clock fences. SQL/terminal-auth gates
could not be reached by the scaffold and their timeouts were not called boundary RED.
Rollback, exit and pre-exit cancellation already passed on the genuine scaffold cleanup.

During corrected scaffold execution the cleanup test exposed an unhandled synthetic exception:
its finally block incorrectly equated task.done() with an already-retrieved task result.
Both task-owning test finally blocks now always gather their exact task. Final runs have
no task-leak, unhandled-exception, transaction, cancellation or cleanup warnings.
The cleanup injection now delegates the real synchronous UoW exit before raising its
secondary RuntimeError. One edit to this injection landed while the first matrix process
had already imported its earlier version; that first run is recorded only as exploratory,
and the corrected matrix was run on the finalized scaffold tests.

The first implemented twelve-node matrix passed all 42 cases. Additional tests then
demonstrated a real fingerprint bug: Python equality treats True and 1 as equal, so six
type-mutation cases failed. Fingerprints now retain each scalar's exact type alongside
its value. All nine caller-mutation cases passed after the change (51-case matrix).

Root source precheck 8de0cf then identified that datetime equality treats different
offset representations of one instant as equal even when scalar types are retained.
After all existing gates were terminal, three real-fixture post-exit tests changed each
original caller session timestamp to the same instant at UTC+01:00. All three failed
with DID NOT RAISE. The fingerprint helper now calls the existing strict UTC validator
on all three session timestamps at every fence; the focused three tests pass. All gates
passed again on these final bytes. Prior passing results remain in the ledger.

## Implementation and self-review

- Profiles: active household query ordered canonical id ASC, LIMIT 17 sentinel, parser
  reuse for every row, exact active/non-revoked/scope/order checks, full failure above 16.
- Backups: household_id plus accepted complete columns, created_at DESC,backup_id DESC,
  LIMIT 257 sentinel; exact canonical household check, accepted lifecycle/manifest parser
  for every row, strict descending order, full failure above 256.
- Both retained cursors close in finally. Worker return is nested exact tuples containing
  UUID/str/bool/int/bytes/UTC datetime/null only. No SQL row, dataclass record, repository,
  cursor, callback or deferred value crosses the worker boundary.
- Constructor requires exact factory, key bundle, production authority and catalog types,
  a ClockPort, and proves authority binding to the same factory. It copies validated
  canonical immutable catalog records and derives both crypto codecs from keys.profile.
- Context reconstruction is strict. Principal UUIDs, positive integer generations,
  household and UTC session bounds are checked. Caller filter/context scalar fingerprints
  are compared before await and at the required later fences; type changes are detectable.
- One UoW: observed time after entry; real sole-owner auth; exactly one callback with both
  enumerators; profile reconstruction/decryption and validation; second time/auth;
  explicit rollback; real exit; issue time/fingerprints; handle seal and pure projection;
  final time/fingerprints; fresh strict DTO. There is no await after actual UoW exit.
- Each profile label uses exact household/subject/profile-version AAD through ProfileCrypto.
  A persisted version mutation independently fails decryption. The original label is
  independently DisplayLabel-validated through the pure record plus ProfileSummaryView.
  Final strict reconstruction retains every validated exact label after ContractModel's
  mapping NFC normalization, without changing shared DTOs.
- All selected backup rows are parsed including null-label creating/failed rows. Only
  non-null valid labels become candidates. Raw logical backup IDs remain internal.
  Real backh_v1 tokens are randomized and bind to current household, owner, session and
  generations. Tests decode only the result-ID suffix and reject rebinding/tampering.
- SQL tracing separates all mandatory real owner/session/profile-authority callbacks
  from the one source callback. The source callback contains exactly the subjects and
  managed_backups queries, with required ordering and bounds and no forbidden tables.
  Event evidence establishes auth,auth,rollback,actual exit,seal order in one UoW.
- Valid 16-profile and 256-backup corpora execute successfully; 17/257 fail even when query
  is unmatched or whitespace. The 101st ordered backup is found. Inactive/revoked and
  cross-household profiles containing corrupt bytes are not decrypted.
- Clock tests cover all four fences with backward, expired and naive time. Mutation tests
  cover auth, post-exit and projection fences. Returned second authority with wrong UUID
  fails after real auth, while normal production equality reconstruction succeeds.
- Cancellation tests block actual worker SQL, actual terminal authority SQL, synchronous
  rollback, synchronous exit, or an owning-task pre-exit gate. They prove no completion
  while worker gate remains blocked, await release/completion/real exit, preserve primary
  cancellation, and observe factory ownership released. Secondary actual-exit failure is
  preserved in the primary cancellation's notes.
- Reader catches only expected PermissionError, SQLAlchemyError, TypeError, ValueError
  (including Pydantic validation), and OverflowError, chaining them under the one
  owner_search_unavailable PermissionError. It never catches BaseException or
  CancelledError; real UoW cleanup remains the owner of primary/secondary failures.

## Literal runtime commands

All commands below ran in the checkout above; repeated executions used exactly the
same literal command unless a separate variant is printed.

C1 (initial connected reader RED):
```sh
.venv/bin/python -m pytest tests/integration/storage/test_owner_search_views.py::test_four_source_projection_preserves_unicode_and_decodes_real_backup_handle tests/integration/storage/test_owner_search_views.py::test_match_after_public_backup_page_one_is_found_in_full_corpus -q --tb=short
```

C2 (full matrix):
```sh
.venv/bin/python -m pytest tests/integration/storage/test_owner_search_views.py -q --tb=short
```

C3 (corrected scaffold matrix with compact failure output):
```sh
.venv/bin/python -m pytest tests/integration/storage/test_owner_search_views.py -q --tb=line
```

C4 (fingerprint RED and GREEN):
```sh
.venv/bin/python -m pytest tests/integration/storage/test_owner_search_views.py::test_caller_fingerprints_reject_value_and_type_mutation -q --tb=short
```

C5 (format):
```sh
.venv/bin/ruff format apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py tests/integration/storage/test_owner_search_views.py
```

C6 (format check):
```sh
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py tests/integration/storage/test_owner_search_views.py
```

C7 (lint):
```sh
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py tests/integration/storage/test_owner_search_views.py
```

C8/C9 (fresh task-owned cache and strict mypy):
```sh
mktemp -d /private/tmp/owner-search-task3-mypy.XXXXXX
MYPY_CACHE_DIR=/private/tmp/owner-search-task3-mypy.kPU4Av .venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py
```

C10 (required combined regressions):
```sh
.venv/bin/python -m pytest tests/integration/storage/test_owner_metadata_views.py tests/integration/storage/test_owner_backup_views.py tests/integration/storage/test_owner_search_views.py -q --tb=short
```

C11 (post-exit exact UTC representation RED and GREEN):
```sh
.venv/bin/python -m pytest tests/integration/storage/test_owner_search_views.py::test_post_exit_caller_timestamp_must_retain_exact_utc -q --tb=short
```

## Terminal ledger

| Command | Session | Terminal chunk | Exit | Result |
| --- | --- | --- | --- | --- |
| C1 |86030|3bcc4a|1|2 failed,1 warning,2.82s; genuine empty-storage RED |
| C2 exploratory scaffold |18385|c43c3a|1|39 failed,3 passed,1 warning,27.18s; fixture corrections above |
| C3 corrected scaffold |72115|b26bf9|1|39 failed,3 passed,1 warning,26.43s; historical unhandled fixture exception above |
| C2 first implementation |98026|fe51f0|0|42 passed,1 warning,23.66s |
| C4 RED |88141|06d0f2|1|6 failed,3 passed,1 warning,3.63s; bool/int equivalence |
| C4 GREEN |25034|10cc0c|0|9 passed,1 warning,4.24s |
| C5 |none|6d7aaa|0|4 files formatted |
| C7 initial |none|5e3c8e|1|import order and two long SQL test lines; corrected with apply_patch |
| C2 final |44851|5a700b|0|51 passed,1 warning,26.82s |
| C6 final |none|af30ed|0|4 files already formatted |
| C7 final |none|17dbe1|0|all checks passed |
| C8 |none|effbd9|0|fresh cache /private/tmp/owner-search-task3-mypy.kPU4Av |
| C9 |38426|fe37b1|0|Success: no issues found in3 source files |
| C10 before final UTC correction |84663|8fd568|0|172 passed,1 warning,78.43s |
| C11 RED |57384|481e96|1|3 failed,1 warning,2.53s; equal instant non-UTC caller representation |
| C11 GREEN |91495|2ad707|0|3 passed,1 warning,1.41s |
| C5 final |none|56d2fb|0|1 file reformatted,3 unchanged |
| C6 final UTC bytes |none|a03852|0|4 files already formatted |
| C7 final UTC bytes |none|1e7c99|0|all checks passed |
| C9 final UTC bytes |4530|cf55b8|0|Success: no issues found in 3 source files |
| C2 final UTC bytes |89568|02be79|0|54 passed,1 warning,37.86s |
| C10 final UTC bytes |86482|600a9d|0|175 passed,1 warning,78.57s |

Each pytest run reports the same installed dependency warning:
LangChainPendingDeprecationWarning at langgraph/checkpoint/base/__init__.py:17,
the default allowed_objects will change in a future version.
Mypy prints the existing note: pyproject.toml unused section module=['LocalAuthentication'].
Neither warning was suppressed. Final reader matrix has no task-leak/cleanup/transaction warning.
Every handle was polled only by its exact session id; no process restarted on observation timeout.

## Final source and evidence hashes

Final source SHA-256 from command output 2d46a3; unchanged evidence hashes from 47e9f5:
```
927f7f9da750bbf0392274b20e9d63024fefa663dc7ed5b9df4d37da2846be37  apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py
63a29da1fe9b17337e03aa9a5de0b97ebee109d38b99dd1192e1a54cacea8867  apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py
fa20b500a0f0014ae5a0bdbcb7274372f94a6c9ee2f95b1653d455f90f5e1661  apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py
1cb8a616e17ad9bc67749f421265045003b903f046ae0f2e7cb1435d7f53ac12  tests/integration/storage/test_owner_search_views.py
96be55024017ccb53e625897b4c0790d1aa60a2afc2dc90dc50b4d119f20d8b9  .superpowers/sdd/owner-search-task3-scaffold-before/owner_search_views.py
02103f76fdbe78722acfd2bef10aa15fc11c33c30629d0248384cac6e24c8ba4  .superpowers/sdd/owner-search-task3-scaffold-before/test_owner_search_views.py
c6975c6bafd63a8bb922ff0d8d4c6f3f996bf786c642dc90f2e020a4743e0dff  .superpowers/sdd/owner-search-task3-scaffold-before/red-terminal.md
```

Report hash is supplied separately at handoff to avoid self-reference.

## Remaining gates and lane

All owned processes are terminal, including final matrix 89568, strict mypy 4530,
and combined regression 86482. No worker or cleanup task remains owned by this agent.
The sole Python/SQL runtime lane is explicitly RELEASED to root. No source edits or
runtime commands are pending. Final source byte hashes above were used by the green gates.
Independent Task3 review and full Search composition/HTTP/frontend gates remain outside this
implementation. No full Search, Phase1, home acceptance or Git checkpoint is claimed.
