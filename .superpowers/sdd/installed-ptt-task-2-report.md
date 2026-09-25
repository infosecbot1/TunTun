# Task 2 installed guest PTT rehearsal

Status: DONE. Full installed offline rehearsal passes after separately owned
production policy-boundary, disclosure-key and canonical-prompt repairs. Adjacent
installed coverage passes. Failure cleanup's idempotence issue was independently
diagnosed/reported; root owns that separate repair and covering verification.

Owned paths: `tests/integration/test_installed_guest_ptt_offline.py` and this report.
No production files, existing dirty files, helper files, index or commits changed.

## Design and source checks

- Actual SQLCipher engine, Alembic head, private ApplicationPaths, runtime identity
  helper and fixture-only Keychain. Five distinct SHA-derived Task 1 roots.
- Actual provider review, SQL policy guard, provenance UUIDs, signed STT/TTS
  activation pair and atomic evidence store publication.
- `_SystemClock` remains the exact production class; only its wall observation is
  controlled, advancing during real disclosure ceremony input. Monotonic unchanged.
- Actual collector/presentation writer/guest consent/context/container/readiness,
  SDK/adapters/route authorization/budget/managed runtime and finalization.
- Recording SQL inspection before every API-key get, transport construction,
  client construction and HTTP request proves three ordered committed grants.
- Socket connect/connect_ex/bind/listen/DNS and process creation denied before
  any installed construction. Paths redirected to temporary root/resources;
  installed module's local sys binding supplies inert disclosure descriptors.
- Schema-complete Responses SSE verified against the installed SDK's real
  ResponseStreamState, including initial created/item/content events needed
  before the text delta, plus completed response and exact usage.
- Real commissioning repository publishes current validated COMMISSIONED,
  STAGED and ACTIVE records with CORE_TERMINAL_TOGGLE. Existing convenience
  publication helper hardcodes old timestamps/input mode, so direct repository
  publication uses its validated deployment/state helper shapes instead.
- Cleanup observations run inside the active event loop immediately after real
  managed teardown, before asyncio.run can automatically cancel anything.
  Failure-only fallback closes owned processes/clients/containers/accesses and
  drains owned tasks without replacing the primary failure.

## Commands and evidence

- Scoped Ruff initial check/format found only formatting/line-length/import
  findings; formatting applied to owned test. Subsequent scoped Ruff check clean.
- First full command: `.venv/bin/python -m pytest -q
  tests/integration/test_installed_guest_ptt_offline.py` failed during fixture
  seeding with `NOT NULL constraint failed: runtime_settings.version` (1 setup
  error in 0.75s). Corrected the test INSERT to provide version 1; this is a
  fixture schema omission, not a production defect. Real SQLCipher/head/mode
  assertions had already passed. Tool output chunk `f26119` retains first run.
- Second run with `--tb=short`: 1 setup error in 0.65s; real
  `SqlOpenAISpeechActivationPolicyGuard.require_current()` raises
  `openai_speech_activation_commissioning_unavailable`. Explicit real runtime
  identity assertion passes; confirmation rerun still errors (0.69s).
- Inspection of the exception context in an isolated fixture run establishes
  `_RejectedDeferredResult: unit-of-work operations must return a synchronous
  data value`. A first standalone diagnostic used macOS `/var` symlink and the
  real path guard correctly rejected it; rerun using resolved private path
  exposed the relevant worker-boundary exception. No real installed data touched.
- Pure independent reproduction: passing the existing unit-test `_policy()` to
  actual `_reject_worker_result` yields `_RejectedDeferredResult: repository
  operations must return a synchronous data value` (chunk `65f12f`).

## Proven production blocker

`SqlOpenAISpeechActivationPolicyGuard.require_current` constructs and returns
`OpenAISpeechActivationPolicySnapshot` inside the `run_sync` worker. That class
contains validation/method behavior and fails the repository boundary's strict
frozen data-record validation. Thus actual policy/activation seeding is rejected
before PTT/HTTP. This failure is independent of all external boundary fixtures.
The minimal safe direction is built-in data across the worker boundary followed
by exact snapshot reconstruction/validation outside it; never loosen the generic
worker guard. Root notified; this agent has not edited production sources.

## Subsequent observations

- After the separately owned policy repair, the unchanged real policy/activation
  seed and public installed gate succeed. Test next fails during dependency
  construction (1 failed in 1.11s; chunk `a5f653`). Exception context shows missing
  `resources/live-cloud-poc/provider-defaults.yaml` in the editable source package.
  This is a fixture packaging gap, not an authority defect: wheel hooks provide
  canonical resources but editable imports do not. Root approved private resource
  path correction. The fixture reads actual `CANONICAL_RESOURCE_FILES` from
  `apps/core/hatch_build.py`, copies source bytes to a temporary package tree,
  asserts byte equality, and redirects only resource traversal. Real packaged
  materialization/commitment/currentness checks remain intact.
