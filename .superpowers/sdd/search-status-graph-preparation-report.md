# Production search graph — source-only test preparation

2026-09-23. ALL UNEXECUTED. This is an increment-A draft for root source review,
not an implementation, runtime release, acceptance result, or readiness claim.
Only the new test, this report, and uniquely named new-file review/hash artifacts
are owned. No existing source, fixture, helper, test, ledger, or other preparer's
file was edited. No Python, SQL, import, collection, static checking, runtime,
native action, Git, external/installed activity, process discovery, or children
were used. Shell activity was source reads/searches, line counts, and SHA-256.

## Adopted inputs and actual recipe

Read root adjudication `2afd3d8711af01ba825e5ddf0aafaf1dc8acb4e0bdfd75a6cecfee89fd656510`,
dependency map §§2–3/7–8 `5a0c1be8e7e0aa514a90e190a3116f3f23f6c98c2c0866b4d905bab247e2d780`,
and independent review `8d4ace7b8fd708c36c08041c26c39be69e456e9905f75f19de27d2634367077a`.
The retained graph is still absent from the source inspected for this draft.
Current composition still omits required handoff/budget/route status arguments.
The new tests intentionally require adopted A production changes; no optional
argument, fallback epoch, per-service bridge, fake core, or replacement owner
was introduced to make current composition appear successful.

`tests/integration/search/test_search_status_graph.py` imports the actual
`_build_production_container`, `_build_privacy_enabled_production_container`, and
`migrated_sqlcipher_engine` from the existing identity wiring module. The helper
bodies and their scratch path, key, catalog, evidence, runtime identity context,
and teardown dependencies were inspected before drafting. The imported migrated
fixture upgrades a private SQLCipher database through head with synthetic key
bytes, constructs the genuine engine, and disposes it in its own finally. Each
draft case creates a genuine `AsyncUnitOfWorkFactory`. Existing builder schema
helpers remain unchanged and run only if a future release executes this draft.

The builder calls actual `ProductionContainer.build`, using actual fixture clock,
PriceCatalog, BudgetEvidenceService, StaticTask1IdentityKeyProvider, and synthetic
private provider-default file. Its `installed_test_production_openai_runtime_identity`
context overrides default ApplicationPaths to freshly validated private paths,
temporarily replaces the Keychain implementation with in-memory synthetic values,
creates a real fixed-path runtime-identity reader against synthetic files, and
restores the original descriptors/classes in finally. This is existing scratch
fixture behavior, not a real installed/Keychain read. Build may read synthetic
secrets needed by unrelated composition. The no-read tripwires apply AFTER build
to search composition, installation and reconstruction, not to that synthetic
initialization. No positive authority claim is based on a tripwire or mock.

The actual CoreProcessLease acquisition checks absolute paths, owner UID, 0700
parent, no-follow regular 0600 file, and takes the exact flock descriptor. The
builder releases that lease itself if build fails. The draft's async context
copies the established never-started fixture teardown: release the exact returned
lease and await the original factory's `aclose`; both are attempted even if one
fails, and primary assertion/build errors retain cleanup exceptions as notes.
Without a primary error, cleanup failures raise BaseExceptionGroup. Fixture
engine disposal remains owned by the imported fixture. This is no cleanup-success
or terminal-source oracle and grants no shutdown/recovery acceptance. No test
starts readiness, an operation, worker, session, provider, listener or capture.

## Source-counted draft matrix

There are **8 test functions / 16 parametrized cases**, all UNEXECUTED. No count
was obtained from Python or pytest collection. The single constructor matrix has
9 explicit rows; each of the other 7 functions has one case.

