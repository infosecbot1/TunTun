# Installed guest PTT offline rehearsal design

## Intent and scope
Close the integration gap between the existing installed gate/container/SQL authority
and one actual direct core/edge PTT conversation. The previous repair pass is accepted;
do not repeat it. Full project scope remains active. This offline integration test
requires no VPN change or live-system authority.

## Selected design
Two independent test units: a small in-memory physical boundary fixture preserves
real SshPttBridge/ReachyPttSession and is qualified through the existing fake-voice
runtime; one installed integration test consumes that boundary while preserving the
real cloud pipeline, consent, signed activation, SQLCipher, budgets and teardown.
The fixture is tested independently so physical protocol setup can proceed in
parallel with installed authority/HTTP setup. A single giant test module was the
earlier design input; the two-file boundary extraction is a small test-organization
decision under the user's existing authority, not a production design change.

Alternatives: replacing the full managed turn with COMPLETED misses the integration
gap. Using actual SSH/provider calls crosses authority boundaries and adds hardware
dependencies. A shared generic simulation framework is unnecessary. Only the small
physical test helper and its qualification test are added alongside the full test.

## Requirements
- Preserve real installed container, SQLCipher/head, runtime identity/activation, consent, OpenAI SDK/adapters, gateway/budget, core/edge PTT framing and safety.
- Substitute only private paths/time, in-memory Keychain backend, human input, HTTP transport and physical byte/media boundaries.
- Never fabricate readiness, consent, session finish, provider success, safety receipts or whole-turn outcomes in the full installed test.
- Real SshPttBridge and ReachyPttSession must exchange the normal safety receipt/ACK.
- No network/listeners/subprocesses, hardware, real installed DB/secrets/Keychain/provider calls, installations, staging, commits or git mutations.
- Existing .venv only; temporary synthetic SQLCipher, receipt keys and commissioning evidence only.
- Preserve all154 prior dirty files byte-identically; initially create test files only. Report any demonstrated production defect before widening ownership.
- All event-gated tasks, transports, sessions, factories, engines and leases must drain/close on success and failure.
- A passing rehearsal is not live home readiness or full Phase1 completion.

## Required full-test observations
The installed gate succeeds outside an active event loop. Real runtime starts and
admits one guest consent context. Clock advances during disclosure. Three ordered
purpose receipts are durable before provider credential get/client/HTTP; real
signed activation reread accepts later observation. Exactly one STT, one reasoning
and one TTS request pass through SDK/MockTransport with reviewed models/store:false.
Real core/edge capture/playback completes with one safety ACK and complete receipt.
Durable context closes, all3 provider calls and budget reservations settle, one
reasoning response receipt is bound, transport/input/process/edge/background tasks
finish, lease releases and SQLCipher registry empties. Always inspect schema for
exact stored status spellings; do not change production schema to fit expectations.

## Evidence and limits
See .superpowers/sdd/ptt-rehearsal-next-task-plan.md for exact fixture seeds, response
payloads and seams. This design introduces no production API/schema/policy changes.
If a real production seam fails, preserve its RED evidence and diagnose before a
bounded separately owned repair; never loosen the test to turn failure green.

## Self-review
Requirements map to physical boundary qualification and the integrated success
scenario. Boundaries stay below the authorities being tested. No UI/visual decision,
new dependency, generic framework or unresolved product policy is involved.
