# Overview HTTP: full production runtime prerequisites

Source-only dependency analysis; no new fixture phase, authority, shutdown route or implementation is approved by this document. No Python/import/static/native/runtime/listener/network/install operation was performed. The rejected narrow `OwnerReadPorts` alternative is not pursued: all twelve original HTTP cases retain their full production composition obligation.

## Bottom line

The unchanged production builder accepts an exact caller-supplied factory, so a production refactor is **not yet demonstrated necessary**. A candidate same-owner integration would have to select the full production build **before any identity/accounting facade installation or original allocation**, on the one genuinely issued database, and then retain its actual production-acquired process lease and real privacy/action/memory/read-source graph through the existing native custody lifetime.

No current accepted `lockout_case` view offers that point or finalization capability. The minimum prerequisite is therefore more than adapting the HTTP module: an explicitly reviewed full-runtime construction/observation capability inside the existing issued-install owner, plus an explicit decision about exercising the builder's unchanged `installed_intact` provenance under the synthetic issued test installation. It is not safe to call the builder on `identity_base`, reuse a search lease as though the builder accepted it, or relabel the offline authority.

## Exact current producers and boundaries

### Genuine issued database producer remains unchanged

`tests/integration/deploy/test_installation_ownership_lifecycle.py:592–687` creates `IssuedInstall` from the actual test-kit external authority, verified candidate context and `production_clean_bootstrap_preflight`. `_prepare` consumes that verified preflight and prepares signed installation ownership; `_dispatch` invokes the genuine initialization command on that exact layout. `lockout_case` creates `new_owner_custody(path)` **before** both operations, so actual dispatch/native allocations are observed, then constructs its main engine for precisely that database and registers it with `observe_owner_engine`.

This producer is reusable. Do not invent another database, migration, installed path, bootstrap approval, owner-signing authority or additional native owner. The original HTTP owner/credential seed can remain the existing synthetic SQL/WebAuthn credential input on the issued empty database; it must not be described as family qualification or as an attended installation ceremony.

### Full builder must receive the sole *uncomposed* factory

`ProductionContainer.build` (`bootstrap/container.py:2663`) delegates unchanged arguments to `_build_shared` (`2741`). Inside `_build_shared`, `install_task1_sqlcipher_repository_facades` installs base identity, accounting and owner-auth facades, followed by the real identity container, action-memory runtime, timer runtime and lifecycle/backup providers. It uses a production `BudgetGuard` derived from the actual supplied catalog, defaults and runtime provider identities; substituting the accepted test accounting guard would change that composition.

Current `lockout_case` normally calls `build_test_task1_accounting_factory`, which already installs base and accounting facades. Even its services-only branch calls `build_task1_sqlcipher_uow_factory`, which installs base identity and owner-auth facades. Guest identity subsequently builds the identity container; identity_base also allocates originals. The factory rejects both duplicate facade names and late registration (`async_unit_of_work.py:509`). None is an uncomposed-factory input for the full builder.

The source-supported earliest candidate is after the genuine dispatch/main-engine observation and before **either** `build_task1_sqlcipher_uow_factory` or `build_test_task1_accounting_factory`. Allocate the existing exact `AsyncUnitOfWorkFactory` class once on that engine, already observed by the existing constructor hook; let the actual production builder install all its own facades and signals once. This is a proposed fixture integration boundary, not permission to add it. No “clear registry,” second factory, replacement factory class, descriptor-only imitation or reuse of half a graph is equivalent.

### Test provider identity is not an installed ownership issuer

`packages/testing/src/tuntun_testing/openai_runtime_identity.py:175–229` provides the existing context manager used by the original HTTP fixture. It:

- creates the actual fixed-path runtime-provider identity receipt with synthetic registration/anchor/test secrets in a test keychain implementation;
- rebinds `ApplicationPaths.create()` with no argument to the supplied exact `ApplicationPaths`, preserving explicit-base behavior;
- temporarily replaces the container and runtime-identity modules' keychain classes, then restores those bindings;
- does **not** patch `container.owner_home`, issue installation ownership, authorize family access, supply a process lease, bind the factory to a release layout, or supervise production/native shutdown.

The context's backing test-keychain class dictionary is reset at entry, not restored to a previous dictionary at exit. A coherent design must retain its original scope/exclusivity and avoid nested/concurrent contexts, not infer thread-safe independent key stores.

The original privacy helper `_build_container` creates `ApplicationPaths` under an unrelated `tmp_path / "privacy-enabled"`. Current `_build_shared` independently resolves `ReleaseLayout.for_home(owner_home())` and requires exact matching root/data/database. `owner_home()` reads the account database via `pwd`, not `$HOME`. `issued_install` patches the **deploy** module bindings of `owner_home`; production imported its own bound name. The provider-identity context does not repair this mismatch. Thus the legacy helper's current arbitrary path cannot simply be reused.

