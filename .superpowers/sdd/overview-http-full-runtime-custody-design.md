# Design for review: same-owner full production HTTP fixture custody

**Decision status: not approved for implementation or execution.** This finite specification preserves all 8 original overview HTTP definitions / 12 cases and their actual full production composition. It authorizes no new fixture phase, lifecycle capability, authority or cleanup action. Source analysis only; no Python/import/static/native/runtime/network/listener operation or source edit was performed.

## 1. Purpose, alternatives and recommendation

The purpose is to run the original real login → DPoP → actual overview reader → post-reader revalidation, including genuine preparation/passkey consume/claim, on the already accepted issued-install database and sole observed factory. Keep the actual `ProductionContainer.build`, all four real production read-source bundles, actual `ActionMemoryRuntime`, native privacy graph, and original production construction order.

Options considered:

1. **Same owner, new pre-facade full-runtime custody capability (recommended for design review).** The actual builder receives one uncomposed factory, acquires its own real process lease and builds the whole graph. Test-only observers extend the existing owner's proof; production gates/policy remain unchanged. This has a concrete shared-lifetime approval cost.
2. **Continue with currently accepted views.** No existing view has the needed uncomposed factory/full graph. Retain all 12 HTTP cases as an explicit frontier and continue independent suitable work; do not run the legacy path.
3. **Extract/narrow/alter production dependencies.** Rejected for this migration. Dummy unused read ports lose coverage; injected production authority/borrowed lease, copied container assembly, relaxed provenance/layout checks or a new production shutdown policy change the requested contract.

No implementation is included. The design's new capability is expressly limited to a **constructed but never started** production graph and in-process HTTP requests. Production lifecycle startup, privacy activation/reopen, conversation admission, controlled search, external dispatch, backup/restore, credentials installed on a real account, and listeners/hardware remain outside it.

## 2. Immutable inputs and isolation

Reuse `issued_install`, its real test-kit verified preflight, `_prepare`, `_dispatch`, and `new_owner_custody` before dispatch without modification. The exact database path is `issued_install.layout.database`, and the main engine remains the single observed engine opened with the issued fixture's existing database key. No second owner-custody record, factory, migration, database or arbitrary temporary installation root is allowed.

A prospective selection point must be **before** the normal lockout-owner seed and `build_test_task1_accounting_factory`/`build_task1_sqlcipher_uow_factory`. Those builders already register facades and cannot serve as inputs to full production installation. Construct the existing exact `AsyncUnitOfWorkFactory` class once on the observed engine, with existing constructor/call/native observers already active. Production itself installs its base/accounting/identity/action/memory/timer/lifecycle facades and commit signals. Require no originals before and immediately after construction; preserve duplicate/late-registration guards unchanged.

Keep the original HTTP logical owner/credential seed via the existing `passkeys._seed_owner_and_passkey(..., custody=...)`, not a second preseeded lockout owner. Preserve actual EC key generation, original UUIDs/credential ID/user handle/generation, RP/origin and sealed owner label. Its SQL remains synthetic test input; actual subsequent WebAuthn verification and DPoP issuance remain genuine service operations. No qualification or attended-installation inference follows.

Use one exact key bundle object for `StaticTask1IdentityKeyProvider(keys)`, returned graph validation and HTTP auth/read builders. Retain the original catalog and `BudgetEvidenceService` inputs. The production BudgetGuard—not a prebuilt test guard—owns accounting facade construction. Keep real original privacy ACK/audit adapter inputs and timer prompt test input, without calling their operational effects.

## 3. Account/path and synthetic keychain boundary

All path binding is derived from `issued_install.layout`, not user home, environment overrides or guessed installed paths:

