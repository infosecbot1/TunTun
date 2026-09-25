# Dependency-direction repair — independent review v1

## Verdict

- **Spec: Compliant.** The five-path correction removes the two service-layer
  adapter imports without weakening runtime identity checks. Exact SQLCipher
  factory ownership now lives on the production `CoreContainer`, and the privacy
  boundary invokes that concrete implementation unbound on every graph check.
- **Quality: Approved, pending the reported final covering gate.** No Critical,
  Important or Minor finding was identified. The focused RED/GREEN evidence and
  frozen packet are meaningful, but the author report explicitly says final
  session `85361` was still live; this review does not infer its result.
- This is a dependency/ownership repair only. It does not accept new privacy,
  authentication, transaction or approval behavior.

## Findings

### Critical

None.

### Important

None.

### Minor

None.

## Spec evidence

- `apps/core/src/tuntun_core/services/auth/owner_passkeys.py:360-362` now accepts
  an opaque annotation while retaining the exact same runtime identity comparison
  and `owner_privacy_factory_mismatch` error. The removed import was type-only;
  no authentication, UoW use, ownership or authorization path changed.
- `apps/core/src/tuntun_core/bootstrap/container.py:1202-1209` places the nominal
  adapter check at the real composition owner. It simultaneously requires exact
  `CoreContainer`, exact `AsyncUnitOfWorkFactory`, and identity with the core's
  retained factory. This is not a structural/callable lookalike check and cannot
  be satisfied by a substituted service object.
- `apps/core/src/tuntun_core/services/privacy/reconciliation_boundary.py:183-216`
  imports the real container only at the already established composition boundary
  and calls `CoreContainer.require_sqlcipher_factory_binding(core, factory)`
  unbound. A subclass/duck override therefore cannot virtual-dispatch a no-op.
  The previous direct adapter type clause is the only graph condition removed;
  retained core/factory identity plus authority, tracker, route authorizer,
  coordinator, sessions, budget guard, provider gateway, provider-call repository
  and reconciler checks all remain.
- The boundary continues to run `_require_graph` at its existing issuance/current
  validation sites. `ClosedGlobalQuiescenceProof.require_current` still fences
  through the boundary twice and separately verifies operation/reconciler identity
  at `reconciliation_boundary.py:366-378`. Its distinct native-current contract at
  `:380` onward was not modified.
- Opaque `object` annotations on the boundary/proof factory fields remove the
  service-to-adapter dependency but do not broaden admission: the unbound core
  method provides the nominal check first, while all retained owner identities
  still compare the same object.

## Test and quality evidence

- `tests/unit/privacy/test_reconciliation_boundary.py:35-75` starts with a real
  `NativeCase`, issues an actual scope and budget proof, then substitutes both a
  duck and a `CoreContainer` subclass carrying all graph fields and a virtual no-op
  checker. Both scope and existing proof reject; restoration then proves the
  healthy graph still validates.
- `test_reconciliation_boundary.py:78-118` consistently substitutes a callable
  lookalike across every retained graph reference and separately installs a
  distinct real factory at core, guard, provider repository and reconciler. Both
  scope and proof reject each drift. Mutations are restored in `finally`, the
  foreign real factory is closed, and healthy validation is repeated.
- `test_reconciliation_boundary.py:121-124` proves the genuine exact slotted core
  cannot receive an instance-level checker override, rather than inventing an
  impossible exploit. The duck/subclass cases cover the realistic virtual-bypass
  risk.
- `tests/integration/storage/test_production_owner_passkeys.py:451-462` uses the
  actual owner service and private SQLCipher factories. It accepts the retained
  factory and rejects a distinct real factory, a callable lookalike and an
  arbitrary object with the unchanged error, closing both factories in `finally`.
- The unchanged dependency detector is exercised as the initial behavioral RED;
  no allowlist, hidden import, dynamic adapter import or detector edit appears in
  the packet. The author records corrected behavioral RED as **4 failed / 7
  passed**, where only the missing concrete-core rejection remained, followed by
  **13 passed** focused GREEN. Ruff, format and strict mypy are reported clean.

I read the complete brief, report and exact five-path beforecopy-relative packet
(SHA256 `6e0c4b6c7a3bcfcbabaf8086b5824ca9f3da79215cabb81689fd72ba22537aa3`).
No test, import or suite was rerun because the separate final gate was live. No
source, test, Git, dependency or external state was changed; only this report was
written.

## Pending gate / cannot verify here

- Final seven-module session `85361` was pending in the supplied report. Root must
  obtain its terminal result before component acceptance; focused GREEN and clean
  statics do not substitute for that gate.
- This bounded packet does not independently re-prove every privacy runtime or
  SQL lifetime scenario. Those are represented by the pending covering modules.
- It does not verify approval producer/resolver/read behavior, installed services,
  native hardware or deployed database operation. No such claim follows from a
  dependency repair.

## Assessment

- **Spec compliance:** Approved.
- **Task quality:** Approved, conditional only on terminal success of the already
  running final covering gate.
- **Scope:** Exact dependency ownership and preserved runtime graph/auth identity.
