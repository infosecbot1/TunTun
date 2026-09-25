# Local-grant implementation source review

2026-09-24. Independent, source-only review of the bounded local-grant unit. **Accepted; no remaining P1/P2 finding in this four-file delta.** This is not acceptance of the connected owner-lockout replacement, canonical WebAuthn consumers, or normal-login qualification.

## Reviewed identities and method

Read the accepted local-grant appendix `66d3334954bc8ccee056e4dd1f1a0423abcabbf46ffd86dbef458b3a122b9b88`, its custody review, ROOT release, frozen main-plan retirement-reader/consumer requirements, and the complete four-file before/planned packet `6c610004b69508461d5d181a2d3d4cf77b3df4733ae2b0940f913add1a0e0a55`. Inspected whole-file textual deltas, current consumer/producer paths, selected migration helpers, real factory construction, and the strict worker-result record boundary. No imports, Python, tests, native operations, Git, or network were run by this reviewer; only this report was written.

| Current file | Independently checked SHA256 |
| --- | --- |
| `apps/core/src/tuntun_core/services/auth/local.py` | `7c4019368029324c208f020432eb45c7eb169b73f58931294a6ab4c75a74806c` |
| `apps/core/src/tuntun_core/services/auth/persistence.py` | `2877a71997973e128536453c2dbc310b0dad206462bb8f218c95834c6efba534` |
| `tests/identity_support.py` | `33b57f3a1ee5dc3ffc261432b6f5b4f77fc785c60d56a1814a7d1332c3b41f7d` |
| `tests/integration/identity/test_local_authentication.py` | `a4af7052c38c1b2f7ff41a43c06294f515fbe195b2b4ca8a8f5d2b069dd72e67` |

The shared custody helper remains `830098bf452e8a3f289b6a91e10339706199a2488c0b7496482a1e8864b26956`; the worker-result facade remains `dee0e2a762904c6dde8947ed8708a45a2984cca4749e24f7a8d9aa30d5694c21`.

## Production and partial-schema preservation

- `persistence.py:15–29` is the planned strict retirement-time reader: missing column is an error, only SQL NULL means unretired, and a non-null marker requires exact text/byte length, parseable UTC storage, and canonical round trip. No missing-column/default fallback was introduced. Its only difference from the packet's planned text is a formatter blank line.
- `local.py:135–151,1168,1542–1570,1792–1835` adds the private marker field, includes it in both grant SELECTs, and supplies it explicitly through the strict parser. Existing signed binding, assurance/recovery metadata, time bounds, and integrity validation remain intact. The live denial is after ordinary/recovery integrity validation and before returning the grant. All three target authority consumers use this loader; consumed/expired and exceptional self-delete context reconstruction cannot bypass it.
- `local.py:2231–2249` retains the current-subject check, exact ID/generation, single-use predicate, update values, and row-count handling; it only adds `AND revoked_at IS NULL` to the consuming CAS. No marker write, historical binding/HMAC rewrite, consumed-time rewrite, or broader revocation path was added. Unretired consumed-grant context still intentionally supports the existing expiry-independent historical flow, subject to its unchanged binding/subject checks.
- `tests/identity_support.py:3731–3807` matches the planned text exactly. It adds only the selected `0026` additive identity-column helper after the existing partial upgrades, and its guarded inverse before the existing downgrades. It does not install the full `0026` schema, search head, lockout evidence/epoch tables, or a fabricated Alembic head. Existing partial migration order and ordinary fixture defaults remain unchanged.

## Necessary generated-record correction

The original planned private field had `= None`. The actual asynchronous transfer boundary at `repository_facade.py:978–983` rejects any dataclass field default or default factory. The unchanged boundary must not be relaxed for this record.

The precise correction is accepted: `revoked_at: datetime | None` is required, without a default. A source inventory of `apps` and `tests` finds exactly one `_GrantState(...)` construction, in `_grant_from_row`; that construction explicitly supplies the strict parsed marker. Thus the change preserves required schema handling and the existing generated-record shape rule rather than adding a whitelist, fallback, or alternate transfer path. Comparing current `local.py` with the prerequisite planned full text yields exactly this removal and the two authorized final guard/CAS hunks, and no other delta.

ROOT's transfer-correction record `873b650e7caf829f62eb4b549f0bb8127e5c04c24e122da1c6eb4afa0f9ff170` correctly classifies the first five `_RejectedDeferredResult` failures (`90ee3f`) as prerequisite failures, not retirement behavioral RED. ROOT separately reports the default-only successor reached all five exact DIDNOTRAISE outcomes (`53ffa8`, 5.56 s) before applying the two live hunks. These are ROOT runtime observations, not independently rerun evidence.

## Five-case recipe and real custody

The existing test module's prior bodies are unchanged. The added body retains exactly `unused`, `consumed`, `consumed_expired`, `self_delete`, and `self_delete_expired`; no case, expected exception, or semantic branch changed from the accepted appendix. Current versus planned differences are import placement, formatting, and joining adjacent SQL literals without changing their value.

`test_local_authentication.py:4212–4446` creates a private synthetic SQLCipher database under the existing shared observer before any native open. All selected migration, relational owner seed, retirement update, and historical SQL reads use `owner_sync_connection`; module `op` bindings are scoped and restored. The partial schema asserts FK health, required additive columns, and absence of WebAuthn, lockout-run, and search tables. The seed matches the existing `_seed_subject` owner branch. The authentic accounting factory and identity container use that same engine/factory; captured-factory identity and observation checks remain explicit.

Grants are issued by actual `LocalAuthenticationService.start/verify`, not inserted or forged. The self-delete cases provision the genuine legacy local secret factor through the existing offline bootstrap, not a fabricated AuthContext; this is explicitly not WebAuthn. Previously consumed cases positively consume the grant with the real service and commit an exact original before retirement. Expired cases advance past real grant expiry. The deliberate SQL marker and self-delete subject-state setup are consumer fixtures, not claims that a replacement writer ran.

Each negative call uses `owner_original(factory)`, requires exactly `auth_grant_revoked`, rolls back, and checks actual `rolled_back`, complete exit, and terminal release. Before fixture shutdown, a fresh guarded SQL read proves exact preservation of binding JSON/key/HMAC, consumed time, issued/expiry times, and subject generation, with only the expected retirement marker present. The unchanged shared helper retains genuine originals/native/guard roots, same-task ownership, primary-preserving closure, and release-gated exact-file cleanup; no test finalizer repairs an assertion or asserts release by setting flags.

## Bounded disposition

Source acceptance covers this local reader/consumer/CAS unit and its five unchanged native consumer recipes. The four inherited compatibility selectors remain ordinary SQLite partial-fixture checks, not new native-custody evidence. ROOT owns current GREEN/static evidence and any wider regression release. No acceptance is inferred here for the complete replacement transaction, independent family qualification, all canonical consumers, or installed operation.