A candidate must derive `ApplicationPaths.create(issued_install.layout.root)` from the already-issued layout and arrange the production caller's account-home boundary to resolve exactly `issued_install.layout.home`, preserving the real `ReleaseLayout.for_home` computation and all equality checks. That would be an explicit test-boundary adaptation needing review—not a guessed home, bypassed check or production path fallback. `ApplicationPaths.logs/backups` differ structurally from some release-layout convenience paths; preserve existing real constructors and check the precise fields production consumes rather than asserting the two dataclasses are wholly identical.

### Fixed installed provenance is a real decision boundary

At `container.py:2781–2801`, production revalidates application paths and constructs the actual `ClosedEnrollmentAuthority(layout, factory, execution_provenance="installed_intact")`. `ClosedEnrollmentAuthority` construction validates types/binding, **not** the complete installed ownership records. Its later lease scope checks use actual `installed_ownership_context`, signed intent/ready records, the enrolled fence and SQL owner projection (`deploy/owner_lockout_scope.py:101–175`, `234–260`). Merely constructing it is not proof that an installation is intact or that recovery/family qualification exists.

The accepted owner fixture deliberately constructs `offline_fixture` authority. The candidate cannot pass that instance into the unchanged production builder, because it has no authority-injection parameter; nor may it patch `ClosedEnrollmentAuthority` or its provenance constant. Keeping the builder unchanged over the genuine issued test layout does not alter production authority policy, but it exercises a **different provenance composition** from the current accepted views. That distinction needs explicit approval and evidence, not a blanket assertion that this is the already-accepted offline phase. The HTTP tests need actual auth/preparation, not a manufactured family grant; do not add qualification merely to make this composition pass.

## Actual resource graph and lifetime requirements

### Constructed, not started

The original HTTP runtime calls `ProductionContainer.build`, never `production.start`. Preserve this bounded composition-only behavior. It acquires a real lease and creates a real `PrivacyAuthorityStore`/native atomic word, process-bound search-status bridge/repository, `PrivacyOperationTracker`, real identity/action-memory/timer services, lifecycle/backup providers, session manager/coordinator, actual privacy worker/supervisor/observation graph, and operational/read sources. It does not request a Reachy transport: all optional transport inputs are absent and no WSS server is constructed. No owner listener, cloud request, controlled-search workflow, privacy activation or lifecycle startup should be introduced.

The real privacy source issuer must remain `production.owner_privacy_read_sources(boundary)`, which calls the opaque `OwnerPrivacyReadSources.from_production` and verifies exact graph/factory/clock/boundary identities. Keep the actual production provider-budget/reachy/offline sources too. The original test ACK ports and `_GlobalAudit` adapter remain test inputs to the real privacy graph; no fake `ProductionContainer`, constructor-free object, or dummy read ports are substitutes.

Source construction suggests an unstarted graph is sufficient for these original HTTP operations, but absence of tasks/originals cannot be inferred from a synchronous top-level method alone. A coherent proposal must verify the actual construction checkpoint and final graph state, including partial construction. Commit signals or a request must not silently start maintenance/service tasks. The genuine HTTP request chain remains tracked and separate from production lifecycle startup.

### Production owns lease acquisition; accepted finalizer currently does not

`_build_shared` acquires `CoreProcessLease` itself on `application_paths.data / "core-process.lock"` at line 2803, before its build `try`. Its exception branch calls the actual `lease.release_after_shutdown()` and reraises at 3219–3221. It has no borrowed-lease argument.

`acquire_owner_search_inputs` is not reusable here: it acquires a genuine lease first, whereas production would then acquire another lock on the same path. Returning the first from a patched acquire would change actual ownership semantics. Current `close_owner_custody` knows only the specifically registered search lease, search-capture proof and factory/native observations; an ordinary production lease is not automatically captured or checked by it.

Minimum new custody proof would need to observe/retain the builder's **actual** lease acquisition and returned or partial graph before validation can lose them, bind it to the same database/factory, record build-time release/error outcomes, and integrate its final release with the sole existing owner's gates. Actual `CoreProcessLease.acquire` already internally registers unopened/partial descriptors and retains unresolved closes; a wrapper must not turn an acquisition failure or release failure into success. The existing owner observer's before-validation rooting pattern and search lease's exact terminal checks are reusable **patterns**, not a ready-made production lease API.

For successful unstarted composition, a coherent order must retain the lease while request workers settle and real originals/native handles are proven released, through shared factory close/disposal and any custody-owned file cleanup, then prove actual lease release. Preserve primary and cleanup failures and retain unresolved resources. The original HTTP helper releases its lease before `factory.aclose`; copying that sequence is not the stronger accepted same-owner terminal proof. Choosing the accepted order is an explicit test-lifetime adaptation needing review.

Do not call `production.stop()` as an easy substitute: it invokes several lifecycle stops and finally `identity_lifecycle.stop()` with default `close_factory=True` (`container.py:3731`, `1648`), competing with the accepted finalizer and introducing cleanup work even for an unstarted graph. Nor can “never started” be a synthetic flag used to skip actual outstanding-task/native checks. Partial build failure, context setup failure, HTTP failure and cleanup failure need distinct retained evidence. No new cleanup behavior is implemented here.

