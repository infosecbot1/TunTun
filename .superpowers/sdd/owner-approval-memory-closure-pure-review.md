# Memory closure pure-stage independent review

### Spec Compliance

- ✅ **Spec compliant.** The scalar protocol is cycle-free and contains only the
  prescribed scalar request identity, fixed closure grammar, actor, timestamp,
  and caller-owned transaction boundary; its runtime dependencies stop at
  `datetime`, `typing`, `UUID`, and `UnitOfWorkProtocol`
  (`apps/core/src/tuntun_core/services/actions/approval_closure_port.py:1-24`).
- ✅ The concrete writer has the mandatory structural evidence dependency and
  rejects every non-exact signer before retaining collaborators
  (`apps/core/src/tuntun_core/services/actions/approval_closures.py:20-30`).
- ✅ All scalar, cause/actor, and canonical storage-time checks precede the first
  evidence read. Namespace and cause reject string subclasses; IDs reject UUID
  subclasses while retaining zero UUID validity; version rejects `bool` and all
  values except exact integer 1; time requires an exact aware zero-offset
  `datetime` and the public 27-character canonical storage representation
  (`apps/core/src/tuntun_core/services/actions/approval_closures.py:32-69`).
- ✅ Canonical legacy `None` returns without a write. A selected format-1 request
  must be an exact, revalidated `ApprovalRequestEvidence` with the exact requested
  key and household. The writer derives the request commitment from its own exact
  signer and delegates the fixed closure value and first-slot/error policy without
  catching or translating repository errors
  (`apps/core/src/tuntun_core/services/actions/approval_closures.py:71-91`).
- ✅ The unit matrix covers both namespaces, all three causes, subject-null actor,
  consent/profile exact actors that differ from the requester, real signer-derived
  commitment, and exact timestamp-object forwarding
  (`tests/unit/actions/test_approval_closures.py:130-163`). Canonical legacy and
  strict pre-read scalar/cause/actor validation are covered at
  `tests/unit/actions/test_approval_closures.py:166-241`; year-1 platform-domain
  behavior and year-9999 forwarding are covered at
  `tests/unit/actions/test_approval_closures.py:244-268`.
- ✅ Returned request type/revalidation and exact key/household identity are tested
  independently of the spy's expected call arguments, so the service—not a
  mismatched script assertion—is the identity oracle
  (`tests/unit/actions/test_approval_closures.py:271-301`). Malformed selected
  requests and delegated read/write exception identity are preserved
  (`tests/unit/actions/test_approval_closures.py:304-333`).
- ✅ Both P2 amendments are present: canonical-time validation occurs before read,
  and constructor tests reject both an unrelated object and a signer subclass
  before evidence access (`tests/unit/actions/test_approval_closures.py:244-258`,
  `tests/unit/actions/test_approval_closures.py:336-355`).
- ⚠️ **Cannot verify from this pure diff:** real current authority, authenticated
  SQL request loading, repository chronology and immutable first-closure retention,
  caller-transaction rollback/atomicity, same-key production composition, and the
  nine mutation-owner/fixture paths. These are correctly excluded from the released
  three-path scope and explicitly disclaimed by the implementer
  (`.superpowers/sdd/owner-approval-memory-closure-report.md:132-146`). The controller
  should verify them only in the later shared-source/SQL release; this warning is not
  a defect in the pure stage.

### Strengths

- The port and concrete signer-backed implementation have clean, cycle-safe
  separation: identity owners can depend on the scalar protocol without importing
  approval models or identity runtime through the concrete writer
  (`approval_closure_port.py:1-24`; `approval_closures.py:9-17`).
- Validation order is explicit and fail-closed. Even the platform-sensitive year-1
  storage domain is checked through the same public helper used by the evidence
  model, while accepted timestamps are forwarded by identity
  (`approval_closures.py:63-69`; `test_approval_closures.py:244-268`).
- The scripted evidence object is narrowly scoped to interaction ordering: it proves
  same transaction, exact lookup inputs, read-before-write, exact model validation,
  and unexpected-operation rejection without pretending to provide authority or
  persistence (`test_approval_closures.py:38-82`).
- The report's scope claims agree with the diff. It does not overstate the scripted
  port as evidence of SQL retention, authority, chronology, or rollback
  (`owner-approval-memory-closure-report.md:132-146`).

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None.

#### Minor (Nice to Have)

- None.

### Review Checks

- Supplied review package SHA-256 verified exactly:
  `2f09bb3d862895babb7e5cd4b7cd1df608b7fdafdd2579a20da36ae7f2a2dde9`.
- The provided diff was read once as the complete three-new-file review view. No
  changed file was reread separately and no broader codebase crawl was performed.
- Per the bounded review instructions, no tests, imports, collection, SQL, source
  execution, Git, network, or live-system action was run. Root's reported fresh
  `38 passed` and static gates were not treated as substitutes for code inspection.

### Assessment

**Spec verdict:** Approved for the released pure three-path scope.

**Quality verdict:** Approved.

**Task quality:** Approved

**Reasoning:** The implementation is minimal, cycle-safe, validates the complete
grammar before evidence access, authenticates exact returned request identity, and
delegates commitment/first-closure semantics through the frozen real interfaces.
The tests exercise the required pure behavior without making cross-scope SQL or
authority claims.