| Function suffix | Cases | Concrete intended evidence |
| --- | ---: | --- |
| build_retains_closed_authority_graph_without_admission | 1 | Actual build retains exact lifecycle/bridge/repository types; lifecycle and bridge retain the very same actual authority epoch object; factory/clock/evidence identities; closed privacy, no turn/operation/slot/publication, no current/household/index rows. |
| actual_compose_reuses_graph_and_generic_guard | 1 | Actual facade/handoff, SearchBudgetService and _SqlSearchRoutePersistence share the retained bridge/facet/repository; generic original guard/factory/clock/evidence identities stay intact; no post-build identity/secret/port dispatch. |
| second_successful_composition_rejects_without_replacing_objects | 1 | Real one-shot rejection preserves all three retained graph objects, facade/runtime/handoff/budget/route children and every actual registry entry by identity. |
| failed_real_constructor_unregisters_its_canceller_and_retry_reuses_graph | 1 | A genuine failing constructor occurs after real registration; only its actual failed canceller disappears; an existing actual canceller remains; legitimate retry uses same retained graph before any admission. |
| privacy_disabled_builder_preserves_search_prerequisite_rejection | 1 | Actual disabled builder has no privacy authority and retains the exact existing privacy-runtime prerequisite error; no workflow or admitted turn is fabricated. |
| fresh_real_containers_have_distinct_authority_epochs_and_private_leases | 1 | Sequential independent builds have fresh actual authorities, epochs, factories, graph objects and distinct private state roots; exact old/new leases are held then genuinely released. |
| install_and_fresh_linear_engine_reuse_actual_composed_workflow | 1 | Actual install_simulated_guest_app builds the real application/linear engine; a separately constructed real linear engine retains the exact original composed facade and graph. No application serving, engine run, or hot replacement is performed. |
| required_graph_arguments_have_no_implicit_writer_fallback | 9 | Actual constructor calls with one required keyword omitted raise Python binding TypeError; all other dependencies come from the real composed graph, with no authority sentinels. |

The constructor matrix is exactly ControlledSearchWorkflow's adopted required
`uow_factory`, `status`, `status_repository`; SearchBudgetService's existing
`status`, `status_repository`; _SqlSearchRoutePersistence's existing required
pair; _OperationHandoff's required `status`; and SqlSearchStatusRepository's
required `status`. It deliberately excludes future B orchestrator dependencies
and C receipt arguments. The complete composed graph is checked before/after
the missing-keyword calls; Python binding failures are not mutation evidence.

Failure injection changes only SearchAdapterRegistry's constructor input at a
bounded wrapper around its real original __init__: empty `attestation_key_id`
causes the existing `_attestation_inputs` ValueError. The wrapper captures the
actual already-registered SearchFirstPassTaskCanceller by identity before calling
the original. No synthetic operation/failure/cleanup result is returned. The
monkeypatch context restores __init__ even on exceptions, and restoration is
asserted before retry. The extra independent registry entry is a real unused
SearchFirstPassTaskCanceller and is unregistered in finally.

## Exact assumptions and proof limits

Adopted future private fields are ONLY container `_search_status_lifecycle`,
`_search_status_bridge`, `_search_status_repository`. Existing object fields used
are bridge `process_epoch`, `clock`, `_slot`, `_worker_facet`; lifecycle `observe`,
`_active`; repository `_clock`, `_budget_evidence`, `_status`; handoff `status`,
`operations`, `current`; budget `_budget`, `_status`, `_repository`; route adapter
`_uow_factory`, `_routes`, `_status`, `_repository`; actual guard `_uow_factory`,
`_clock`, `_evidence`; actual tracker `authority`, `_turns`, `_entries`; registry
`_cancellers`; and existing facade/engine references inspected in source.

Root has now adopted the private workflow storage names `_uow_factory` and
`_status_repository` as minor decisions consistent with the already adopted
required constructor keywords. The v2 draft comments reflect that adoption.
No new assumption about factory/orchestrator B storage or receipt C storage is
made. The disabled container's uncomposed private field
representation is deliberately not prescribed; the genuine prerequisite error
and absence of a composed workflow/admission are asserted.

The row-count helper performs future read-only SELECT COUNT(*) against the
fixture engine on fixed current/household/route-index tables. This is only negative
allocation evidence; it seeds nothing, installs no coverage, and produces no
cursor/authority. No SQL was executed during preparation. Public lifecycle and
privacy observations do not become write permits. Closed `require_open` rejection,
empty real tracker/slot, empty durable rows and zero lifecycle observation confirm
construction alone does not admit an operation; these tests do not attempt source
mutation or prove startup publication/coverage. No additional epoch is supplied.

