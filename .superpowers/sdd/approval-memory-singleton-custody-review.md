# Independent review: memory approval singleton

**Spec verdict: BLOCKED. Code-quality/API readiness: changes required.** Reviewed the complete candidate `approval-memory-singleton-custody-proposal.md` SHA-256 `9b1742ef39e58991da4061a88b0c2f7b9a4e39b71bbff875e21f70b25cef909d`. One concrete source defect prevents its positive producer oracle. No Python/import/static/runtime/native operation or source edit was performed.

## R1 — literal legacy label fails the newly selected real profile facade

The proposed seed retains `b"memory-test-subject-label"` for both adult subjects. This literal is **25 bytes** (read-only JavaScript count). The accepted factory includes its actual `profiles` facade, so `LocalMemoryProposalService.stage_in_uow` calls `_load_exact_scoped_profile`, which selects `profiles.get_scoped` when present (`adapters/sqlcipher/local_memory.py:175`, `536–550`).

`SqlProfileRepository.get_scoped` calls its real `get`, which obtains the full stored row and invokes `_profile_from_row` (`identity_repositories.py:701–716`, `259`). That reconstruction creates the real `Profile`. Its `encrypted_display_label` field has `Field(min_length=28, max_length=1024)` (`domain/profile.py:197`). The repository's blob helper accepts nonempty bytes, but the subsequent domain model rejects this 25-byte value. The proposed stage therefore cannot reach the actual memory-proposal/request insertion or either original assertion.

The original bare-factory fallback in `_load_exact_scoped_profile` reads only authority columns and did not reconstruct/decrypt/validate a display label. ROOT's approved change to the real facade is meaningful; it is not compatible with the claim that the literal old seed satisfies all current reconstruction requirements. This is a source-level API incompatibility, not a runtime result or an expected negative oracle.

Required resolution: ROOT must adjudicate an explicit minimal synthetic seed adaptation compatible with the real profile repository, then review revised exact bytes and preservation claims. Do not remove/rebind/fake the profile facade, bypass domain validation, substitute a denial, change staging to a different API, or silently claim the original seed remains literal. A valid-length opaque test label would alter setup bytes and requires that explicit decision; a real sealed label would be a different, larger setup choice. Neither correction is made or pre-approved by this review.

## Remaining bounded checks

- The target file matches proposal baseline `7af4594814f1403b309ba63096e04f4e814c8c29469fd705a0ea629f22f39c04`; original memory helper matches `2fdecb1840843ff827a231fd1fab90737cd2250c3e51c6dee726432c014a1e03`.
- Independent read-only JS extraction confirms the full **1,359-character original seed** is identical after removing only `memory_support.` qualification. This preservation is real but is precisely why R1 remains.
- Independent JS confirms the **790-character stage/read/assert/rollback block** is identical: one actual `stage_in_uow`, both exact SQL queries/parameters, `result == (1,)`, `count == 1`, explicit rollback. Setup is separately committed before this original; no staging commit or public `stage()` is introduced.
- `SqlMemoryRepository(factory, clock)` stores only references. The unchanged `_proposal_service` constructs real approval commitments/repository, authentication, direct-history and `LocalMemoryProposalService` collaborators; inspected constructors do not allocate a factory, open a UOW, register facades or run authentication. Constructing them before the outer worker does not itself introduce untracked SQL.
- One real `_Clock()` retains the original memory `NOW`, draft expiry and context metadata. Sharing that fixed clock between repository and service replaces two equally valued original clock objects without changing time in this singleton. There is no `case.clock` use or mutation. No claim of session/passkey/source-receipt verification or family qualification is justified by this adult staging path, and the proposal correctly states that limitation.
- The empty accepted phase yields the actual identity services/factory with zero originals and no household/subject seed. One canonical worker then commits the exact seed and uses one owned original for staging/readback/rollback. Seed returns None; reads return a built-in tuple/scalar. No nested canonical worker, second factory, raw engine path, local close or manual cleanup is proposed.
- The real profile facade otherwise has the necessary fields: scoped UUIDs, adult/no guardian, active, generation/version 1, parseable original timestamps, null persona/reminder/revocation and empty receipt tuple. The identified label minimum is not excused by those other valid fields.
- Removed imports `_repository`, `_uow_factory`, `memory_database` are used only by the replaced singleton in the current module. Inspected explicit producer imports and alias consumers do not use those re-exported names; direct memory-history consumers import their own memory fixture/factory from `test_sql_memory`. Keep all other legacy helpers/fixtures/imports unchanged. The new module alias imports an already-used module; it does not instantiate another fixture.

No additional source blocker was found in this bounded review. That statement does not clear R1 or establish collection/runtime success. Whole-module acceptance and the other memory/production consumers remain outside scope.

## Additional current source pins

| Source | SHA-256 |
| --- | --- |
| `adapters/sqlcipher/local_memory.py` | `e946a276dc1d9f75253684e28c775342aa66fdff2f7c4701b5f01549583d9395` |
| `adapters/sqlcipher/memory_repository.py` | `10306f143074f29050c680281f30f52862cbba593e798c208f4ff0bee497bb1f` |
| `adapters/sqlcipher/identity_repositories.py` | `e9bc99be0288b532cc5d96931cd2ba6584e60140db9cd1a58c8f8d3195ca3251` |
| `domain/profile.py` | `bdb31f330737d98e1c783c30ac15e335eee35a792a05d26e5838683d0820b18d` |
| `tests/owner_lockout_support.py` | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |

Paths in the first four rows are under `apps/core/src/tuntun_core/`. ROOT and the candidate author were notified of R1 before application. Only this Markdown review was written.
