# Installed guest PTT: smallest offline integration gap

Investigation date: 2026-09-20. Scope: first supervised guest PTT through the existing installed direct composition. No production/test edits, installs, network, listeners, real installed database, Keychain, provider, hardware, or Git mutation were performed. One pure in-memory diagnostic used the existing `.venv`.

## Finding

Add one integration file, `tests/integration/test_installed_guest_ptt_offline.py`, with one fully migrated temporary SQLCipher installation fixture and a successful single-turn rehearsal. Preserve the real installed builder, container startup/readiness, guest admission, consent persistence, activation verifiers, route authorizer, budget guard, OpenAI adapters, and managed cleanup. Replace only environment/time, physical input/transport, Keychain backend, and provider HTTP boundaries.

This is feasible with current seams. It does not require owner HTTP, face recognition, operational read ports, a network listener, or an architecture rewrite. It is not presently safe to expect this test to pass: source inspection exposes a ceremony safety-binding problem before composition, and a separately reproduced activation-currentness comparison problem at composition.

## What existing tests actually exercise

| Existing coverage | Real part | Substitution that leaves the gap |
| --- | --- | --- |
| `tests/unit/poc/test_installed_live_cloud_production.py:285` | Activation parsing and policy/pair binding | `_Guard`, `_PairStore`, `_NowClock`; no SQL authority and no `expected=` reread with elapsed time |
| Same file, `:441` | Public dependency creation remains lazy | Replaces resource currentness and installed-access construction; never starts the container |
| Same file, `:496` | Partial access construction cleanup | Replaces paths, keys, SQLCipher engine, UOW factory, identity-reader constructor |
| Same file, `:553` | Managed failure closes opened access | Replaces installed access and intentionally fails the resource check immediately after access opens, before `ProductionContainer.build` |
| `tests/unit/poc/test_installed_live_cloud_composer_state.py:63` | One-shot composer transitions and resource checks | All three build/admit/compose delegates are synthetic; `_Runtime`, `_Sessions`, and `_Factory` do no production work |
| `tests/unit/poc/test_installed_live_cloud_admission.py:39` | Admission orchestration and result validation | Resolver, session open/finish, collector, and consent service are fakes; `_Sessions.finish` returns success without a coordinator safety barrier |
| `tests/integration/test_installed_live_cloud_context_sql.py:83` | Resolver query against migrated identity tables | It stops before sessions, consent, activation, container, and budget. The global `migrated_sqlcipher_engine` is ordinary `sqlite+pysqlite`, with selected identity migrations (`tests/identity_support.py:3701`), not SQLCipher/head |
| `tests/integration/test_live_voice_sql_sessions.py:61` | Durable guest sessions | Session manager receives fake budget and fake Reachy safety, not the installed PTT authority |
| `tests/integration/identity/test_production_container_wiring.py:415` | Real container and full SQLCipher schema | Container tests supply `_ReachyStartupSafety` and explicit synthetic keys; they do not invoke installed guest admission/composition |
| `tests/integration/test_poc_ptt_loop.py:612` | Real direct core/edge supervisors and audio framing | Uses `fake_voice_pipeline` at `:634`; no installed authority, SQL consent, production budget, or activation |
| `tests/unit/poc/test_reachy_a05_talk_runtime.py:36` and similar cases | Reachy runtime binding/cleanup orchestration | Usually replaces `CorePttSessionSupervisor` as well as the SSH bridge |

The useful new assertion is that these real pieces work together for one installed guest turn. Repeating unit matrices for UUID formats, composer replay, malformed evidence, framing, or disclosure token parsing would not close this gap.

## Two specific defects the fixture must expose

### 1. Disclosure ceremony finishes a turn with no PTT bridge bound

`installed_live_cloud_production.py:640` passes the composer's real `ReachyLivePttSafetyAuthority` to `ProductionContainer.build`. The direct container puts that Reachy object into `TurnCoordinator` (`container.py:2415`) and `SessionManager` (`:2472`).

Before a PTT runtime is invoked, `InstalledGuestLiveAdmissionService.admit` opens a separate ceremony turn and calls `sessions.finish(ceremony_turn_id)` (`installed_live_cloud.py:485`, `:517`). `SqlGuestVoiceSessions.finish` delegates to `SessionManager.finish` (`bootstrap/live_voice.py:119`); that delegates to `TurnCoordinator.finish` (`services/sessions/manager.py:225`). The normal finish always runs the full safety barrier (`turn_coordinator.py:353`, `:490`), which calls `reachy.stop_all(ceremony_turn_id)` (`:740`).