Independent-process test means two independently built real process containers,
not two OS child processes. Builds are sequential with actual first lease/factory
teardown before the second, distinct validated scratch ApplicationPaths state
directories, and one otherwise empty scratch SQLCipher database. No installed
path, PID discovery, kill, lock scavenging, restart recovery or deletion is used.

The engine case reuses existing _Identity, _Profiles, _HeadTransport, _Ports,
_CompletedAudio and _provider_egress fixture recipes. The last produces a real
ProviderEgressAuthorizer with unused fixture draft/consent/route/binder ports; it
proves no provider permission. The local _UnusedResolver refuses resolution.
All external ports are unreachable in these construction cases; identity,
profile, provider-secret and runtime-identity reads have failing tripwires during
composition. _HeadTransport already fails on use. The actual
OfflineTurnRequestContextFactory and actual default SqlLiveConsentChallengeSource
are supplied solely to prevent automatic offline-stack/native-ASR construction;
they are never invoked. _Ports.events must stay empty. Application creation does
not bind a listener. The fresh engine is not installed as a replacement, and no
unresolved-operation rebuild or langgraph coverage is implied.

Still required before any future execution: root full source review; actual A
production graph and mandatory workflow dependency wiring; refresh and review
final route inputs; implement the adopted workflow storage names; remove
the temporary module `__test__ = False` only in the authorized handoff; validate
the existing Python/native SQLCipher/privacy-atomic fixture environment without
installing anything. The module guard is NOT import safety: imports can execute
dependencies/fixture module definitions, and broad pytest discovery must continue
to exclude this draft until explicitly authorized. No compile/lint/type result
is claimed. Constructor-only success would not certify start, decision, replay,
first-pass, validation, receipt, lifecycle, terminal cleanup, readiness or Phase1.

Future receipt store same-facet/repository wiring remains mandatory when C lands;
there is no receipt assertion/fabricated receipt API here and no import of its or
the start-replay draft. Full lifecycle publication remains separate required work.
All existing Git/install/network/credentials/installed/robot/process/cleanup and
major-policy holds persist. The route writer remains sole Python/SQL runtime owner.

## Original v1 frozen source identities

The original v1 draft had 468 lines and SHA-256
`3a993218c001a1bec0a61dd60607ac936d654299d447fd74b98e8b39d96a6263`.
The accompanying uniquely named `search-status-graph-preparation-v1-review.patch`
contains the complete new-file delta for the test and this report; the companion
`.sha256` records exact test/report/patch identities. Artifact hashes are kept in
that manifest to avoid a self-referential report hash. No existing-file delta.

Observed source hashes below cover direct project imports plus the inspected
scratch/native ownership dependencies. Standard-library, pytest, SQLAlchemy,
transitive package code and the installed environment are not attested. Live
route-owned source hashes are observations, not accepted/frozen release inputs;
root must refresh them after current route handback.