### Keys, paths and seed dependencies must stay explicit

The existing `StaticTask1IdentityKeyProvider` returns the deterministic task bundle. These service keys must remain shared by the actual production graph and HTTP auth/reads. The synthetic provider-identity context separately seeds database/audit/backup/records keychain values (`bytes([index]) * 32`), whereas the issued database key is `KEY = bytes(range(32))`. This mismatch already exists in the legacy helper's test composition; merely constructing providers does not prove a backup/restore/reopen would work. These HTTP cases do not invoke those operations, so do not invent a secret/key substitution or expand into testing them. Record the inert-provider limitation and preserve the genuine database open key from the issued producer.

Private defaults and runtime-identity receipt creation should remain the original supported test producers, rooted under the actual issued private layout when a proposal is approved. This is test-fixture file production, not a real credential installation. Do not write installed user state or use real Keychain credentials. Existing context bindings must restore locally before the owner finalizer, without undoing the owner's allocation observers or issued-install authority patches.

## Minimum coherent prerequisite sequence (design only)

1. Reuse `issued_install`, `_prepare`, `_dispatch` and `new_owner_custody` unchanged. Retain the exact observed main engine and existing clock; do not pre-acquire the search-only lease or seed the unrelated lockout owner for the original HTTP owner-seed route.
2. At the pre-facade/pre-original boundary, establish the explicitly approved issued-layout application/account context and observation of actual production allocations; construct the sole uncomposed factory.
3. Call unchanged `ProductionContainer.build` with the original actual inputs/ACK/audit adapters and genuine deterministic keys/catalog/evidence. Assert actual graph/factory/path/key/lease identities and real immutable registration, with no original/worker/transport startup at the construction checkpoint. This requires a new reviewed fixture capability; no implementation is supplied.
4. Use the existing observed original HTTP owner/passkey seed on that same store, original RP/origin/label updates, actual auth/read builders and actual ASGI login/DPoP; retain full twelve-case source obligations, including genuine profile preparation and passkey consume/claim. Correct only the separately documented stale async receipt calls through a reviewed ownership boundary.
5. Settle real requests and locally scoped hooks/context, prove the unstarted/idle graph plus original/native terminal state, and let the same owner close factory/engine/files and release the actual production lease through a new explicitly reviewed integrated gate. Never transfer responsibility to another fixture owner or manual cleanup.

This is a dependency sequence, not an implementation plan authorizing a new phase or runtime run.

## Scope classification and decision needed

There is a plausible **test-only** path: unchanged production builder, unchanged authority types/provenance/installed-layout checks, unchanged signed producer, actual full source graph, and an extension of the existing owner's observation/final proof. Therefore a wholesale production refactor or new authentication policy should not be presumed necessary.

However, classifying that path as a routine already-authorized fixture migration would be incorrect. The missing before-original composition capability, production-owned lease/partial-setup terminal gate, native privacy graph observation, test account-boundary binding and explicit `installed_intact`-under-issued-test-install semantics all require a finite coherent design and independent review before ROOT decides whether its standing minor test-design authority covers them. This source analysis does not grant that approval.

If satisfying them requires weakening installed-layout/provenance/fence checks, injecting an alternate authority into production, altering production lease ownership/stop policy, or treating the synthetic issued kit as a real attended/home qualification, that crosses into production authority/lifecycle design and must be escalated for explicit major-scope approval instead of folded into these HTTP migrations. Stop at that decision; do not relabel, fake the container, add narrow failing ports, or run a legacy native attempt.

## Source pins

| File | SHA-256 |
| --- | --- |
| `packages/testing/src/tuntun_testing/openai_runtime_identity.py` | `b176be55f1b771d8af7fe10de2a8ab0362dc98125db148b47989c3f0e8c6ce1f` |
| `apps/core/src/tuntun_core/bootstrap/container.py` | `820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752` |
| `tests/integration/deploy/test_installation_ownership_lifecycle.py` | `7a4cdbe37c04442d8d2ff7e05c290a9d5198b9c895a8f9e97aab65c71c71756a` |
| `tests/fixtures/owner_lockout_custody.py` | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` |
| `apps/core/src/tuntun_core/deploy/owner_lockout_scope.py` | `6906bff57a94dd0056c68586894bc78fcc96c833c5df37eba530770fc7a803e5` |
| `apps/core/src/tuntun_core/bootstrap/lifecycle.py` | `90d6056f0dc81b211fadad3b019da38eddfc10e9268851a3bb5dee6e8f811eb7` |

The HTTP module, support fixture and read-source dependency pins remain recorded in `overview-http-accepted-custody-inventory.md`. No build, collected case, passing test, completed production shutdown or home-playtest claim follows from this source analysis.