- Create the real `ApplicationPaths` at `issued_install.layout.root` and retain its secure-path identities. Preserve `ApplicationPaths.revalidate()` and actual `ReleaseLayout.for_home` computation.
- A local test binding of the **container module's imported `owner_home` name** must resolve exactly the issued layout's home during construction. `issued_install` currently binds deploy modules, not this imported alias. This is a proposed test account boundary, not a production fallback. Require the resulting release layout equals the issued layout and root/data/database agree with the real ApplicationPaths fields that production checks.
- Enter the existing `installed_test_production_openai_runtime_identity` context on those exact application paths. It still writes the real fixed-path synthetic receipt and registration/anchor using its synthetic keychain, and restores its actual class/path bindings on exit. It is not an installation ownership issuer.
- Retain identity context result/receipt path and exact pre-entry binding objects; observe successful restoration or retain the actual restoration exception. The helper's global test-keychain dictionary resets on entry, so forbid nested/concurrent use. Do not broaden that helper or use real Keychain values. Temporary file production uses its original supported methods only.
- Provider-identity context exits after the synchronous full build as in the original helper. A separate account boundary used by a prospective fixture must restore no later than owner finalization and must not undo the issued-install patches or SQL/native observers. Local hook scopes must be independently owned; never call the shared pytest monkeypatch object's `undo()`.

The original test context's database secret differs from the issued database open key. Preserve and document the distinction: constructed backup/restore providers are present for real composition but never invoked by these HTTP cases. Do not align secrets by inventing credentials, reopen the database through those providers, or claim that inert backup/restore wiring was operationally verified.

## 4. Authority invariant

The real builder continues constructing `ClosedEnrollmentAuthority(..., execution_provenance="installed_intact")` on the exact factory/layout. No constructor patch, injected alternate authority, provenance rewrite, fence bypass, layout fallback or relaxed family guard is permitted.

Construction of that authority is not installed-intact proof: real scope acquisition still requires signed intent/ready records, actual installed ownership context, enrolled fence and exact SQL owner projection. Do not add forged closure or qualification records to pass a later operation. If a target operation reaches a missing genuine gate, preserve the denial and stop the proposed migration for design review; do not substitute an earlier/other denial for its positive oracle.

This design exercises unchanged production composition under an isolated **synthetic issued test installation**, not a real account installation or attended/home qualification. That provenance distinction is the reason this requires explicit review rather than inheriting acceptance from the existing `offline_fixture` views.

## 5. One test-only observation aggregate

If approved, a single aggregate would be rooted in the **existing** owner-custody record before full-runtime construction. It is not a new cleanup owner. Its retained fields must distinguish:

- setup stage and exact input identities;
- each actually constructed lease receiver/registration and acquisition outcome;
- actual complete or partial production/privacy/core/lifecycle objects and construction errors;
- initial immutable graph/authority observations;
- request workers and client settlement;
- primary body/setup error, versus sticky observation/terminal-proof errors;
- local patch/context restoration outcomes;
- final proof stage and actual lease release result.

A normal body failure is not automatically a custody-proof failure: resources may close when their actual terminal proof succeeds, while the original error propagates. Conversely, catching a proof error in test code must not erase it or permit owner cleanup. No mutable `closed=True` field serves as resource authority.

Reuse the existing owner allocation observers unchanged for factory constructor, original allocation/task, SQLAlchemy connection, qualified native binding and engine disposal. Do not replace the exact original/native handles, forge transaction outcomes or intercept SQL completion as success.

For production lease observation, the actual `CoreProcessLease` constructor/acquire/release path must continue to execute exactly once. Capture the exact receiver before acquisition can lose it on an exception (the real class creates/registers its receiver before opening the descriptor), then record genuine registered descriptor/stage outcomes. A test-local observation wrapper must delegate unchanged arguments/result/errors; it may record proof violations but may not replace acquisition with an existing lease, suppress an exception, skip release, retry uncertain close or return a fake lease. Filtering is the exact issued lock path and the bounded build context; unrelated leases are not adopted.

Capture partial Python graph receivers before their real initialization, scoped to the same bounded build context, retaining initialized subobjects on error. A real `PrivacyAuthorityStore` receiver owns an inline `NativeAuthorityWord`; this C object has an inline atomic word and no independent fd/thread/explicit destroy API. Do not invent native destruction or call `close_with_monotonic_ns` as cleanup: that mutates authority generation. Retain its identity/state and any genuine initialization failure instead.