```text
d09b296b81ec5a7c5b5d4fc86867179a89cd038f77516ecff52e3decb2b316e3  tests/integration/identity/test_production_container_wiring.py
57548274efc254863dc10bdddaa5294dd56427d9635cb78ca432f9da4f31772d  tests/integration/api/test_guest_bootstrap.py
b176be55f1b771d8af7fe10de2a8ab0362dc98125db148b47989c3f0e8c6ce1f  packages/testing/src/tuntun_testing/openai_runtime_identity.py
25188ec22ee00933bded5948a5e43dcdc91e073c6c75b38281b2325e86b30b97  tests/identity_support.py
efd788bb399ceac7cb0dc947d682a5e66ff73be1de87a59700db9bb24a710801  apps/core/src/tuntun_core/bootstrap/container.py
60876c1737c1edf352ef1069a46f30af935277467aa0bb0954e55426892e8dfb  apps/core/src/tuntun_core/bootstrap/lifecycle.py
efe82855dccf5bc72209e721c1d2964bff08e58f67195b62c111e007875dfaea  apps/core/src/tuntun_core/services/search/workflow.py
5af723b915842d7c804d2570207b0c44ff5e3a4098fb412a8506383e8666d4e4  apps/core/src/tuntun_core/services/search/operation_handoff.py
e8fc5adb7a335ccc5b5e81af30220f8783c726898b1413b32657e75bcd1714e8  apps/core/src/tuntun_core/services/search/status_writes.py
c7b7340c6650d3c7c350817dfe80cf7ed71e83a64a06405d415174995d2e0cf3  apps/core/src/tuntun_core/services/search/status_lifecycle.py
36efc2bbed9f592d3cfc1c85f4ca288ecfc638aa5ee1b5d4a43177fe626d7d05  apps/core/src/tuntun_core/services/search/consent_budget.py
7a973affa5139283f37102177c008f0271f9c7979851f2a5fc28a29ad05a103b  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
2e37dad67af98569824ca1be9cdb74d5ad745f8e8c070a1e185114da74f3957b  apps/core/src/tuntun_core/services/providers/search_capability_probe.py
da864415dd64ded226ae06962b9060486290e522461cb401b7bcb95008ed78ef  apps/core/src/tuntun_core/services/search/active_tasks.py
eca3576c7e8365c0d64ccdd8244510d42a9ad7c169ec8faa4f70a7e8648f428c  apps/core/src/tuntun_core/offline/actions.py
258e3818ae2ccba8f607c5bfdb45180239dc0f1b913e147cdde3006655cc43a9  apps/core/src/tuntun_core/workflows/conversation.py
8952782d5d847b85bd75a5c21b906807bd10419750257cf799f8b5c0dc9cc700  apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
d0ee84b9dec8bd23b6b808eb9d99f9af619733a9b6f83c2622e02cd2f48ec935  apps/core/src/tuntun_core/services/privacy/authority_store.py
d3c51a0cccee85416a479aab6256eb7bfbaf7f021aec91a85abb1ac3a221de9d  apps/core/src/tuntun_core/services/privacy/operation_lifetime.py
```

## Bounded v2 correction — source only, still held

Root full source review identified that the original fixture teardown invoked
the primary exception's overridable `add_note` method and rendered a secondary
exception with `repr`. Either could raise and replace the primary failure.
The bounded correction calls `BaseException.add_note(primary, fixed_text)` with
the fixed opaque text `graph fixture teardown failed`, suppressing any
BaseException raised by note annotation. It neither calls the overridden method
nor renders a secondary exception. The exact lease release and original
factory.aclose are still both attempted; with no primary exception, real cleanup
errors still raise BaseExceptionGroup. No teardown success is inferred.

The only other draft source change aligns its workflow storage comments with
root's adoption of `_uow_factory` and `_status_repository`. The report's matching
assumption and prerequisite wording now records that adoption. All 8 functions /
16 source-counted cases remain UNEXECUTED, with `__test__ = False` retained and
the import/collection/runtime hold unchanged. No additional test was executed or
added. No Python/SQL/import/collection/static/runtime/native/external activity
occurred, and no frozen production/test/helper file outside this graph draft was
modified. Route writer remains the sole runtime owner.

The corrected draft has 471 lines and SHA-256
`db3006db52f06c9b820e5950e3455a9412c5f77a76527bf1611738b5405b51a9`.
New `search-status-graph-preparation-v2-review.patch` contains the full new-file
source delta for the corrected draft and this report, and the new v2 `.sha256`
manifest freezes their identities plus the full-source patch. All writes used
apply_patch. Original v1 review patch and manifest were preserved byte-for-byte:

```text
86e97c11641a131dffd073df586caa9908ec51f07c95d2998f5aec9bcfb766cc  .superpowers/sdd/search-status-graph-preparation-v1-review.patch
6de2e2378c956144eb6104b33cfd187fbb1297db447bc638708881222b39ed87  .superpowers/sdd/search-status-graph-preparation-v1.sha256
```

The v1 manifest remains historical evidence for v1 bytes embedded in its patch;
it does not describe the corrected live draft/report. Source hashes above are
the original observed inputs, not refreshed current route acceptance anchors.
Root source review and a separate exact future runtime handoff remain required.
