# Approval-memory singleton: bounded custody feasibility inventory

Scope: only `test_actual_memory_stage_persists_request_in_same_uow` in `tests/integration/storage/test_owner_approval_evidence_producers.py`. **Source-feasible without new production behavior, native ownership or fixture phase, but not a wholly byte-identical fixture rename.** No patch is proposed before ROOT selects the small test-side setup/clock route below.

## Source identities and exact obligation

| Source | SHA-256 |
|---|---|
| Producer module | `7af4594814f1403b309ba63096e04f4e814c8c29469fd705a0ea629f22f39c04` |
| `tests/integration/memory/test_sql_memory.py` | `2fdecb1840843ff827a231fd1fab90737cd2250c3e51c6dee726432c014a1e03` |
| Actual `adapters/sqlcipher/local_memory.py` | `e946a276dc1d9f75253684e28c775342aa66fdff2f7c4701b5f01549583d9395` |
| Actual `adapters/sqlcipher/memory_repository.py` | `10306f143074f29050c680281f30f52862cbba593e798c208f4ff0bee497bb1f` |
| Existing custody helper | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` |

The singleton is **one case**, not a parameter matrix. It constructs the real `LocalMemoryProposalService`, opens one original, calls **`stage_in_uow`**, reads `memory_proposals.approval_evidence_format` for the actual draft ID and asserts `(1,)`, reads the matching `memory_approval_request_evidence` count and asserts `1`, then explicitly rolls back that same original. Unlike the adjacent action singleton, it deliberately does **not** commit the proposal/request and does **not** call public `stage()`. The household/two-adult fixture setup was previously committed separately.

Keep this transaction boundary literal. Moving staging to public `stage()`, committing the memory rows, reading in a later transaction, or replacing the positive checks with a denial would lose the original predicate.

## Actual helper dependencies

| Helper / source | What it actually does | Accepted-custody implication |
|---|---|---|
| `memory_database` (`test_sql_memory.py:440–484`) | Creates/migrates a new path and engine; commits one fixed household and two fixed active adult rows; owns engine disposal | Do not invoke it. Only its original row setup is relevant; use existing empty identity storage and an owned committed setup transaction. |
| `_uow_factory` (`487–488`) | Constructs a fresh `AsyncUnitOfWorkFactory(database.engine)` | Do not invoke it. Use the accepted case's sole factory. |
| `_repository` (`491–492`) | Constructs `SqlMemoryRepository(_uow_factory(database), clock or _Clock())` | Also allocates a **second** factory, distinct even from the singleton's first factory. It is not a reusable same-owner seam. Construct the actual repository with the already-owned factory directly. |
| `SqlMemoryRepository.__init__` (`memory_repository.py:562–565`) | Stores its factory and clock; no allocation, registration or SQL | `SqlMemoryRepository(case.factory, memory_clock)` is a real existing API, not a proxy or fake repository. The singleton's staging path does not invoke repository CRUD. |
| `_proposal_service` (`test_sql_memory.py:123–150`) | Composes actual approval commitments/repository, real `LocalAuthenticationService`, actual `DirectMemoryApprovalHistory` and `LocalMemoryProposalService` on the supplied factory/clock | Reuse unchanged with the actual same-factory repository. It allocates no native owner/original and registers no facade. Authentication is real, but no authentication method/grant is exercised by this singleton. |
| `_Clock`, `_draft`, `_context` (`153–161`, `739–777`) | Fixed `NOW=2026-09-04 12:00 UTC`; fixed household/subject/session/turn/proposal/source IDs; one new idempotency UUID; adult-private preference draft expiring at NOW+5 minutes | Preserve the original inputs or explicitly authorize a relative-time translation. Blindly combining unchanged `_draft()` with the accepted September 5 clock yields an expired proposal, not the required positive. |

## Minimum source-supported route

Recommended phase: existing **`guest_identity_base`**, because it skips household/subject/owner seeding and exposes the same genuine factory/custody. It is an empty-identity resource view, not a requirement that this test exercise guest behavior. It already composes real identity repository facades before its first original and leaves fixture cleanup unchanged. No new phase, full action-memory runtime or registration reopening is needed.

After ROOT's design choice, the smallest coherent singleton change can:

1. Use the existing phase and one tracked canonical exercise.
2. In one separately committed canonical SQL original, reproduce the existing memory fixture's household and **both original adult rows**, with their fixed IDs, class, generation/version, guardian fields, labels, consent-ID bytes and timestamps. These are the original synthetic persisted identity inputs, not new native owners or a newly manufactured owner profile/qualification. Do not call `ProfileService.create` or seed an unrelated owner/passkey/grant. No device/session row was created by the original memory fixture and none is required by this original oracle.
3. Construct the actual `SqlMemoryRepository` on `case.factory` directly and reuse unchanged `_proposal_service` on that same factory. No `_MemoryDatabase` proxy, engine-shaped adapter, extra registry or factory is needed.
4. Open one `owner_original(case.factory)`, create the original-shaped draft, invoke actual `stage_in_uow`, retain both original callback/SQL/assertion blocks in that original, and roll back it explicitly. The first callback already materializes a tuple and the second a scalar. Return no native object from the canonical exercise; the existing fixture alone finalizes resources.

There is no complete existing *memory service bundle* on this phase, but the required service composition helper and same-factory repository constructor already exist. The only missing test glue is a narrow owned copy/extraction of the original fixture's row seed and the singleton orchestration. This is smaller than introducing a production memory-only builder or composing the full action-memory runtime.

## Real authority and the explicit branch difference

Actual `LocalMemoryProposalService.stage_in_uow` (`local_memory.py:158–310`) checks exact contract types and household/subject/session/turn/actor agreement, loads a current active scoped profile, repeats active-subject checking inside its write callback, inserts the memory proposal and puts the signed approval request in that same transaction. The original adult branch needs neither child-consent authority nor passkey/action-backed approval. `SqlMemoryRepository`, real authentication and direct history remain genuine collaborators, although their decision/CRUD paths are not invoked here.

The accepted factory has a real `profiles` facade. `_load_exact_scoped_profile` (`local_memory.py:539–580`) therefore uses actual `profiles.get_scoped`; the old bare factory uses the function's raw-SQL fallback. This internal path is **not identical**, but it validates the same original active adult rows through the real repository instead of removing authority. `SqlProfileRepository.get_scoped` reconstructs a `Profile` from closed row data and checks household identity (`identity_repositories.py:700–716`); `_profile_from_row` accepts the original bounded label bytes, `b"[]"` consent IDs, adult class and canonical timestamps without decrypting a label (`259–288`). Do not delete/rebind the facade or fabricate profile objects to force the old path. Explicit ROOT acceptance of this real-facade route is appropriate before code.

The source-receipt ID and claim commitment in `_draft()` are original synthetic metadata inputs. This memory service does not verify a persisted local/provider source receipt during adult staging, and the original fixture never issued one. Preserve that coverage limitation; adding a fake verification result or claiming the action-evidence receipt chain here would be incorrect. Likewise, session/turn IDs are original proposal-scope metadata, not authenticated sessions; the memory schema has no session FK (`0005_memory.py:98–117`).

## Clock decision for ROOT

The most literal single-case preservation is to retain the existing `_Clock()` helper for this memory service/repository, plus original `NOW` row timestamps and unchanged `_draft()`/`_context()`. This is a pure logical test clock, not a new native lifetime; it does **not** replace, rewind or mutate the accepted fixture clock. In this bounded case no authentication, budget or expiry worker is called, and the memory service uses its supplied clock for creation/expiry. The repository and helper-created real authentication can share that fixed memory clock; it never advances in the original test.

If ROOT instead requires every new test service to use `case.clock`, authorize a second, equally narrow option: use it for memory composition/seed timestamps and call `_draft(expires_at=case.clock.now()+timedelta(minutes=5))`, preserving every other fixed field. That deliberately changes absolute timestamps/approval bytes and needs to be recorded as such. It must not silently leave the old expired default or change this positive into an expiry test.

Recommendation: choose the literal original-memory-clock route plus the real accepted profile facade, then request one complete singleton proposal. Neither option requires new production authority, a recovery/family producer, an installed-home change or the separately unresolved HTTP/full-memory composition prerequisites. This inventory does not implement or authorize either option on ROOT's behalf.

## Scope guard and finite next check

Do not use `action_evidence` as a supposed memory runtime, call the mixed `production` fixture, or broaden to child memory/approval/export. The remaining legacy producer set is **31 cases across 11 definitions, including this singleton**; this inventory covers only this one case and does not infer full-module acceptance. Keep `_draft` and other imports still needed by mixed consumers. `_uow_factory`, `_repository`, `_proposal_service`, `_Clock`, `_context` and `memory_database` are singleton-only references in this target except that a future accepted replacement will still need `_proposal_service`, `_Clock` and `_context`; any retirement needs exact post-choice usage checking, not wholesale removal.

After design choice and reviewed application, the finite accepted target is only `tests/integration/storage/test_owner_approval_evidence_producers.py::test_actual_memory_stage_persists_request_in_same_uow`. ROOT should preserve the full beforeimage, same-UOW two-query/assertion/rollback block, literal draft/context fields and exact separately committed seed. No deliberately failing legacy run is needed. This report contains no Python/import/static/native execution, no cleanup claim and no result inference from the separately completed action singleton.
