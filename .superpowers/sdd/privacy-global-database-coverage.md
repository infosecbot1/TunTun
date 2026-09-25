# Global privacy budget: database producer coverage audit

2026-09-21. Read-only source audit; only this report written. `core/` below means
`apps/core/src/tuntun_core/`. Read both requested scope/budget design inputs.

## Verdict and exact scope

The actual native-enabled `ProductionContainer.build` graph covers every found
producer of `budget_reservations` and the associated mutable transport/usage fields
of `provider_calls` with its one `PrivacyOperationTracker`. No composed producer
omitting that tracker, second production Guard, or alternate producer UoW was found.
This is a source/composition invariant, NOT a property of arbitrary instances of
`BudgetGuard`, `ProviderGateway`, `AttemptRunner`, or the tracker alone.

The proposed closed-global tracker proof can establish producer drainage for that
graph once bound to those exact owner/factory objects. It cannot establish that
every SQL writer, every process, or every provider network activity has stopped.
The native-unbound production mode cannot issue this proof. Scope is the entire
reservation database of the composed owner, with no household filter or claim of
independently authenticated household provenance.

## One owner and every reservation producer

- `core/bootstrap/container.py:2306` constructs native authority only when enabled;
  `:2315` constructs the one tracker. `:2402-2416` passes it and the supplied UoW
  into Core; `:2506-2511` passes that tracker and Core's Guard to the coordinator.
- Core `container.py:1217-1222` checks exact tracker type and native authority
  identity. `:1231`, `:1248`, `:1258`, `:1264` bind the same factory to the sole
  Guard, provider-call repository and gateway; the gateway uses that same Guard.
  The route authorizer is built with the same factory/authority at `:1654-1658`.
  The existing expiry reconciler receives that factory and Guard at `:2449-2452`.
- Application-wide constructor search found `BudgetGuard(...)` only at `:1248`,
  `ProviderCallRepository(...)` only at `:1258`, `ProviderGateway(...)` only at
  `:1264`, and production `CoreContainer(...)` only at `:2402` (tests excluded).
- `core/services/budget/guard.py:94` is the sole insertion entry; `:177` inserts
  reservations and `:213` writes the canonical turn mapping in its transaction.
  Its application callers are `providers/attempts.py:655` and
  `search/consent_budget.py:46`; no third reservation producer was found.
- `providers/attempts.py:198-214` requires an admitted exact turn and enters the
  tracker before work. Both `run` (`:231`) and `stream` (`:302`) enclose reserve,
  authorization, invocation, durable completion and terminal accounting.
  `:202` permits untracked standalone construction, but no composed caller omits
  the argument. This optional seam alone is not an observed production escape.

## Provider, Qwen, search and PTT lifetimes

- Qwen fallback composition `container.py:1136-1148` uses the Core Guard and shared
  tracker. `_DetachedProviderTurnAttempts` (`:686`) drops reservation bookkeeping,
  not operation ownership. Both router branches invoke that runner
  (`providers/router.py:69,129`). A direct router call with no admitted turn fails
  before reserve; a call with an admitted turn remains visible to global drain.
  Missing automatic cancellation ownership can make drain time out, not pass early.
- Gateway `providers/gateway.py:130-164` performs call begin and `Guard.mark_sent`;
  `:293,330` marks invocation; `:191-226` joins every call-finish task even after
  cancellation. The enclosing runner body remains live throughout these awaits.
  Repository `providers/call_repository.py:289-291` joins usage write and commit.
- Runner `_settle`/release (`attempts.py:800-839`) join their terminal child through
  `_stream_cleanup.py:9-25`. Stream cleanup closes source and iterator before
  settlement (`attempts.py:597-642`); failed source close marks sticky coverage
  failure at `:212-213`. Yield suspension does not remove the operation body.
- Controlled search takes the same factory at `container.py:2777`, same Guard and
  gateway at `:2793-2799`, shared tracker at `:2844-2845`, and passes the tracker
  to the nested reasoning runner at `:2901-2906`. First-pass reserve uses the same
  Guard through `SearchBudgetService` (`:2866`). First-pass execution needs the
  outer workflow operation; it does not independently enter the tracker.
- Search starts its operation before deciding/reserving (`search/workflow.py:810`;
  `search/operation_handoff.py:125-132`), keeps a suspended body across pending plan
  (`:141-147`), resumes the exact body for answer (`:149-166`), and finishes only
  after work/cleanup (`:169-195`). First-pass scope binding and terminal tasks are
  joined by `search/provider_execution.py:449-475,550-553` before this body ends.
  Search route consumption inserts its provider call at
  `search/route_authorization.py:1273`; its caller is inside this same workflow.
