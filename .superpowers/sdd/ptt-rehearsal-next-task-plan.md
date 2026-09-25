# Next task: one installed guest PTT offline rehearsal

Read-only fixture-plan agent: ptt_rehearsal_fixture_plan. No production seam is
missing; do not add architecture or bypass gates. Create only
tests/integration/test_installed_guest_ptt_offline.py with one file-local fixture
and one synchronous test, test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities.
Use asyncio.run for async seed/run; public live_cloud_talk_gate_available must run
outside an existing loop. This is a next-task design input, not implementation or
evidence of a passed rehearsal. See ptt-offline-integration-gap.md for source map.

## Fixture and authority

1. Private ApplicationPaths.create(tmp_path / "installed-tuntun"), real Alembic
   head SQLCipher with bytes([1])*32 matching the existing runtime identity helper.
   Root/data0700, DB0600; verify PRAGMA cipher_version and exact migration heads;
   dispose seed engine before the public gate.
2. Keep installed_test_production_openai_runtime_identity(container_module,
   application_paths, now=FIXED_NOW) active throughout. Also patch the installed
   module's separately imported MacOSKeychainSecretProvider to
   TestProductionMacOSKeychainSecretProvider and _installed_application_root to
   the private root. Clear only _BLOCKED_OPENAI_ENVIRONMENT names with monkeypatch.
3. Seed five Task1 service/account slots using exact triples in identity.runtime:
   profile, receipt, action_parameters, audit_chain, audit_payload. Use distinct
   sha256("installed-ptt-{slot}").digest roots and ASCII key IDs. Repeated-byte
   fixture roots are rejected by the production Task1 key provider.
4. Keep exact _SystemClock class, patch only now to controlled aware2026-09-20
   04:00UTC within packaged resource validity. Disclosure decisions advance one
   second each; do not freeze observation across admission/composition or patch
   monotonic time. Redirect live_cloud_bundle._resource_materialization_parent
   to0700 temporary directory; keep real packaged loading/currentness.
5. Seed one household, active owner subject/current_owner_authority and canonical
   active Reachy device following test_installed_live_cloud_context_sql. No guest
   sessions/disclosures/consents are preseeded.
6. Seed provider.review.openai using _openai_review(now) shape from
   test_route_authorization_once.py: cloud_stt/reasoning/tts, reviewed models
   gpt-transcribe/gpt-5.6-sol/tts-1, helper project commitment "a"*64,
   enforcing USD provider-month limit/canonical settings commitment.
7. Build real temporary installed access, policy_guard.require_current, derive
   review/STT/TTS provenance with openai_speech_activation_snapshot_uuid.
   Follow test_sql_cloud_activation_evidence_store shapes; sign exact evidence
   with bind_cloud_stt_activation_evidence/bind_cloud_tts_activation_evidence and
   access.task1_keys.receipt; production encode and atomic evidence_store
   upsert_openai_speech_pair. Same measured/issued time, >1h expiry, nonzero unique
   receipt IDs/capture digests. Close access. No placeholder HMACs.
8. Replace only PosixLocalGuestDisclosurePrompt physical input with async yes
   prompt, record ordered presentation/decision events and advance clock.
   Keep real collector, SQL writer, consent bootstrap and SQL context admission.

## HTTP boundary only

Patch openai.client.httpx.AsyncHTTPTransport to a recording httpx.MockTransport
subclass (records closure). Keep AsyncOpenAI/client builder/adapters/gateway/route
authorization/budget real. Reject unknown method/host/path locally. Never log keys.
- POST /v1/audio/transcriptions -> application/json, x-request-id:
  {"text":"Hello TunTun","usage":{"type":"duration","seconds":"0.02"},
   "languages":[{"code":"en"}]}.
- POST /v1/responses -> text/event-stream: response.output_text.delta containing
  {"answer_text":"Hello from offline rehearsal.","answer_language":"en",
   "memory_proposals":[],"action_proposals":[],"uncertainty_micros":0};
  response.completed with id/required Response fields and usage input8/output7/
  total15; input_tokens_details cached_tokens0/cache_write_tokens0 and
  output_tokens_details reasoning_tokens0.
- POST /v1/audio/speech -> nonempty even-length PCM16,20ms at24kHz,
  application/octet-stream and x-request-id. Single sentence yields one TTS.

## Physical boundary only

private_repository + publish_state_with_status ACTIVE from
tests/fixtures/reachy_a05_commissioning.py, CORE_TERMINAL_TOGGLE input mode.
Replace TerminalPttInput with scripted START/SUBMIT. Replace SshPttBridge.connect
by construction of a REAL SshPttBridge over file-local queue-backed in-memory
process owning/joining a REAL ReachyPttSession task. Reuse simple media/buffer/
clock/spawner shapes from test_poc_ptt_loop,20ms synthetic capture. Keep real
CorePttSessionSupervisor/frame guards/playback/complete safety receipt and ACK.
No SSH, subprocess or listener. Process.close joins edge task and closes once.

## Sequence and assertions

Public installed gate true -> production_live_cloud_dependencies ->
ReachyA05TalkRuntime(repository) -> asyncio.run(run_live_cloud_reachy_managed(...,
runtime=runtime,turns=1)) == [COMPLETED]. Observational wrappers may call/return
original access/container build/start solely to retain assertion references.
At provider credential get, query captured real engine to prove consent already
durable; never inspect/log credential content.

Assert:
- Composition observation later than admission; exact purpose order STT,reasoning,
  TTS and disclosure device_sequence;3 granted consent receipts under same context
  committed before credential get, client/transport creation and HTTP send.
- Exactly3 HTTP purposes in order, store:false/reviewed model values.
- Nonempty edge playback, both outcomes COMPLETED; exactly1 accepted SAFETY_ACK,
  complete bridge final_safety_receipt and final_outcome COMPLETED.
- Scripted input closed, process closed once, edge task joined.
- Session closed/closed_at;3 succeeded/finished provider_calls; matching settled/
  finished budget_reservations and cost_ledger entries; one reasoning response
  receipt bound to exact guest context/turn.
- Transport.aclose ran; captured post-start background tasks done; process lease
  require_held raises core_process_lease_not_held.
- SQLCipher registry absent before final SQL reopen; query same private DB/key,
  dispose and verify registry absent again.

Command: .venv/bin/python -m pytest -q tests/integration/test_installed_guest_ptt_offline.py
This proves deterministic installed offline composition only, not physical device,
actual provider/Keychain/installed state or home readiness. Do not substitute the
whole managed run with COMPLETED or weaken real readiness/authority/safety gates.

