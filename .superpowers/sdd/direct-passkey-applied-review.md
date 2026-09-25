# Direct passkey readers: independent applied review

## Verdict

Spec: ACCEPT for the two original direct-reader definitions / five parameter-expanded cases. Quality: ACCEPT; no concrete remaining source blocker found. This review closes the earlier, explicitly recorded collection/import finding after the support-first import correction and authentic setup-API RED. It does not approve the unchanged broader HTTP/action-memory test or claim whole-module, whole-suite, installation, or home readiness.

Review was source-only: shell reads/hashes and independent JavaScript text comparisons; no Python imports, tests, native operations, source edits, or cleanup were performed by this reviewer. Runtime and static-check evidence below was executed by ROOT and read from the saved result artifacts.

## Exact preservation and final bytes

The complete beforeimages at `/private/tmp/tuntun-direct-passkey.qeTH2J/{reader-original.py,passkey-original.py}` were independently reconstructed using every context/deletion line in `direct-passkey-applied.diff`. Both complete reconstructed files exactly matched the initial applied files: reader 37,933 → 39,000 characters and passkey support 159,321 → 159,430 characters.

The final reader is exactly that reconstructed reader with one formatting-only successor: collapse the third seed call, `_seed_webauthn_session_authority(engine, principal, custody=case.custody)`, onto one line. This whole-file comparison matches all 38,986 final characters; the support file remains unchanged at 159,430 characters. Fresh source hashes are:

- Reader: `d1bfe689ebaca2bdcab5138a7b636806b9bc864b2b3b2cf0dc3b8d731848507c`.
- Passkey support: `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3`.
- Reviewed proposal: `8d68380584eec113a503ae588f893cbce2b5e416695aca91aad1001084b173a7`.

Only the two intended reader definitions change, plus the new accepted-only context helper and support-first import. All four other reader declarations are exact; the larger excluded runtime test and no-native authority-before-projection control are preserved. In passkey support, only `_seed_webauthn_session_authority` changes; all 82 other declarations are exact. Whole-file reconstruction additionally preserves untouched imports, decorators, shared helpers, and inter-definition spans, not merely assertion counts.

The original positive assertions remain exact: `PasskeyListView` type, one result, and credential ID 9403. The four negative parameter values remain `changed`, `revoked`, `owner_epoch`, and `expired`; the entire mutation-SQL dictionary and original broad `PermissionError` oracle are preserved. Expiration still advances to the original absolute expiry; no stronger reason assertion is invented.

## API, ownership, and authorization boundaries

The accepted helper uses the existing `guest_identity_base` resource owner, engine, factory, real services, keys, and clock. It checks exact service/factory binding and observed custody with zero originals before and after the three synchronous setup operations. The household/owner/passkey, administrative session, and WebAuthn-session-authority seeds preserve the original values and complete SQL bodies. The original helper's `custody=None` default continues to use `engine.begin()`; the sole optional branch uses the existing `owner_sync_connection(custody, commit=True)` contract, including actual commit, physical close observation, failure retention, and primary-error handling.

The three setup connections close before the single tracked canonical exercise. The positive read uses the actual passkey service on the accepted factory. Negative SQL runs through canonical owned originals with the same commits and service checks. There is no new engine, factory, owner, reopen, local cleanup, fabricated reader success, or relaxed authorization. Persisted session setup remains explicitly synthetic historical test input; this is not a WebAuthn issuance, fresh grant, recovery qualification, or real-device authentication proof.

The original direct import order was genuinely cyclic: reader → passkey support → approval producer → owner-lockout support → named import from partially initialized passkey support. Importing owner-lockout support first at the reader boundary resolves that concrete cycle; removing the two local duplicate imports does not change fixture policy, async mode, or the two per-test phase selections. No `sys.modules` or import bypass was introduced.

## Recorded verification and limits

- `direct-passkey-red.json`, terminal `4b5ecf`: exit 4 during collection, before fixture execution. This is the resolved import-cycle finding, **not** the intended setup RED or a production authorization failure.
- `direct-passkey-setup-red.json`, terminal `ee192b`: exit 1, one failed case in 1.39 s, exact unexpected `custody` keyword at the third setup helper. The first two real synchronous seeds had returned; the output reports no teardown error. This is the authentic missing-wrapper API RED, not a production defect.
- `direct-passkey-positive-green.json`, terminal `f0953d`: exit 0, one passed case in 1.40 s.
- `direct-passkey-negative-green.json`, terminal `c5fef7`: exit 0, four passed cases in 3.11 s.
- `direct-passkey-statics.json`: initial Ruff check passed; format check `4d1b24` identified exactly the one call-layout change above. Final Ruff `70ef0e`, format `45211f`, and ROOT's preservation checker `3eb5bf` all exit 0. The saved preservation output corroborates four untouched reader definitions, 82 untouched support definitions, three positive assertions, four negative parameters, all SQL/raises, and the seed SQL/default.

The five distinct native cases passed before that independently proven formatting-only successor; this report does not relabel those executions as a final-byte rerun. The repeated positive and RED attempts are not additive coverage. Both passing native outputs retain the two recorded warnings (LangChain pending deprecation and pytest assertion-rewrite warning). Subsequent expanded regression was not yet terminal evidence supplied for this review and is not claimed here.