- Installed PTT takes Core's tracker and verifies coordinator identity
  (`bootstrap/installed_live_cloud_production.py:765-775`), then passes Core's
  gateway, Guard and tracker into the factory (`:796-806`). Factory
  `adapters/openai/poc_voice.py:390-406` enters a PTT operation before transport
  creation and supplies its attachments; its runner gets the tracker at `:422-428`.
  `poc/ptt_execution.py:63` starts the body; `:179-234` joins transport close before
  ending it. Remaining attached descendants keep the tracker entry pending.
- Response receipt binding changes only the succeeded/finished call's response
  commitment (`providers/response_receipts.py:128-140`), not transport/usage state.
  It cannot create an open reservation or convert terminal rows back to live work.

## Late SQL commits and concurrent terminal writers

`adapters/sqlcipher/async_unit_of_work.py:147-192` joins the actual executor call
under cancellation; `run_sync` uses it at `:358`, commit at `:394` and transaction
entry at `:327`. Thus a tracked producer's Python body cannot finish while its
reserve/mark-sent/usage SQL commit is still running. The shared factory owns one
executor (`:464-470`) and transaction lock (`:316`); sync UoW uses BEGIN IMMEDIATE
(`adapters/sqlcipher/unit_of_work.py:71`). Use the design input's native scope check
INSIDE that acquired transaction before each SELECT, and revalidate after commit.

Other real writers are outside producer drain and must not be mislabeled covered:

- Expiry/restart reconciler selects open rows and calls Guard terminal helpers in
  one UoW (`budget/reconciler.py:47-113`). Per-turn Guard reconciliation is another
  terminal-only consumer, not a producer of new reservation/transport evidence.
- Identity revocation uses the exact same factory, merely cast to its protocol
  (`container.py:3875,3883,3944`). `identity_repositories.py:2258-2267` updates only
  open reservations to settled; `:2384-2387` closes started calls conservatively;
  `:2428-2443` releases a proven-unsent reservation. These actions never reserve,
  begin network invocation, or append fresh usage. Search route revocation similarly
  releases proven-unsent rows (`search/route_authorization.py:763-821`).

If such a terminal writer commits first, all-open's subsequent open-row SELECT
excludes those rows. If all-open owns the transaction first, the other writer waits
and then sees terminal state/its existing conflict behavior. Neither interleaving
introduces live producers or permits duplicate selection within a batch. Do not
expand this work into changing those existing revocation accounting semantics;
an open-row sweep does not certify historical terminal-row ledger completeness.

## Standalone paths and minimal internal binding

The installed live CLI builds the SAME production graph using `access.uow_factory`
(`installed_live_cloud_production.py:566-579`) but leaves privacy enabled at its
default False (`container.py:2262`): its tracker is unbound, so closed proof must
reject it. Both normal roots acquire `core-process.lock` before Core construction
(`container.py:2279`; `bootstrap/lifecycle.py:76` uses exclusive nonblocking flock).
This is normal-root process exclusion, not a universal database writer lock.

There is a separate paid speech-activation commissioning CLI factory
(`cli/commands/providers.py:132`). Its gateway writes authority/usage under
`runtime_settings` (`providers/openai_speech_activation_commissioning.py:749-888`,
keys at `:1383-1388`), not `budget_reservations` or `provider_calls`. It is outside
this reservation-drain invariant; do not claim this proof drains that CLI's traffic.
Backup/recovery/migration factory constructors do not create reservation producers.

No additional operation entry or cancellation mechanism is indicated by this
audit. The missing all-open seam is an internal composition-owned binding of the
exact tracker + native authority + Core Guard + shared UoW + existing reconciler.
Build it where those concrete objects coexist, validate their actual identity
relationships, and keep the opaque closed proof tied to that issuer/factory.
Require the same concrete owner in the privacy adapter and SQL reconciler; reject
foreign factories/Guards, native-unbound trackers and forged/stale observations.
Never let `covers_database=True`, an activation household, a database path string,
or a caller-created tracker stand in for this inspected graph. Do not grant a
generic separately assembled Guard a whole-DB proof merely because it uses SQLCipher.

Focused future witnesses: native production wiring identity; all three actual
producer paths held before reserve and during SQL commit; search pending handoff;
PTT retained close descendant; wrong-factory/Guard/unbound rejection; concurrent
terminal revocation/expiry; reopen before UoW acquisition and between batches.

No tests, dependencies, network, listeners, robot, credentials, installed database
access or Git writes were performed. Existing source/test changes untouched.
Read commands are terminal; no child agents or process/session handles remain.
