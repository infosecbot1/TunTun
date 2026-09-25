# Dependency-direction repair preflight

Diagnosis only; no source/test edits or execution. Root reproduction is the evidence for the current gate failure. The detector in `tests/contract/test_dependency_direction.py:25–49,75–86` walks all AST imports, including TYPE_CHECKING; each offending from-import contributes its base and imported target. Four reported entries therefore represent two real import sites, not four defects.

## 1. Owner passkeys: annotation-only repair

`services/auth/owner_passkeys.py:68–69` imports concrete AsyncUnitOfWorkFactory only under TYPE_CHECKING. Its sole use is `require_uow_factory` at363–365: runtime behavior is exact object identity, not a concrete-class check. The constructor already accepts the local `_UowFactory` callable protocol at94–95,134 and retains that same object.

Minimal correct change: remove that TYPE_CHECKING adapter import and annotate `require_uow_factory(self, factory: object) -> None`. Keep `if factory is not self._uow_factory: raise TypeError("owner_privacy_factory_mismatch")` byte-for-byte. This describes an identity-check input honestly; it does not replace a runtime concrete authorization requirement with a permissive Protocol. Remove TYPE_CHECKING from typing imports if then unused.

Actual caller `adapters/sqlcipher/owner_privacy_views.py:51–63` already owns composition validation and calls this identity check on every source validation. Neither signature generalization nor a callable lookalike should change runtime acceptance.

## 2. Privacy boundary: genuine composition-owned factory invariant

`services/privacy/reconciliation_boundary.py:11` is a runtime adapter import. `_require_graph` at185–215 requires **exact AsyncUnitOfWorkFactory** and identical references across core, guard, provider-call repository and reconciler. Deleting its exact-type condition, comparing only types of two supplied objects, using isinstance, or accepting a duck factory would weaken accepted authority.

Recommended minimum: put the concrete **CoreContainer-owned factory binding invariant** on CoreContainer, not an injected checker:

```python
def require_sqlcipher_factory_binding(self, factory: object) -> None:
    if (
        type(self) is not CoreContainer
        or type(factory) is not AsyncUnitOfWorkFactory
        or self.sqlcipher_uow_factory is not factory
    ):
        raise RuntimeError("privacy_reconciliation_composition_invalid")
```

The exact method name is internal, but its three conditions are mandatory. CoreContainer is the real composition owner, already imports/constructs the SQL factory, and already enters this boundary through `from_production_core` (`container.py:3003–3008`; boundary141–170). This is a current ownership check, not a arbitrary adapter type-check helper or registration indirection.

At **every** boundary `_require_graph` invocation, call the real class implementation unbound:
`CoreContainer.require_sqlcipher_factory_binding(self._core, self._uow_factory)`.
Use a normal explicit CoreContainer import in that existing composition-bound method, consistent with the explicit import already used by `from_production_core`; no importlib/string/module-name probing. Do not call `self._core.require_...()` virtually and do not accept an injected callable/Protocol. Thus a duck/subclass core or instance-level no-op cannot redefine admission.

Remove only the now-centralized exact-factory/core-factory clauses from the large conjunction, or retain the core identity clause redundantly. Keep **all** guard/coordinator/provider/reconciler/native authority/tracker/session type and identity checks unchanged. Both construction and every later scope/proof revalidation already invoke `_require_graph`, so drift remains rejected after initial composition. The Core exact-self check also reinforces later checks, rather than trusting only construction.

The stored factory annotations in boundary constructor/ClosedGlobalQuiescenceProof can become `object`: this module only retains, passes and compares that identity, and does not invoke its SQL API. The new unbound composition check supplies the exact runtime proof on use. Do not export a new generic factory capability, move AsyncUnitOfWorkFactory into services, or change its implementation.

## Minimum proposed files and witnesses

Source: only `services/auth/owner_passkeys.py`, `services/privacy/reconciliation_boundary.py`, and `bootstrap/container.py`. No `bootstrap/action_memory.py`, staging, DTO, global detector or adapter factory edit. Root must grant this manifest after coordinating frozen accepted sources.

Tests: extend `tests/unit/privacy/test_reconciliation_boundary.py` and existing `tests/unit/api/test_owner_privacy_read.py` (or the existing actual-passkeys storage module if that fixture is the smaller honest place for identity checks). Exact new behavioral witnesses before implementation:

- Positive actual CoreContainer/factory/current graph still issues and validates the same scope/proof.
- Duck core carrying all expected attributes fails even when its `require_sqlcipher_factory_binding` attribute is a no-op; Core subclass likewise fails.
- A callable factory lookalike substituted **consistently into every graph owner** fails exact-factory admission (identity-only validation would incorrectly pass).
- Actual but foreign factory replacement in core only, guard only, provider repository only, or reconciler only fails; post-issuance changes invalidate existing scope/proof. Restore every mutation in finally.
- An instance-level method override cannot bypass the unbound class call.
- Owner passkeys accepts the retained identical factory, rejects a distinct real factory and rejects an equivalent/callable lookalike with the unchanged mismatch error.

Existing concrete coverage: boundary test `test_boundary_retains_exact_accounting_owners_and_rejects_graph_drift` at361–396 checks native tracker/guard/core-factory replacement; `test_composition_rejects_foreign_graph_owners` at401+ and `test_composition_rejects_foreign_guard_uow_authority_and_unbound_tracker` at453+ cover mismatched actual owners. Do not replace these with a fake checker.

Focused regression gates after an authorized implementation window: unchanged `tests/contract/test_dependency_direction.py`; `tests/unit/privacy/test_reconciliation_boundary.py`; `tests/unit/api/test_owner_privacy_read.py`; `tests/integration/storage/test_owner_privacy_views.py`; `tests/integration/storage/test_production_owner_passkeys.py`; and the actual graph/proof `tests/integration/privacy/test_global_reconciliation_runtime.py` plus `test_global_reconciliation_sql_lifetime.py`. Root should sequence ordinary fixture imports after Task2C source freeze. No gate was run here.

## Decision boundary

This is a small, genuine responsibility relocation to the existing concrete composition owner, not a new authority model or product-policy decision. It needs explicit source authority and the regression witnesses above, but no permissive new port. A full boundary-module move/split would touch many service consumers and proof identities and is unnecessary. Merely hiding the existing import or injecting a successful callback is rejected. If the Core-owned method cannot remain exact, unbound and current on every use, stop rather than weakening the accepted graph.