These observations are new test-side capability work, not something already provided by the search aggregate. The search phase pre-acquires its own lease and cannot be combined with production's unconditional acquisition.

## 6. State transitions and failure handling

| State | Required evidence before advancing | Failure behavior |
| --- | --- | --- |
| Registered | Existing custody rooted before genuine dispatch; issued path exact | Preserve producer/dispatch failure and existing native observations; no new runtime attempt. |
| Empty factory ready | Main engine observed; exactly one initialized factory; no installed facades/signals/originals from an earlier view | No repair/reallocation. Existing partial-factory rules remain. |
| Building | Real application/account/provider context; exact lease receiver retained; actual full builder called | Record the real failure and any actual builder release; retain all partial objects. Never return a fabricated container. |
| Built, never started | Exact complete graph and held original lease; no original/worker/start/transport/turn activity; source bundles bind to real production | Any mismatch is a sticky proof failure; do not yield HTTP use. |
| Exercising | Actual original HTTP seeds/login/request/preparation with tracked same-factory workers; no production lifecycle start | Preserve original test assertions and errors. Request cancellation uses existing canonical settlement; unsupported runtime activity blocks final proof. |
| Requests settled | Client context finished; every request worker terminal and observed; original release proof; local test fault hooks restored | Retain pending task/restore/cleanup errors; do not close factory under unresolved work. |
| Graph quiescence proved | Exact unstarted graph predicates below; production lease still held on successful-build path | No production.stop or emergency drain invented. Fail and retain when the allowed capability was exceeded. |
| Existing owner terminal gates | Actual original/native proof, real factory aclose task terminal, no quarantine/publisher/owner/lock, all recorded engines disposed | Preserve current owner behavior; no manual unlink or forced close following failure. |
| Final lease proof | Accepted owner file cleanup occurs while the successful production lease remains held; then actual original release has registered stage released, no failure, held false | No released flag substitution, second unlock or uncertain-close retry. Retain failures and diagnostics. |

**Builder failure is distinct.** Production's unchanged exception branch already calls `lease.release_after_shutdown()` before reraising. Do not defer or suppress that policy. At that actual release boundary, observation must prove no original/native handle or started graph activity is outstanding; after it, verify the genuine registration shows release. A pre-original failed build can then follow the existing owner native/factory proof without pretending the lease is still held. If release happened with unproved activity, or acquisition/close failed, record the violation and retain; no later cleanup can relabel that chronology as successful. No global rule that “lease must still be held” may incorrectly reject a genuinely released pre-original construction failure, and no permissive fallback may accept an unobserved release.

An error thrown before lease acquisition has no lease to release. A partially acquired registration with unresolved fd close remains in the real lease's existing strong custody and blocks successful final proof. Neither case permits allocation of a replacement.

## 7. Exact successful graph proof

At construction checkpoint and before owner finalization, verify actual identities and fields, not only that methods are callable:

- `production.core.sqlcipher_uow_factory`, identity factory, action/memory repositories, HTTP auth service and reader factories are the exact sole factory; clocks are the existing exact clock; actual service keys come from the chosen bundle. The real owner read-source issuer's `require_binding` succeeds for that factory/clock/boundary.
- `production.core_process_lease` is the recorded actual acquired lease on the issued database parent's `core-process.lock`; startup recovery and search process binding retain that same lease, factory, database and actual privacy process epoch. Registration and descriptor identity remain genuine.
- Production `_start_claimed` and `_stop_requested` remain false. Identity supervisor `_started` false, `_start_task`/`_prepared_task` absent, `_tasks.tasks` and `_cleanup_tasks` empty; budget `_start_task`/`_worker` absent, startup-recovery `_background` empty; timer `_started` false and `_task` absent; privacy lifecycle `_worker_task` absent and readiness false. Do not start/stop the graph to obtain these values.
- Retain the exact real `production.offline_asr_lifecycle` created by `ProductionContainer.__init__`, including that receiver in partial-container rooting. Its `_clock` is the exact graph clock; `_source_identity`, `_observation_identity` and `_snapshot` remain the recorded initial objects. Require `_generation == 0`, `_state == "not_configured"`, `_stopped is False`, and `_recognizer`, `_loop`, `_owner_thread_id`, `_signal`, `_task` and `_probe_future` all `None`. The actual initial snapshot retains state `not_configured`, its original `asr_observed_at`, exact source/observation identities and generation 0; `_asr_observed_at` and `_observation_monotonic` retain their constructor values. Actual `revalidate(initial_snapshot)` must succeed. Read-only clock-validation watermarks may advance with real snapshot/revalidation reads; do not freeze or rewind the shared clock or replace its observation. Direct lifecycle start can create a task/probe independently of the production parent flags, so those flags alone are insufficient.
- Privacy runtime retains exact initial authority/native word/observation store throughout; native state stays closed at initial generation, native close count zero; real observation remains `initial_closed` and has the same authority snapshot. Its expected timestamp remains its original observation time even after the HTTP expiry test advances the clock. No activation/reopen/event is manufactured to normalize it.
- Real session manager and coordinator share the actual operation tracker/privacy authority. `require_closed_cleanup_idle(actual_closed_observation)` succeeds. Additionally require no session admission/deferred context/operations/context leases/ending sessions, coordinator IDLE with no active binding/drain/tasks/attempts/cancelling/background/reconciliation tasks and no health records, and tracker turns/entries/waiters empty with no coverage fault. Exact no-activity counters/history must be retained; final empty maps alone cannot prove forbidden activity never occurred.
- No Reachy transport components, listener, controlled-search workflow or simulated guest app was composed/started. Real provider objects remain registered for original builder coverage, but no provider invocation, backup/restore or keychain runtime operation is authorized by this fixture.

A prospective implementation should record attempted unsupported starts/admissions/activation at the existing actual entry points with exact-instance-scoped test observers/guards before side effects, retaining violations. These test restrictions do not broaden production policy and must be separately reviewed for slots/class-hook behavior and restoration. No test may clear a detected violation. If truly started work appears, this deliberately unstarted capability does not authorize pretending it was never started or invoking an unreviewed shutdown; the proof fails and retained custody wins.

This explicitly includes the retained offline-ASR instance's `bind`, `start` and `stop`: reject and retain each attempted unsupported entry before recognizer/generation mutation, task/executor scheduling or stop/drain effects. A caught denial or subsequently empty task field must not clear the violation. Preserve foreign-instance behavior and retain these bounded restrictions through the terminal graph proof; do not call `stop()` to normalize an ASR lifecycle that was started or bound. Exact callback/async interception and partial-initialization handling remain implementation-review obligations, not authorization to schedule a coroutine merely to observe it.

## 8. HTTP contract remains all twelve cases

Keep actual `build_owner_read_ports` and `build_owner_profile_mutation_runtime` with the actual full graph, exact sealed source objects and original shared auth/consent identities. Real `OwnerAppDependencies`, middleware and ASGI transport remain unchanged. ASGI is in-process; no listener or network call is needed or allowed.

Preserve all exact status/body/count/no-label/error/no-store oracles, both actual reader authorizations, post-reader revocation transaction timing, nonce-auth commits versus reader rollback, real profile preparation, bound passkey sign_count, consume/claim/external-pending commit, and strict preparation/session-expiry relation. The existing canonical workers/owned SQL routes and local hook contexts are reused; the three stale async receipt calls require explicit awaited-helper correction outside another canonical worker. Those API repairs are not permission to change receipt policy or expected outcomes.

## 9. Finite verification obligations before native acceptance

First independently review the eventual exact code; this design is not a code proposal. No intentional legacy-native RED is needed. Finite no-native model controls must cover: constructor order/one factory; mismatched issued path/account before allocation; genuine delegation/identity of lease observation; partial acquisition/build failure before and after privacy construction; actual builder-release distinction; unresolved release/proof failure retained; unsupported start/activity history retained despite empty final fields; local context restoration failure; and foreign-instance hooks not adopted. Such controls prove the observer logic only and must not assert real native success from mocks.

