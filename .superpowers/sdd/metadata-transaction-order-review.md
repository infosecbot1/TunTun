# Metadata transaction-order migration: independent review

**Spec: ACCEPT. Quality: ACCEPT. No actionable source defect found.** Reviewed complete final proposal `2ab4b5d27ecd6fe985ca08ccf2fe02f0ef0c1cfdb91161ccfb96a4f957bb6c48` against current module and saved beforeimage, both `83e113b74c2001df4786e2a649922015143c538a8cca9f0b4c8746ab4373721e`. The final reread includes the author's added source-string reconstruction note; the replacement code is unchanged from the initially reviewed `3360d052` artifact. This is a source gate, not a passing test result.

## Original oracles preserved

- Both event callback bodies, the complete `CheckedClock` and `DriftingAuthority` bodies remain verbatim. `CheckedClock.now()` still asserts actual engine entry before reading the same accepted clock; `monotonic()` remains `0.0`.
- The drifting wrapper first awaits the actual `rt.service.require_current_in_uow(uow, context, now)` with the exact original arguments. Only afterward does it return a copied context with `session_version=2`. This is the original deliberate post-validation drift, not a successful authority stub or earlier substituted denial.
- Exact `PermissionError` match `owner_read_authority_mismatch`, original `reader.profile(rt.context, rt.owner)` call, and final `len(rollbacks) == 1 and _metadata_sql(rt) == []` remain unchanged. No rollback filtering, weakened count or replacement exception is introduced.
- Listener registration, statement clearing, expected read failure, both removals in `finally` and the final assertion retain their order inside the one new tracked exercise. No setup/readback/diagnostic SQL enters the measured interval. The original listener-cleanup boundary is preserved, not replaced with manual engine or factory shutdown.

## Current API and accepted-fixture fit

The existing module alias `persona_metadata_runtime = consent_support.metadata_runtime` is available. Its fixture (`test_owner_consent_views.py:40`) completes its separate tracked synthetic-session seed before yielding, exposes `base/factory/clock/keys/context/service/household/owner/statements`, and keeps the real SQL statement observer on `base.custody["engine"]`. It has no `.reader` or `.engine`, so the proposal correctly loads the actual `SqlOwnerMetadataReader` through existing `importlib` and references the existing owner engine directly. All required imports/plugin/alias already exist; no neighboring helper edit is needed.

The fixture principal has `session_version=1`, and its real `ProductionOwnerPasskeyAuthService` is bound to the sole accepted factory and actual current credential. Its `require_current_in_uow` (`services/auth/owner_passkeys.py:595`) validates the persisted admin principal and WebAuthn session authority before returning the original context. The explicit synthetic persisted session remains test input, not genuine login issuance/recovery qualification.

Actual `SqlOwnerMetadataReader.profile` (`adapters/sqlcipher/owner_metadata_views.py:146`) enters `self._factory()` before invoking `_authorize`; `_authorize` (`:116`) then samples the supplied checked clock, awaits the authority and requires exact context equality before metadata selection. Therefore the replacement reaches the same intended order: real begin → checked same-clock read → real authority validation → deliberately unequal returned context → exact mismatch → exception rollback, with no profile metadata SQL. The owner label differences between fixtures are irrelevant because projection must never be reached; no compensating seed is introduced.

Only the test-local `identity_base` parameter is added. `_canonical_await` tracks one exercise and settles its real originals after completion; it is not nested inside the fixture's completed setup worker. The exercise returns `None`, not a Row, UoW or native handle. Accepted fixture custody remains the only factory/engine/file closer, and current-owner/family guards are neither replaced nor bypassed.

## Application and verification boundary

Apply only this decorated singleton replacement; the proposal requires every other definition/import/inter-definition byte to remain unchanged apart from separately inspected formatting. It does not remove the still-used legacy runtime or migrate a full-builder expression.

ROOT must run the exact selected singleton and inspect the terminal fixture result: actual SQLAlchemy begin/rollback timing and one-rollback behavior remain runtime obligations. A source review cannot establish them. Any later regression count must exclude overlapping preliminary results and preserve the two non-native checks in the existing metadata selection classification. No whole-module legacy run is authorized by this review.

Reviewer performed read-only source/artifact inspection and this Markdown write only. No Python/import/test/static/native execution, Python edit, Git/network operation or cleanup was performed. No search/Gate B/home or broader completion claim follows.
