# Owned ordinary removal dependency decision

2026-09-23. Bounded source-only review by `/root/unsent_owner_bridge_design` and
root readback273505/17635e. This is full-integration design input, not its execution
release. Native observer implementation is a separate current task.

## Use the existing handoff's dependencies

`close_owned_turn(handoff, record, cleanup, reason)` must use only the actual
handoff-held native factory, status repository and bridge. Begin with exact
`handoff._cleanup_owner(record, cleanup)` and `handoff.routes is self`. Then
prepare the bridge attempt, create the original from `handoff._uow_factory`, note
that exact original before entry and later bind its real transaction identity.
All context stays invocation-local; the shared lifecycle must not retain a
handoff/record or create another bound service.

Do not add independent status/repository constructor dependencies to the lifecycle
or compare its historical `_uow_factory` callable identity with the handoff's.
The real fixture deliberately uses an observing callable returning the genuine
original. Exclusively using the handoff-held factory eliminates competing choice.

The repository's own worker facet must validate preparation-token/transaction
binding even for read-only capture and checked-empty results. A repository from
another bridge must reject before any finance/source/outbox mutation; checking
only the later write would leave empty capture unguarded. The sealed writer then
claims through that same facet. No copied entry return value replaces the noted
original. Source-capture provenance is a separate next design check.

## Current source wiring

- container.py2583 creates bridge/repository with its exact facet.
- container.py3232 supplies the lifecycle and workflow's factory/bridge/repository.
- workflow.py896 forwards those same dependencies to the handoff.
- SearchRouteRevocationEffects uses the passed original to enqueue in that same
  transaction; no new outbox factory dependency is necessary.

## Exact interface/caller surface

- Split route/citation lifecycle protocols in operation_handoff.py; both live
  `_clean` close sites invoke mandatory owned route cleanup.
- Extend the workflow route lifecycle port and constructor method validation;
  extend handoff/workflow repository protocols with capture/removal methods.
- Use TYPE_CHECKING owner imports in route_authorization.py to avoid a new runtime
  import cycle. No production container constructor change is needed for this
  dependency decision.
- Migrate persistence tests at505/613 through the genuine cleanup owner.
- Update composition `_RouteLifecycle` and `_NoResources` route doubles with the
  mandatory method; they cannot provide positive cleanup proof by doing nothing.
- Handoff route observers/monkeypatches must observe the owned method, while
  citation observers stay turn/reason based.
- Genuine lifecycle constructors in operation_budget_drain, operation_engine_handoff,
  search_receipts and global_reconciliation_runtime need no new dependency args.
- Extend guest-bootstrap composition evidence that handoff retains the workflow's
  exact repository/factory.

Standalone unowned `_direct` does not gain authority from this change. Its indexed
destructive path requires the separate whole-set guard, while genuine historical
ownership/removal remains required later. Never add optional ownership fallback.