The installed PTT authority rejects every non-null turn without its exact active bridge (`adapters/reachy/production_ptt.py:145`). The actual bridge is connected and bound later, inside `ReachyA05TalkRuntime._run_turn` (`:376`, `:401`), after admission and composition. Therefore the real ceremony cannot complete that safety barrier as currently wired. This is a source-traced defect; the full SQLCipher rehearsal was not executed in this investigation. A test must not replace session finish or the authority to manufacture a successful admission.

### 2. Unchanged activation fails a later reread solely because time passed

`_CurrentOpenAISpeechActivation.observed_at` participates in generated dataclass equality (`installed_live_cloud_production.py:114`). Each read samples `access.clock.now()` (`:314`). `_same_activation` requires complete dataclass equality (`:460`), and composition rereads with the previously admitted activation as `expected` (`:808`). An elapsed timestamp consequently fails despite the same policy, receipt pair, generation, and authority ID.

An in-memory diagnostic using `_policy`/`_speech_pair` from the existing unit test and `_current_openai_speech_activation` at `NOW` and `NOW + timedelta(microseconds=1)` produced:

```text
same_authority_id: True
same_policy_and_pair: True
activation_matches: False
```

The new fixture must advance the wall clock across disclosure/admission and composition while all evidence stays within its expiry. Freezing `now()` would conceal this defect. The existing `_NowClock` always returns `NOW` (`test_installed_live_cloud_production.py:248`), and no successful `expected=` reread is tested there.

## Fixture design and exact seams

Use a file-local `installed_ptt_rehearsal` fixture initially. A shared framework is unnecessary.

1. Create one private temporary `ApplicationPaths` root and its `data/tuntun.db`, with a synthetic 32-byte database key. Run Alembic `head` against that file and retain real `create_sqlcipher_engine` and `AsyncUnitOfWorkFactory`. Follow `tests/integration/identity/test_production_container_wiring.py:357` or `tests/integration/storage/conftest.py:23`; do not inherit the globally named SQLite identity fixture. The installed root/data directories must be owned, mode 0700; the database mode 0600 (`installed_live_cloud_production.py:156`).
2. Redirect `installed_live_cloud_production._installed_application_root` to that same root. Reuse the boundary setup from `tuntun_testing.openai_runtime_identity.installed_test_production_openai_runtime_identity(container_module, application_paths, now=...)` (`packages/testing/src/tuntun_testing/openai_runtime_identity.py:175`). It redirects default `ApplicationPaths.create`, substitutes the in-memory Keychain backend in container/runtime-identity modules, and writes a real synthetic runtime-identity receipt. Also replace the installed module's separately imported `MacOSKeychainSecretProvider` with the same backend. Keep the context active for the complete run and cleanup.
3. Seed all five Task1 key slots (`profile`, `receipt`, `action_parameters`, `audit_chain`, `audit_payload`) with fixture root bytes and valid ASCII key IDs. The existing helper seeds database/audit/backup/records and OpenAI/Qwen synthetic credentials but does not seed these Task1 namespaces. Use the same database key in migration and backend; the helper's default database key is `bytes([1]) * 32`. Preserve `SecretProviderTask1IdentityKeyProvider.current_keys`, the exact fixed-path runtime identity reader, real receipt/anchor/registration checks, and real cryptographic verifiers.
4. Keep exact `_SystemClock` instances; monkeypatch their `now` method to a controlled, advancing aware UTC time. The installed constructor rejects other clock types (`installed_live_cloud_production.py:239`, `:599`, `:705`). Keep monotonic timing real unless a particular bounded cancellation scenario requires controlling it. Set fixture time inside the checked-in resource validity interval; do not make `LiveCloudPocResourceBundle.require_current` a no-op.
5. Load a real resource bundle. For the public packaged builder, redirect `live_cloud_bundle._resource_materialization_parent` to a private directory under the temporary fixture, preserving packaged resource loading and currentness checks. Alternatively supply a real bundle loaded from private copies of the repository resources. Do not allow the packaged loader to write to the user's cache (`live_cloud_bundle.py:353`).
6. Seed exactly one household, current active owner authority, and active canonical Reachy device. Reuse the SQL shapes from the context integration test but use valid real profile encryption if that data is read later. Do not seed guest consent receipts or guest sessions: admission must create them through the real services.
7. Seed one canonical `ProviderReviewV1` at `runtime_settings['provider.review.openai']` covering STT, reasoning, and TTS, matching the synthetic runtime identity and enforcing hard-limit commitment. `tests/integration/providers/test_route_authorization_once.py:188` and `:395` show the shape. Obtain the policy snapshot through the real `SqlOpenAISpeechActivationPolicyGuard`; derive review/provenance UUIDs from it, sign STT/TTS evidence with the fixture receipt key, and persist it with real `SqlCloudActivationEvidenceStore.upsert_openai_speech_pair`. The production unit test's placeholder HMACs are not usable with real verifiers. Preserve the real policy guard, store, current-pair reads, and STT/TTS activation gates.
8. Supply local synthetic disclosure input. Prefer replacing only the installed module's `sys` binding with local pipe-backed `stdin`/`stdout` objects, so real `PosixLocalGuestDisclosurePrompt` parses fixture yes/no tokens. This also avoids pytest capture's unsupported `stdin.fileno()`. A prompt object implementing `present`/`decide` is a smaller allowed physical-I/O substitute, but it must preserve real `LocalGuestDisclosureCollector`, `SqlLocalGuestDisclosurePresentationWriter`, and `GuestCloudConsentBootstrapService`. Do not replace the collector or return fabricated admission evidence.
9. Replace the provider's HTTP transport constructor at `tuntun_core.adapters.openai.client.httpx.AsyncHTTPTransport` with a fixture transport factory returning `httpx.MockTransport`. Provide deterministic STT JSON with duration usage, Responses SSE with exact usage/request ID, and PCM TTS bytes with request ID. Keep `build_openai_client_from_runtime_identity`, `AsyncOpenAI`, `OpenAITranscriber`, `OpenAISol`, `OpenAITTS`, `ProviderGateway`, `BudgetGuard`, route authorization, and receipt persistence real. Unexpected HTTP requests must fail locally. Record requests and transport closure; never include synthetic credential text in report/assertion output.
10. For the direct first-home PTT path, call `run_live_cloud_reachy_managed` with real `ReachyA05TalkRuntime` and a temporary `ReachyA05CommissioningRepository`, using `tests/fixtures/reachy_a05_commissioning.py` helpers. Replace only `SshPttBridge.connect` with a synthetic in-memory bridge and `TerminalPttInput` with scripted START/SUBMIT. Keep `CorePttSessionSupervisor`, the live factory's bridge binding, the production pipeline, coordinator, and session finalizer. A bridge built over the existing direct core-edge fixture can drive real `ReachyPttSession` with synthetic media and complete safety receipts. No SSH process or listener is needed.