The existing unsupported-activity/identity controls must explicitly include offline ASR: correct initial instance/snapshot/clock identity, rejection of changed generation/state or a retained task/probe, and sticky pre-effect denial of each `bind`/`start`/`stop` entry even when the caller catches it and final task fields are empty. Include partial-container retention and foreign-ASR-instance non-adoption in the corresponding existing controls. These are finite completeness checks for the never-started graph, not new native ASR/startup scenarios or fabricated successful drainage.

Then ROOT alone may select a coherent accepted witness after approval: actual full build under genuine issued custody, same-factory/lease/source identities, real login and one overview request, actual original/native/factory/lease terminal evidence. Expand only to the exact original twelve HTTP cases after that boundary works. Retain any real failure and finalizer error separately; never overwrite it with later fresh-scratch success. Preserve existing accepted phase defaults and source bytes except explicit new hooks/selection integration, and rerun the relevant existing custody controls to prove no broader cleanup permission.

No runtime, collection count or passing acceptance is asserted by this source specification. Home installation, listener, robot/VPN checks and full Phase 1 completion remain separate delivery gates.

## 10. Approval classification

**Recommendation: obtain explicit approval for this bounded shared-custody design before implementation; do not infer it from standing minor test-migration permission.** Although the intended changes are test-only and production behavior stays unchanged, the new capability introduces production-acquired fd custody, partial-build release chronology and installed-intact composition into an owner finalizer that currently proves different lifetimes. This is the concrete design expansion requiring adjudication—not a request to weaken an existing production gate.

The approvable scope is exactly: one isolated genuine issued installation and same owner; pre-facade actual full build; untouched production account/layout/provenance/fence/qualification checks; original synthetic provider context; new observation/final-proof integration for the builder's real lease and never-started graph; all twelve original in-process HTTP cases. ROOT must either obtain the required major-design approval or explicitly determine that an existing higher-level approval covers **these named responsibilities** before code is proposed. No silent “test-only therefore minor” conclusion is allowed.

If implementation requires production authority injection, weakening any installed gate, borrowed/fake lease, production stop-policy change, synthetic-as-attended claims, real installed state/credential operations, networking/listeners/robot changes or another native owner, it exceeds this specification and requires a new decision. The fallback is to retain the HTTP frontier and continue independent work, not reduce coverage.

## Source basis and self-review

Read actual construction paths in `bootstrap/container.py` (build/shared 2663–3221, privacy graph 3557–3641, lifecycle start/stop 3643 onward), `bootstrap/lifecycle.py` (CoreProcessLease 63–235), current owner custody and issued producer, provider-identity context, session/coordinator/tracker initial/cleanup predicates, privacy authority/observation classes and native word C representation. Exact primary pins are in `overview-http-full-runtime-prerequisites.md`; current owner/HTTP pins are in `overview-http-accepted-custody-inventory.md`.

Self-review: successful versus partial-build lease release are intentionally separate; body errors versus proof errors are separate; no production lifecycle start/stop or native-word mutation is a cleanup shortcut; observer rooting precedes validation; all 12 cases and real production source composition remain mandatory; no executable implementation or placeholder success hook is supplied. Design-before-implementation review remains open.

Design-only amendment: ROOT accepted the offline-ASR completeness finding from independent review `overview-http-full-runtime-design-review.md`, SHA256 `f861f888f7a4de88db17d01eef0954c60211c797aec20087c6c946b844f579b2`. Sections 7 and 9 now explicitly cover the actual component created at `bootstrap/container.py:2558` and its initial state, observation identities and `bind`/`start`/`stop` effects in `offline/readiness.py:56–155`. This amendment does not authorize implementation or execution and does not change section 10's approval gate, section 4's provenance limits, or the original twelve HTTP obligations.
