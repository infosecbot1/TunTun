# Memory retention writer diagnostic — 2026-09-20

## Result

Confirmed a pre-existing production-service defect: approving a replacement of an existing finite-expiry record silently writes SQL `NULL` into `memory_records.valid_until`. Both ordinary `memory.approve` and commitment-bound `memory.edit_approve` reproduce it. The authorized public query service then returns that memory at its original expiry boundary; a non-replaced control is correctly excluded.

A separate default-persistence gap is also confirmed: a newly approved episodic proposal writes no expiry, despite the accepted 180-day default. This is not evidence that existing `NULL` records are safe to backfill: `NULL` carries no provenance distinguishing a prior pin from a missing default.

No fix was attempted. No production source, tracked tests, dependencies, or Git state was changed by this diagnostic. The only created files are this ignored report and `.superpowers/sdd/test_memory_expiry_reproduction.py`.

## Safe reproducible command

Run from the authoritative worktree:

```sh
.venv/bin/python -m pytest -q .superpowers/sdd/test_memory_expiry_reproduction.py --tb=short
```

The diagnostic imports the existing private SQLCipher test fixture from `tests/integration/memory/test_sql_memory.py`: a temporary mode-0700 directory, synthetic key/household/adult subjects, and real Alembic migrations. It uses real `AsyncUnitOfWorkFactory`, `SqlMemoryRepository`, `LocalMemoryProposalService`, and `LocalMemoryQueryService`. The proposal service receives the same concrete `ActionParameterBindingVerifier` type as production composition. Edit-approval uses the fixture's real RFC8785/HMAC decision commitment; no persistence, decision, authorization, or query method is mocked.

An autouse fixture rejects socket connect/connect_ex/bind/listen, DNS resolution, and subprocess creation. No installed database, Keychain, provider, robot, VPN, or real listener is accessed. Factories are closed and fixture engines disposed.

The executable `pytest` entry point initially could not import the repository `tests` package when collecting this ignored directory (collection error, no behavioral result). Using `python -m pytest` supplies the repository import path without changing files or environment configuration.

## Two consistent runs

Both behavior runs exited 1 with **3 failed, 1 passed** (2.93 seconds; then 1.84 seconds). All three failures are expected assertions of the identified defect, not fixture/authentication failures.

| Case | Expected | Actual |
|---|---|---|
| Finite-expiry control, no replacement | Public read at deadline returns zero records | Zero records; passes |
| Public stage/decide ordinary replacement | Stored `2026-12-03T12:00:00.000000Z`; zero records at that deadline | Stored `None`; one record at that deadline |
| Public stage/decide edit-approval replacement | Same preserved deadline; zero records at that deadline | Stored `None`; one record at that deadline |
| Public stage/decide new episodic proposal | Creation `2026-09-04T12:00:00.000000Z` plus 180 days: `2027-03-03T12:00:00.000000Z` | Creation is correct; stored expiry `None` |

Exact replacement assertion output:

```text
AssertionError: replacement must keep the stored deadline and exclude the record at expiry; actual (stored deadline, readable records)=(None, 1)
```

Exact episodic assertion output:

```text
AssertionError: assert None == '2027-03-03T12:00:00.000000Z'
```

The replacement cases first assert that direct repository creation returns the finite expiry, that staging returns `pending`, that approval returns `approved`, and that the database record version advances to 2. Thus the observation is a successful authorized mutation followed by loss of the deadline, not a denied/stale proposal.

## Root-cause trace

1. `bootstrap/action_memory.py:664` constructs the concrete production `LocalMemoryProposalService` with the real repository, clock, async unit of work, and parameter verifier. This establishes an existing composed production service boundary; it does not claim the full installed owner HTTP action handler is already wired.
2. Public `stage()` validates exact draft/context types and matching household, subject, actor, session, turn, active profile, and idempotency, then stores the pending proposal.
3. Public `decide()` validates pending proposal, matching elevated action binding, version, and (for edits) canonical decision commitment. At `local_memory.py:231`, it calls `_apply_approved_memory_decision` in the same transaction as proposal approval.
4. `_apply_approved_memory_decision`, starting at `local_memory.py:1019`, constructs `ApprovedMemory` for both create and replace with `valid_until=None` at line 1048. Neither `MemoryProposalDraft` nor `DecideMemoryProposal` carries a retention-change instruction; there is no input here authorizing removal of the existing deadline.
5. `_replace_memory_record` at `memory_repository.py:242` verifies record household/subject/version, then explicitly updates `valid_until` from that supplied `ApprovedMemory` (`:269`). The repository faithfully persists the bad adapter value. Its direct finite-expiry insert plus public-read control work correctly.
6. Authorized reads exclude expired rows only when an actual finite stored deadline exists. After replacement, the now-NULL row is read as indefinite.

The hardcoded `None` is also present in the current Git `HEAD` source (line 586 in that revision). It is not introduced by the pending dirty query/export hardening changes; those existing changes were preserved.

## Episodic gap and scope boundaries

The accepted anchor specification's memory table (`docs/superpowers/specs/2026-08-27-tuntun-phase1-anchor-design.md:368`) says episodic memory defaults to 180 days unless an owner pins or changes it. `services/data_lifecycle/retention.py:162` contains `default_memory_lifecycle`, which computes that deadline from creation time. A production-source search finds no caller beyond its definition/export; approval does not persist its result.

Do not conflate this with completed retention infrastructure. The diagnostic proves expiry persistence/read enforcement behavior only. It does not prove purge jobs, annual-review persistence, working-memory session-end cleanup, pin/change-retention authorization, historical-row migration, or owner-reader metadata are implemented. Ordinary replacement should not silently erase a finite deadline; defining explicit retention-changing actions or interpreting old NULL rows is a separate question.

## Source identity at diagnostic time

SHA-256:

- `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py`: `ad1dad09e01de4ad481d5c386a6611da0d0486ed8e1a39c4d3115ba073cd4da3`
- `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py`: `5c39216550fc63235cab7da92e4686df6918c519263c3550b49555cd04ee5124`
- `.superpowers/sdd/test_memory_expiry_reproduction.py`: `e49972f825377a43d771c77daa43d3dcf804f5bc19b5bc14525a263fa70c7993`