- Next full test reaches real container start and disclosure presentation, but
  fails admission before the first decision (1 failed in 2.02s; chunk `641e64`).
  Real consent repository raises `guest_disclosure_presentation_mismatch`.
- Diagnostic reads of failure traceback locals (chunk `f2bcf1`) establish exact
  mismatch: writer's payload and device-authority key ID is
  `installed-ptt-action_parameters-v1`; verifier expects
  `installed-ptt-audit_payload-v1`. No key material or credentials logged.
  Installed composition supplies `action_memory.action_parameter_commitments`
  to the local disclosure writer; identity repository verifier receives the
  audit-payload commitments from real container wiring. Distinct required keys
  prove the defect. Root notified; test does not merge keys or bypass verification.
- After root's disclosure-key correction, all three real grants commit before
  credential/transport/client access, and real SDK STT over MockTransport returns.
  Full test fails with managed context cleanup incomplete (3.86s; `6b21be`).
  Original-delegate diagnostic wrappers isolate the upstream cause: STT returns,
  then real reasoning-attempt preparation raises `ValueError(PROHIBITED_CONTROL)`
  (`6d9c54`). Independent pure canonical PersonaBuilder guest prompt contains two
  LF characters and real Redactor rejects it (`ca3167`). Prompt bytes/redactor
  were not patched, normalized, or bypassed in the fixture.
- At root's request, original `SqlGuestVoiceSessions.cancel/close_context`
  observers plus actual SQL isolate failure cleanup (`8ce3f8`): one same context
  transitions active/null closed_at to cancelled/2026-09-20T04:00:03Z;
  terminal becomes true and durable_active false. `close_context` sees the already
  terminal owned context and returns false; managed cleanup interprets that as
  incomplete. Registry is released. This is not foreign ownership or a live
  session leak; root notified of the completion-contract mismatch.
- Final SQL assertion now explicitly requires all three disclosure payload and
  source-device signing key IDs to equal the audit_payload slot. The real consent
  verifier is retained throughout.

## Final verification and self-review

- `.venv/bin/python -m pytest -q
  tests/integration/test_installed_guest_ptt_offline.py --tb=short`:
  **1 passed in 3.85s**, one existing LangChainPendingDeprecationWarning
  (`63a025`). Actual first GREEN follows the separately owned canonical prompt
  fix; neither actual Redactor nor test prompt bytes changed.
- `.venv/bin/python -m pytest -q
  tests/integration/test_installed_guest_ptt_offline.py
  tests/unit/poc/test_installed_live_cloud_admission.py
  tests/unit/poc/test_installed_live_cloud_production.py
  tests/unit/poc/test_installed_live_cloud_composer_state.py
  tests/integration/test_installed_live_cloud_context_sql.py --tb=short`:
  **100 passed in 4.13s**, same one existing warning (`4c8127`).
- `.venv/bin/ruff check tests/integration/test_installed_guest_ptt_offline.py`:
  all checks passed; `.venv/bin/ruff format --check` on same file:
  1 file already formatted (`744a09`).
- Test SHA-256:
  `7fe60b367c470ffe6ae0976d93e10b48c1076917c663eff5295b2991d5a08842`.

Success assertions prove the actual installed gate, exact SDK/HTTP path/model
sequence STT → reasoning(store=false) → TTS, three ordered granted SQL consents
before API credential/client/transport/HTTP access, three successful finished
provider calls, matching settled reservations/exact cost entries, and one bound
reasoning response receipt. Transcript PCM reaches the real edge/core frames and
nonempty playback follows. Both real core/edge outcomes are COMPLETED; exactly one
SAFETY_ACK and a complete bridge safety receipt are observed. Three disclosure
payload/source signing key identities explicitly use audit_payload.

Before asyncio.run closes its loop, managed teardown has already closed input,
processes, clients/transports, all captured UOW factories, and production lease;
captured background tasks have completed without an unobserved exception and no
new task remains pending. The SQLCipher registry is absent before final SQL reopen
and after final engine disposal. On failures, cleanup is confined to owned work,
preserves the primary exception, continues after independent cleanup errors, and
drains tasks created during this rehearsal. No assertions are supplied by cleanup.

All source edits by this agent were confined to the two owned new paths. The
root's baseline manifest remains the authority for byte preservation of prior
dirty work. No installation, real network/subprocess/listener/hardware/provider,
real Keychain, staged changes or commits were used. Root owns independent review
and broad covering verification; this report does not claim those checks.

## Limitations

Deterministic offline composition only. Synthetic receipt keys, provider responses,
human input, audio/media and commissioning artifacts. This cannot establish real
provider availability, installed Keychain state, physical Reachy behavior, home
readiness or full Phase 1 completion.