The simpler `run_live_cloud_simulated_managed` path can be useful for an assembly-only check, but it is not sufficient as the direct PTT rehearsal: `run_live_cloud_simulated_turn` (`poc_voice.py:468`) opens the factory without calling `bind_live_ptt_bridge`; the actual Reachy runtime binds first. Do not substitute the entire managed `run_turn` with `COMPLETED`.

## Smallest scenarios

The minimum new test is `test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities`. It should start with the public installed evidence probe, then build public production dependencies and run one real direct managed PTT turn. The synchronous evidence probe must run outside an already active event loop, or in its own worker thread; the production API deliberately rejects an active loop. Advance wall time during disclosure, without changing any authority.

Assert observable results: gate available from the temporary installation; three purpose-ordered durable disclosure/consent receipts created before provider credential access/client construction; one STT, one reasoning response, and bounded TTS HTTP request(s); completed playback with exact safety acknowledgement; terminalized guest session/context; settled reservations and corresponding durable provider-call/response records; provider transport closed; background lifecycle tasks joined; core process lease released and database connection ownership closed. Query SQL state from a separate fixture connection after managed teardown where necessary. A gate success alone does not prove the later resource/consent/budget/turn path.

Reuse the same fixture for three narrowly scoped follow-ups, rather than duplicating unit permutations:

- `test_installed_guest_decline_stops_before_provider_access`: return no for the first purpose. Assert zero provider credential reads, clients, HTTP requests, and playback; observe durable session cleanup and release behavior. This also exercises the ceremony cancellation safety problem.
- `test_installed_activation_drift_after_admission_blocks_provider_access`: mutate one actual persisted authority after successful admission via an observing wrapper that calls the real admission delegate; assert composition rejects and managed cleanup runs. Do not make the policy guard itself return a synthetic denial.
- `test_installed_budget_denial_prevents_first_provider_send`: seed a legitimate exhausted/frozen budget state or valid tiny-cap fixture policy and keep admission/activation unchanged. Assert the real budget/gateway prevents HTTP send and turn/context cleanup is complete. This is distinct from the unit fake-budget pipeline tests.

The successful advancing-clock test is the first implementation priority. It should remain visibly failing until the production ceremony and activation defects are resolved; replacing those gates or freezing time would invalidate its purpose. A stop-during-provider scenario can reuse this fixture later, but existing direct-transport and unit safety coverage already covers many stop mechanics and need not be duplicated in the first patch.

## Validation boundary

This report is based on source tracing plus the isolated activation comparison diagnostic; it does not claim that a full installed rehearsal passed. Suggested eventual targeted command: `.venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_offline.py`. Run existing affected unit tests alongside it after an authorized fix. No production/test file was changed during this investigation.
