# Durable search subject binding reconciliation

2026-09-24. SOURCE ONLY. No production/test edits or runtime. ROOT owns runtime.

## Explicit migration sequencing decision

ROOT superseded the earlier reservation after source confirmation that the actual
head remains `0024_installation_ownership` and neither proposed migration exists:

1. `0025_search_operation_subject_binding`, directly after actual 0024.
2. `0026_owner_lockout_transaction`, directly after search 0025.

The owner author is being notified by ROOT. This is an explicit coordination
decision, not an implemented migration, branch merge or silent renumber. Existing
owner plans, package mappings, Makefile checks and single-head assertions must be
reconciled before either migration is dispatched. No historical migration edits.

## Accepted dependency, not this task's write scope

The accepted shared capture/start slice freezes the actual subject before persona,
binds the exact original ProviderTurnContext, transfers that snapshot into the
genuine start permit, and checks current generation/deletion inside its original
SQL writer. It does not persist the subject or authenticate a process lease.

`search_status_repository.py:361–490` already has the correct same-writer insertion
point; `verify_started_in_uow:492–529`, `_household:1476–1523`, and `_prove:1659–1736`
are relevant mandatory readback/projection-validation paths. The proposed sidecar
cannot be an optional production-only read enhancement: current/admission-index
records with missing linkage remain unresolved, never guest or fresh epoch.

## Newly confirmed boundaries

- The former `bootstrap/lifecycle.py` fstat-only direct/copy authority defect is
  repaired and separately accepted in
  `.superpowers/sdd/core-process-lease-root-acceptance.md`: genuine acquired
  instance registration, retained original native custody, serialized read/release,
  sticky invalidation and unresolved-release retention. ROOT's fresh25 and static
  gates are terminal. This plan consumes that accepted dependency, not its old
  vulnerable beforeimage. It does not claim immunity to arbitrary same-process
  private descriptor close/reuse or out-of-band unlock.
- `bootstrap/container.py:2776–2832`: the genuine lease is acquired before the
  existing privacy epoch/bridge/repository are created. BudgetEvidenceService is
  already injected when the repository is created. Task1 keys are acquired only
  immediately afterward. A durable MAC key choice must use an actual configured
  retained key source, not the later caller-supplied controlled-search root.
- `adapters/sqlcipher/engine.py:15–30`: engine URL is `sqlite://`; the actual database
  path is closed over in its creator. Inspecting public `engine.url.database`
  cannot prove this lease's state-root/database relationship. Acquired lease
  identity alone is not database-target binding or restart authority.
- Repository-wide source search finds no production `DELETE FROM
  search_status_current` writer. The existing owned unsent-route remover
  (`search_status_repository.py:2320–2520`) deletes only its route index/canonical
  source, then retains the original current operation as `closing`, with original
  accounting proof and native candidate acknowledgment. A new sidecar must survive
  that removal. It cannot be deleted merely because a route index was removed.
- Existing transition writes explicitly reject cleanup/terminal events requiring
  separate writers (`search_status_repository.py:804–825`). Do not invent a
  terminal/current-erasure path to make a persistence task look complete. Last-owner
  sidecar deletion requires the later authentic lifecycle/current-removal writer;
  it is not a standalone delete method or cascading FK in this prerequisite.

## Claims intentionally withheld

No profile quiesce, deletion success, restart takeover, old missing-link backfill,
household-wide interruption, provider/accounting uncertainty bypass or installed
recognition authority. Historical sidecar verification will authenticate original
facts and route equality, not renew identity expiry or require a still-active
subject. Original completed-history retention remains unchanged.

The acquired-lease prerequisite is accepted without migrations or search API
changes. ROOT's actual production baseline now demonstrates a held/correct-target
control and two genuine failures: released original lease and a genuine factory
targeting `other.db` instead of configured `tuntun.db`. Its assertions remain
ROOT-owned in `test_search_process_binding_baseline.py`; no synthetic guard or
future table API is used to obtain that RED.

The full persistence plan is not dispatch-ready until complete
same-writer code, all mandatory projection reads, actual key/target wiring and the
real removal boundaries are specified and independently reviewed.

## Explicit next functional boundary adopted by ROOT

ROOT adopted `docs/superpowers/plans/2026-09-24-search-process-binding-first.md`
with its `2026-09-24-search-process-fixture-roots.md` appendix as the earlier
independently functional task: mandatory original/factory/native configured target
and acquired-lease check inside actual start. This closes the genuine two baseline
defects without partially activating sidecar reads/writes. Subject compatibility
in isolated low-level tests remains unchanged for that task; actual production's
accepted exact-context subject capture is still mandatory.

The full durable plan is not narrowed or declared complete. Search0025 schema,
purpose-separated retained budget-key MAC, mandatory admitted projection reads,
unbound-legacy denial and authentic captured positive-fixture conversion remain
the next coherent activation. Receipt turnover and existing consented answer
fixtures require real same-producer next-turn capture and their original subjects,
not synthetic positive linkage or fabricated guest backfill. The separate shared
capture appendices are retained for that work, not run by the process prerequisite.
