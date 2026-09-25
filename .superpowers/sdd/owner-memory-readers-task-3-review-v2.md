### Spec Compliance

- ✅ **Compliant.** The v1 Important finding is corrected without weakening the authenticated direct-action boundary. `_validated_direct_delete` no longer requires a non-null actor binding, while it retains exact `StagedActionProposal`/`ValidatedActionProposal`/`MemoryActionDraft`/`ActionBinding` types, strict model reconstruction, canonical origin and provenance receipt, safe authority generation, pending status, no execution receipt, valid UTC interval, and exact household/proposal/action/resource scope (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py:333-382`). The caller still derives the target only from the authenticated draft and compares its subject, memory ID, and expected version with the exact record metadata before counting (`owner_memory_snapshots.py:198-216`).
- ✅ The new regression is materially authenticated rather than a fabricated object test. It creates a real active subjectless conversation session, issues a local source receipt, attaches canonical provenance, stages/encrypts through the production proposal service, reloads through the real UoW/service path, and proves a null actor with an exact child target yields one pending deletion and its exact expiry boundary (`tests/integration/storage/test_owner_memory_snapshots.py:202-303`, `test_owner_memory_snapshots.py:664-718`). This matches the canonical contract, where `ActionBinding.subject_id` is `UUID | None` (`packages/contracts/src/tuntun_contracts/actions.py:785-796`).
- ✅ The correction retains the canonical authentication path: `reload_validated_in_uow` locks through the registered repository, opens the encrypted draft, requires exact persisted binding/ordinary projections, and verifies persisted provenance and attestation scope (`apps/core/src/tuntun_core/services/actions/proposals.py:360-367`, `proposals.py:410-435`). Subjectlessness changes neither target selection nor provenance validation.
- ✅ All other Task3 behavior remains as accepted in the v1 review. The two action-repository files are hash-identical to v1, and all four supplied v2 SHA-256 values match the current frozen source/test files. Candidate and pending scans remain body-free and keyset-bounded, counts remain exact at 0/64 with failure on the 65th qualifier, versions remain exact safe integers, and the canonical scalar action-row handoff retains the existing facade, transaction, parser, and error semantics (`owner_memory_snapshots.py:33-218`; `apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py:272-391`).
- ⚠️ **Cannot verify from Task3:** Task4 must strictly reconstruct candidate scalar values, call pending facts only after BODY/OPAQUE authorization, and use `next_change_at` in its final elapsed-scan guard. Those remain explicitly assigned consumer requirements and are not claimed by Task3. Root's separately run mutation regressions and fresh execution of the added regression are complementary external gate evidence.

### Strengths

- The fix is the minimum semantic correction: one invalid non-null-actor condition is gone, but no scope, target, status, time, provenance, envelope, or strict-type check was relaxed.
- The regression distinguishes actor from target at every layer: actor and authority generation are null, while the authenticated draft preserves the exact child subject, memory UUID, and version (`test_owner_memory_snapshots.py:686-698`). Its final assertions prove exact count and transition-time behavior, not merely absence of an exception (`test_owner_memory_snapshots.py:714-718`).
- `MemoryPendingFacts` remains frozen and rejects Boolean/non-integer/out-of-range counts and impossible erasure/count combinations (`owner_memory_snapshots.py:33-49`). The direct-action loop continues to authenticate every indexed candidate before applying exact target/version qualification (`owner_memory_snapshots.py:182-218`), so the correction introduces no opaque/body fallback or second policy authority.
- The report records meaningful RED→GREEN evidence at the former failing condition, a fresh required four-suite gate of **220 passed**, clean Ruff/format checks on all four owned files, and strict mypy success on both production files. No broad suite was repeated for this review because source inspection and stable hashes resolved the correction directly.

### Issues

#### Critical (Must Fix)

None.

#### Important (Should Fix)

None.

#### Minor (Nice to Have)

- The required pytest gate still reports the inherited LangChain pending-deprecation warning, and strict mypy still notes the existing unused `LocalAuthentication` configuration section (`.superpowers/sdd/owner-memory-readers-task-3-report.md:184-217`). Neither originates in Task3, but both remain recorded for the owning dependency/tooling cleanup.

### Focused v2 verification

- Inspected the correction delta at the former failure point and the complete new subjectless regression.
- Rechecked the retained direct-action scope/target/time/strict-model conditions and canonical service authentication path.
- Recomputed all four frozen file hashes; each matches `owner-memory-readers-task-3-v2-hashes.json`. The action repository source and test remain byte-identical to the previously reviewed v1 versions.
- Did not rerun the reported broad suites; no unresolved source doubt required an additional synthetic check.

### Assessment

**Spec Compliance:** PASS

**Task quality:** Approved

**Reasoning:** The sole v1 Important mismatch is fully resolved. Canonical authenticated subjectless actors now contribute pending facts, while exact draft target/version matching, provenance/envelope authentication, strict immutable output, bounded scans, and the existing worker-facade/transaction restrictions remain intact. There are no remaining Critical or Important Task3 findings; Task4-only consumption requirements stay outside this gate.
