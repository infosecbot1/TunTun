### Spec Compliance

- ✅ Spec compliant. The task adds the required `reads: OwnerReadPorts` runtime field and constructs it exactly once from the existing household/factory/clock/keys/auth bundle (`apps/core/src/tuntun_core/bootstrap/owner_mutations.py:39`, `apps/core/src/tuntun_core/bootstrap/owner_mutations.py:103`). The read builder requires the production passkey service and identity equality across the sessions slot plus the other four auth slots before constructing a source (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:34`, `apps/core/src/tuntun_core/bootstrap/owner_read_views.py:41`), delegates the household-bounded passkey wrapper only after exact-context/household validation (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:49`), wires the four concrete sources, and assigns all fifteen remaining ports to a bounded unavailable callable (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:56`, `apps/core/src/tuntun_core/bootstrap/owner_read_views.py:60`). The sole passkey production edit is the required in-UoW current-authority guard before credential projection (`apps/core/src/tuntun_core/services/auth/owner_passkeys.py:997`, `apps/core/src/tuntun_core/services/auth/owner_passkeys.py:1001`).
- ✅ The new tests cover one-call runtime wiring and exact dependency identity (`tests/unit/api/test_owner_read_composition.py:179`), split/incomplete auth rejection before source construction (`tests/unit/api/test_owner_read_composition.py:280`, `tests/unit/api/test_owner_read_composition.py:303`), passkey authority rejection before projection plus healthy and changed/revoked/owner-epoch/expired cases (`tests/integration/storage/test_owner_read_runtime.py:26`, `tests/integration/storage/test_owner_read_runtime.py:66`, `tests/integration/storage/test_owner_read_runtime.py:94`), real runtime source identity and exact DTO types (`tests/integration/storage/test_owner_read_runtime.py:301`, `tests/integration/storage/test_owner_read_runtime.py:311`), all fifteen explicit unavailable operations (`tests/integration/storage/test_owner_read_runtime.py:339`), sanitized unavailable HTTP behavior (`tests/integration/storage/test_owner_read_runtime.py:439`), final authority revalidation (`tests/integration/storage/test_owner_read_runtime.py:449`, `tests/integration/storage/test_owner_read_runtime.py:462`), and exact decomposed Unicode through direct and HTTP reads (`tests/integration/storage/test_owner_read_runtime.py:315`).
- ⚠️ Cannot verify from this Task 3 diff: Task 2's unchanged `SqlOwnerMetadataReader` internals must provide authority-before-metadata/decryption ordering, metadata-read rollback, explicit inactive/revoked unavailability, and the no-persona/memory/consent-body/biometric-decoding boundary. Task 3 correctly wires that concrete reader and exercises it with migrated SQLCipher, but those implementation guarantees live outside this five-file gate.
- ⚠️ Cannot verify from this Task 3 diff: Task 4's narrow unchanged DTO-validation repair is what preserves the exact stored decomposed label. This task supplies direct and HTTP assertions for `"Shalini e\u0301 🌻"`, but the normalization fix itself is cross-task code.
- ⚠️ Outside this task gate: installed `ProductionContainer`/listener/ingress behavior, real hardware/passkey ceremony, all nineteen concrete sources, final inactive/revoked visibility policy, Group 1 policy coverage, and project delivery remain explicitly unaccepted.

### Strengths

- The composition fails closed before source creation and uses object identity, not interface similarity, for all five auth slots (`apps/core/src/tuntun_core/bootstrap/owner_read_views.py:34`; rejection assertions at `tests/unit/api/test_owner_read_composition.py:300` and `tests/unit/api/test_owner_read_composition.py:331`).
- The passkey change is narrowly scoped to the requested guard and retains the existing projection and commit flow; the focused spy proves rejected authority cannot reach `list_active_for_subject_in_uow` (`apps/core/src/tuntun_core/services/auth/owner_passkeys.py:1001`, `tests/integration/storage/test_owner_read_runtime.py:26`).
- The integration proof is meaningfully end-to-end for this gate: migrated SQLCipher, production auth, runtime-owned reads, accepted in-process HTTP contracts, nonce/no-store behavior, unsupported 503 sanitization, and the post-source publication gate are all exercised without fake authoritative read DTOs (`tests/integration/storage/test_owner_read_runtime.py:142`).
- Frozen-artifact checks are consistent: HEAD is `f779ee813929fdcf142d4adc681d2704c83f3a09`; the two backup hashes and all five final hashes exactly match the implementer report; the supplied package names exactly five files; and a reverse dry-run of the package exited 0. The initial package display was tool-truncated mid-function, so only the omitted span was read under the reviewer rubric's narrow exception; no changed source was reread wholesale.
- The implementer's reported gate is precise: 226 selected tests passed with one identified inherited warning, five owned files passed Ruff/format/compile checks, and strict mypy reported no issues in the three production modules. Per the task-review rubric, that already-reported suite was not rerun because the diff raised no concrete unresolved doubt.

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None.

#### Minor (Nice to Have)

- None.

### Assessment

**Task quality:** Approved

**Reasoning:** The five-file change is narrowly scoped, fails closed on authority composition, preserves a single production auth service, wires the exact runtime dependencies, and supplies strong real-storage/in-process-HTTP regression coverage. Remaining uncertainty is confined to explicitly identified cross-task implementations and broader installed/project acceptance, not a defect in this Task 3 diff.
