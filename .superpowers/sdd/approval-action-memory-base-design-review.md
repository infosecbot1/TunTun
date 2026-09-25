# Approval action-memory empty-base design review

**Exact four-hunk base-selection SPEC: ACCEPT. Source-quality/lifecycle design: ACCEPT with the dependent constraints below.** This does not approve unseen helper/test code or establish runtime success. Reviewed `approval-action-memory-base-proposal.md` SHA-256 `621227ebbf69becbafeaf23c5002a2a00aa4330de9069f88d1d90bae68449a01` against current support `06f6850f` and actual constructors/custody.

Only read-only source/text checks and Markdown edits occurred. ROOT alone may apply Python or run verification. Do not apply this new selection separately from the reviewed complete dependent ordinary/cancellation batch.

## What changes, and what does not

The new `guest_identity_services_only_inputs` value selects the existing services-only **input** branch while omitting the default owner seed. Its four changes are sufficient and bounded:

- Add that value to normalization before the existing closed phase assertion.
- Skip the default owner seed for exactly the existing `guest_identity_base` and the new value.
- Enter the existing base-factory input branch for exactly the old and new services-only values.
- Return the actual request phase in the existing namespace. For the old value this is precisely the former literal.

Every old phase follows the same conditions, seed, allocation/composition path and returned phase as before. The unchanged finally still calls `_close_fixture(custody, primary)`. Read-only JS applied all four unique literal edits in memory, reconstructed **107,587** characters from the **107,398**-character source, and reversed exactly to the baseline; the entire finalizer tail is unchanged. No source file was edited.

This does **not** promise an entirely facade-free factory. The real base builder already installs identity and owner-auth facades. The exact existing assertions correctly require zero originals, initialized sole-factory identity, open registration, no `provider_calls` / `owner_lockout` and no commit signals. They must not be loosened into guessed success flags.

## Capability/lifetime assessment

**No new native owner or lifetime.** The selection reuses the existing issued installation, engine creation/observation, one base-factory constructor and the same custody owner. The allocation observer patches the real `AsyncUnitOfWorkFactory.__init__` and roots the exact factory before its real executor/lock allocation; it is not tied to the accounting convenience helper. A second factory over the observed engine is rejected. The base constructor initializes Python state, executor and locks; it does not call the factory or open SQL. The patch introduces no connection, native FD acquisition path, process lease or new native callback.

**No task/startup capability is started.** Existing base/authority construction is synchronous. The downstream real budget and identity/action-memory constructors create collaborators and register facades/signals; the inspected revocation worker constructors create Event/Lock state, not asyncio tasks. Their commit `offer_nowait` sets an event; it does not start a drain. The phase must not call run/start/periodic-drain, create untracked workers or acquire a search/session capability. Existing eventual factory-shutdown task creation remains exclusively in the unchanged owner finalizer.

**No new authority producer or allow.** The branch constructs the same exact `ClosedEnrollmentAuthority(issued_install.layout, factory, execution_provenance="offline_fixture")` and checks factory identity. Its constructor stores validated type/provenance inputs; it does not acquire a lease or verify a positive closed-enrollment fence. The downstream installed mutation scope remains the actual existing implementation. Construction must not be reported as successful installed/family authorization, and no alternate provenance, fake guard or fence write is introduced.

**Partial composition remains under existing cleanup.** Helper failures after facade/signal registration do not allocate a replacement owner. Fixture teardown sees the already-rooted exact factory, proves original/native release, closes it through the real bounded shutdown, checks no quarantine/active owner/held transaction lock, disposes the observed engine, then follows the existing exact unlink/retention path. No helper-local `aclose`, engine.dispose, rollback substitute, error clear or manual cleanup should be added. This is source-supported ownership, not a freshly executed failure-control claim.

## Required dependent composition order

