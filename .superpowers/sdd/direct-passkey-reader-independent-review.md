# Direct passkey reader — second independent source review

**Initial semantic review: accept. Subsequent collection evidence identifies the import-order defect documented below; acceptance now requires that narrow correction and ROOT's repeated setup check.** This reviews the complete proposal against the two original definitions (one positive plus four negative cases), the actual seed helpers, accepted fixture/custody path and real passkey reader. It is not an applied-byte or runtime-success verdict.

Reviewed proposal SHA-256: `8d68380584eec113a503ae588f893cbce2b5e416695aca91aad1001084b173a7`. Fresh baseline pins match the proposal: reader `b7203567553da0da0f210452d48c43eaacb2b8a36437bb061466e3b0c8d48094`; passkey support `be8ceb267c294e5901a4f9ab882cc492a1980d175d7040686e92cfd6ec6e0fa2`.

## Preservation and real authority

- `guest_identity_base` returns the actual composed factory before any original and skips the fixture's owner/credential seed. It therefore permits the original fixed household 9401, owner 9402, credential 9403 and session 9410 without creating a second credential. The helper checks exact case/factory/service/custody identities and zero originals before and after setup.
- The original generated P-256 key, credential bytes/hash/COSE/user handle, sign count, transport, RP/origin, generation/version/recovery values and original timestamps are reused through unchanged seed bodies. The support clock resolves through the installation fixture to `tests/integration/deploy/test_clean_bootstrap_preflight.py:45`, exactly the passkey `_NOW` value, `2026-09-05 12:00 UTC`.
- The actual `ProductionOwnerPasskeyAuthService.passkeys` first validates the persisted principal and WebAuthn session authority, then reads active credentials, commits the actual original and builds `PasskeyListView`. No validator, credential projection, authorization result or DTO is replaced. The three original positive assertions remain exact.
- All four original parameters remain. Each of the three authority SQL updates has the original statement and parameters and commits before service construction/read. The mutation callback returns None. The expiry case advances the same accepted clock to the exact original absolute expiry; the earlier idle expiry is also exceeded, just as originally. This does not claim isolation of the absolute-expiry predicate. The original broad `PermissionError` oracle remains unchanged.
- Synthetic persisted admin/session inputs are explicitly labeled; this is not a successful WebAuthn ceremony, fresh grant, qualification or attended recovery proof. The existing guard is composed but no family writer is entered.

## Optional wrapper and custody

Only `_seed_webauthn_session_authority` gains keyword-only `custody=None`. A fresh pure-text comparison of its complete `connection.exec_driver_sql(...)` body with the proposed body returned exact equality. Existing positional inputs, `None` return, fixed credential/version/time dependencies and default `engine.begin()` context remain unchanged. The other two helpers are reused without editing their SQL or wrappers.

Every selected call supplies the actual custody and exact observed engine. The custody branch invokes existing `owner_sync_connection(..., commit=True)`: observation before connection; actual `BEGIN IMMEDIATE`; normal commit; actual connection close in finally; actual native guard/reservation/registry and wrapper-release observation afterwards. Body, commit or close failure is not swallowed; uncertain release remains recorded. This is sequential pre-original synchronous setup, not an engine stand-in or an untracked async worker. All three contexts end before `_canonical_await` starts the exercise.

The later negative SQL uses `_canonical_sql` inside the sole tracked exercise, with real commit/exit/release checks. Reader-created originals are observed on the same actual factory and allocating task. `_canonical_await` settles its exact worker; the existing outer fixture finally remains the only factory/engine/path closer. No local `aclose`, second factory/engine, reopen or native-original transfer is introduced.

The selected tests remove the only uses of the two removed imports. The plugin and per-test phase marks do not select the preceding no-native control or the following excluded HTTP/action-memory runtime test. Their exact applied preservation still needs comparison after ROOT's patch.

## RED and next review boundary

Applying only reader changes is expected to fail at the missing `custody` keyword after two separately committed, closed and positively observed seed connections. That is a **setup API RED**, not production authorization rejection. Only ROOT's actual terminal result including fixture teardown can establish that this failure really drains the accepted lifetime; source compatibility is not runtime evidence. After the wrapper is applied, the real positive and all four negative cases remain required. Repeated positive runs do not increase the five distinct cases.

Read-only shell/text/hash checks and this Markdown write only. No Python/import/tests/statics/native operation, source edit, network or Git action occurred. Verification-before-completion discipline is applied to the source claims above; no unexecuted test result is claimed. Ready for ROOT's applied diff and original snapshot paths.

## Collection failure: concrete import-order correction

Read ROOT's complete `direct-passkey-red.json`: terminal `4b5ecf`, exit 4, reports collection failure before the fixture or test ran. It is **not** the expected missing-custody-keyword RED and establishes no seed or native teardown result. The trace is:

`reader → production_passkeys (line 99) → approval_evidence_producers (line 40) → owner_lockout_support (line 201) → production_passkeys._assertion`.

The last module is only partially initialized: `_assertion` is defined much later (line 1346). The proposed local support imports execute too late; the `pytest_plugins` assignment also occurs only after this module-import chain. My initial source verdict did not catch that collection-order dependency and is corrected here.

The smallest source-supported fix is to import `from tests import owner_lockout_support as lockout_support` at the reader's module boundary **before** its passkey-support import, and remove the two redundant function-local support imports. No seed-wrapper change is involved in this fix. With support as the first entry, it imports passkeys, which imports approval support; approval support only stores the partial support module alias, dereferencing its helpers inside later function bodies. Passkeys can then finish its helper definitions before support requests the four named functions. This is the established support-first entry used indirectly by the accepted consent/metadata modules.

Do not move fixtures into a global parametrization, alter the plugin list, change any default fixture policy, extract unrelated shared functions or modify validators. The existing module-level asyncio mark and two local accepted-phase markers stay identical. This is an import-graph ordering correction, not extra authorization or a native lifecycle change.

ROOT should repeat the exact positive selector after that single correction while the session-authority wrapper is still unchanged. Only reaching the genuine fixture/test setup and failing on the missing optional keyword can establish the intended setup-capability RED; then actual fixture teardown must still succeed. Collection success and later native/authentication results remain ROOT's separate evidence. Systematic debugging was used to trace the exact partial-module cycle before recommending the single import-order change; no import or runtime was performed by this reviewer.
