# Accepted direct consent-read tests: independent source review

## Verdict

No blocking findings in the complete `consent-read-accepted-tests-delta.md`. The two proposed cases match the actual extracted `ConsentReadService`, accepted metadata helpers, SQL repository, and custody APIs. This review read source only and edited this Markdown; no Python/import/test/runtime/native/Git/network execution occurred. The target test module was not yet present at the source inspection, so this is a proposal review, not an applied-file or passing-test claim.

## Real reader and receipt semantics

The constructor receives the exact accepted factory and a real `HmacReceiptSigner` initialized with that base's actual receipt keys. The exact-type assertion excludes accidentally testing `ConsentService` through inheritance, and the object has no mutation scope or grant surface. The full identity service already present in the accepted fixture is not the reader under test.

The reused `_profile` helper seeds an active K2 subject with the actual base household/owner and guardian generation one. `_receipt` signs the complete domain receipt fields with `HmacReceiptSigner` and inserts them without changing the subject's current pointer. Thus the explicit empty-pointer assertion is compatible with the production current-read behavior, not a fabricated current pointer or a skipped check.

The positive case calls the actual current, current-assessment, latest-assessment, and standalone household-bound read methods. Current receipt identity, denial state, observation time, expiry boundary, and latest state match their actual API contracts.

The negative case first demonstrates that the older signed receipt is current, then demonstrates that a distinct newer signed receipt is current. Their timestamps are unambiguously ordered (`now - 1 hour` versus the helper's `now - 1 minute`) and both precede observation time. The bit-flipped 32-byte HMAC is committed as intentional setup before the baseline snapshot. SQL `latest` orders by `created_at DESC LIMIT 1`, and all three methods authenticate this eligible newest row, so the exact `consent_receipt_hmac_invalid` expectations are correct. An older-row fallback would incorrectly return/assess the demonstrated valid older receipt and fail these assertions.

## Read-only observation and ownership

The SQL recorder is cleared after setup writes and the baseline snapshot. Its captured tuple is taken after the reader calls and before the after-read snapshot, so the nonempty statement assertion cannot pass solely because the final snapshot emitted SELECTs. The actual methods inspected use profile/receipt SELECTs and rollback, not DML, audit insertion, pointer repair, or session refresh. The complete relational snapshot additionally checks that observed reads preserve all persisted rows, including the intentionally corrupted newest row.

The prefix probe is a bounded check for the current emitted SQL, not a general SQL parser: it does not classify arbitrary CTE/comment-prefixed writes or observe every DBAPI-level commit. Do not describe its `COMMIT` string check as comprehensive transaction instrumentation. Explicit rollback/terminal-release assertions, the standalone method's inspected rollback path, custody observation, and full relational equality are the complementary evidence here. No false no-DML conclusion was found for these actual read paths.

Every operation uses the existing factory and sequentially awaited `_canonical_await` calls. Each helper settles its tracked worker and checks original release before returning; no concurrent gather, detached task, second loop, second factory/engine, or separate cleanup lifetime is introduced. Explicit-original checks assert rolled-back, exited, terminally released state. The existing metadata fixture removes only its listener, while outer `lockout_case` retains sole native/factory/engine/path cleanup responsibility.

Fixture aliasing follows the already-used module-attribute pattern. The module selects only `identity_base`, without modifying fixture defaults. Owner/generation and zero recovery-run/qualification assertions remain explicit. Synthetic session/receipt setup is not represented as WebAuthn issuance, family qualification, or a production grant.

ROOT can apply and verify these two cases under the existing accepted-route constraints. No additional matrix or broader native execution is requested by this review.