1. Require the exact new phase, the existing factory/authority binding, zero originals and open registration. Do not run a seed/read/probe first.
2. Use actual `build_test_budget_guard(case.factory, case.clock, case.keys)`.
3. Register **only** `task1_revocation_accounting_repository_facades(case.clock.now, guard)` on that same factory. This is the exact tail of `build_test_task1_accounting_factory`. Do not call that allocation-owning helper, and do not call the installer that would re-register already present identity/auth facades.
4. Call actual `build_task1_identity_container` once with that exact guard, `case.scope_authority` and **`action_authorities_installed=True`**. Its guard/factory/accounting checks must pass normally. Keep both real commit-signal registrations and the real action-authority handler; do not accept the False handler merely because individual tests do not invoke it.
5. Call actual `build_sqlcipher_action_memory_runtime` with the resulting actual identity services and original `BudgetEvidenceService(bytes(range(32)), "budget-evidence-v1", case.clock)`. Its exact scope/type/factory gate and all actual action/memory collaborators remain intact. Do not replace full composition with the narrow evidence runtime or hand-assembled facades.
6. Verify bindings and registration deltas, then execute the original five-statement owner/device/session seed as one owned committed original. Preserve original owner opaque label, UUID/tuple/SQL order and original authority generations. Only then exercise the original tests through tracked workers and owned originals.

The full identity builder's `True` flag is required for composition fidelity even though registering the resulting handler adds no native task/startup by itself. Registration has to complete before the first original closes further registration.

## Explicit ROOT clock decision

ROOT adjudicated the remaining clock choice after the initial source check: the helper must use **the same existing `case.clock` consistently** for guard, accounting, identity, full action-memory and seed. It must not construct a second `_ActionClock`, reset or rewind fixture time.

The complete dependent proposal must explicitly translate old `_now` mutation to forward `.advance(...)`, retain the +1-second retry and exact-at-expiry relation, and compare original creation time to a captured `initial_time` rather than the old absolute `_NOW`. The fixed source-mismatch corruption literal stays byte-exact because its oracle is a canonical mismatch, not an elapsed-time interval. Current fixture `FakeClock` has `_start/_monotonic`, not effective `_now`; silently retaining old writes would be wrong. The base phase itself does not make or test these adaptations; independent review of the complete helper/test proposal is still required.

## Child boundary correction

`approval-child-memory-singleton-inventory.md` now has an explicit ROOT decision addendum. Existing `guest_identity_base` with False is **not an approved whole-composition substitute**. Future child work must preserve True and both `k2/n1` cases. Its original fixed clock and committed orphaned signed-provider-receipt boundary require a separate later exact design. This ordinary base-selection review authorizes no child implementation, new receipt persistence or qualification.

## Evidence limits and pins

No runtime, no-native constructor control, facade-count test, complete 29-case source audit, native positive or teardown result is claimed here. The exact base patch is acceptable as part of the coherent reviewed batch, not a standalone successful migration. Pending HTTP lifecycle design and the broad goal remain separate.

| Source | SHA-256 |
| --- | --- |
| `tests/owner_lockout_support.py` | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` |
| `tests/identity_support.py` | `be6b4a213ec350f1eda145967cbdc8630b51a4718dcba155dd5bbbd655bc1067` |
| `tests/fixtures/owner_lockout_custody.py` | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` |
| `apps/core/src/tuntun_core/bootstrap/container.py` | `820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752` |
| `apps/core/src/tuntun_core/bootstrap/action_memory.py` | `a39aa75c91df1ac856701c1e26d6d056e877cd9647088464e5db9bba7fbaeb8d` |
| `apps/core/src/tuntun_core/deploy/owner_lockout_scope.py` | `6906bff57a94dd0056c68586894bc78fcc96c833c5df37eba530770fc7a803e5` |
| `apps/core/src/tuntun_core/workers/subject_revocation_worker.py` | `391f001946ccdfd1419620380456aa5b3aa00a9c6be852fd5fbfe70c04792f7b` |
| `apps/core/src/tuntun_core/services/search/route_authorization.py` | `18f2e2fbf61252405435e76674abdb3aafe6a7674c38e70b0fe55c95f182bb35` |
| `apps/core/src/tuntun_core/services/budget/guard.py` | `382f226cfd4f60876a69166e6d5c75cf380c9fcf79464fa2f546c29db9138bb1` |

