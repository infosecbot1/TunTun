# Owner-memory action handoff design check

## Recommendation

Use the narrow scalar row handoff in the existing `SqlActionProposalRepository.lock`; do not retain the Task3-local `_ScalarActionProposalRepository` / `_ActionReloadUnitOfWork` workaround.

The repository-level change is the minimum safe and maintainable fix because it repairs the boundary that creates the retention growth while preserving the registered facade, the real `AsyncUnitOfWork`, and the canonical `ActionProposalService.reload_validated_in_uow` path. Keep the SQL query, row packing, strict unpacking, and `_proposal_from_row` reconstruction together in `action_repositories.py`. The worker must return only `bytes | None`; it must never return the SQLAlchemy row or an intermediate mapping.

Tagged JSON encoded to ASCII bytes is acceptable here if the decoder is strict and bounded: exact top-level/list shapes, exact tags, unique string keys, exact `str`/`int` values (reject `bool`), validated base64, and a fixed maximum payload. Preserve the existing `KeyError(proposal_id)` behavior for a missing row and let `_proposal_from_row` remain the single validator/reconstructor. This is an internal transport detail, not a schema or wire-format change.

No retention-limit, facade-allowlist, query-cap, or raw-scan truncation change is warranted.

## Evidence

- `action_repository_facades()` registers `SqlActionProposalRepository` as the `action_proposals` facade (`apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py:44-47`). Its current `lock` returns a worker-created `dict` through `run_sync` before reconstructing the proposal (`action_repositories.py:298-311`).
- The result boundary marks a `dict` as requiring terminal source handoff and captures all mapping keys and values (`apps/core/src/tuntun_core/adapters/sqlcipher/repository_facade.py:1415-1424`). `AsyncUnitOfWork` retains those captured objects until unlock and fails closed above 4096 (`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:210-250`).
- Exact `bytes` is a safe atomic result (`repository_facade.py:1361-1379`), so it does not set `requires_terminal_handoff`; `_reject_worker_result` consequently hands back the snapshot with no captured sources (`repository_facade.py:1540-1563`). This removes per-row accumulation without weakening the general boundary.
- `reload_validated_in_uow` delegates only to `uow.action_proposals.lock` and then calls `_open_persisted` (`apps/core/src/tuntun_core/services/actions/proposals.py:360-367`). `_open_persisted` still performs envelope opening, binding equality, ordinary-field projection checks, and provenance/scope validation (`proposals.py:410-435`). Moving only row transport into the registered repository does not bypass authentication.
- The actual UoW binds registered facades to itself during entry and enforces the active owning task on every `run_sync` (`apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:315-358`). Keeping the real facade therefore retains the established transaction and ownership checks.

## Assessment of the experimental adapter

The adapter preserves the important runtime security properties today, but not the architectural ownership contract:

- It uses the original `AsyncUnitOfWork.run_sync`, so the SQL executes in the same active transaction and remains subject to the original task-owner check (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py:247-259`).
- It still calls the canonical reload service, so encrypted-envelope, binding, projection, and provenance authentication are not reimplemented or skipped (`owner_memory_snapshots.py:189-200`; `proposals.py:410-435`).
- However, `_ActionReloadUnitOfWork` exposes only `action_proposals` (`owner_memory_snapshots.py:262-266`) while `ActionProposalUnitOfWork` also requires `profiles`, `run_sync`, `signal_after_commit`, `commit`, and `rollback` (`proposals.py:96-102`; `services/transactions/protocols.py:31-39`). The cast at the call site hides that mismatch. A later legitimate change to the service would fail at runtime.
- It also imports the private `_proposal_from_row` across adapter modules and duplicates action-row transport/schema knowledge in owner-memory code (`owner_memory_snapshots.py:14,247-338`). That makes a memory reader responsible for action repository internals and allows the stock repository defect to remain for other repeated-lock callers.

Accordingly, the adapter is a defensible diagnostic proof that scalar handoff works, not the implementation to freeze.

## Bounded verification required

1. Repository regression: through the registered `action_proposals` facade, lock more than 129 authentic rows in one real `AsyncUnitOfWork` and show there is no captured-source-retention failure. Assert the bound is not changed.
2. Task3 regression: place 129 authentic but nonqualifying direct deletes before a qualifying delete, cross the 128-row scan boundary, and prove the qualifying row is found. This must use the real registered facade and canonical reload service, with no adapter/shim and no raw-scan cap.
3. Compatibility: retain the existing encrypted-row round trip, missing-ID `KeyError`, malformed integer/UUID/blob/text rejection, and service-level corrupted-envelope/binding/provenance rejection. These establish that packing did not change repository or authentication semantics.
4. Codec unit coverage: round-trip `None`, exact text, exact integer, and bytes-like database scalars; reject booleans/unexpected types, duplicate keys, unknown tags, invalid base64, malformed/truncated JSON, empty input, and oversized payloads. If canonical encoding is asserted, verify sorted keys and the exact ASCII re-encoding.
5. Ownership/transaction check: assert `uow.action_proposals` is the registered `SqlActionProposalRepository`, and demonstrate a lock observes the same transaction state and that rollback/close behavior is unchanged. A focused SQL observer should also confirm this path performs only the expected action-proposal reads and no DML.

The existing owner-memory no-cap test at `tests/integration/storage/test_owner_memory_snapshots.py:822-925` is the right end-to-end regression shape. Add a repository-focused repeated-lock test alongside `tests/integration/actions/test_action_repository.py:250-267`; do not broaden this into a full-suite rerun for the design decision.

## Material issues / decision boundary

No product, policy, schema, wire-contract, or user decision is required. This is a small internal repository-boundary correction. The only coordination needed is explicit ownership of the narrow edit to `action_repositories.py` and its focused tests because those files sit outside the Task3-local implementation area. The separately identified unbounded `memory_proposals` fetch remains an independent Task3 issue and is not solved by this handoff change.

This is an architecture recommendation against experimental, unfrozen source; it is not Task3 acceptance.
