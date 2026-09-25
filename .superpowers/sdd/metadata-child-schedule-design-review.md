# Metadata child schedule: independent design and concrete proposal review

**Design feasibility: accept. Concrete proposal spec/quality: accept; no actionable source defect found.** This is source review only, not runtime acceptance or authorization to rewrite genuine recovery evidence.

Read the complete next-frontier inventory, original target/helper, accepted metadata-session/profile pattern, genuine qualification helper and entire published replacement. Proposal reviewed: `.superpowers/sdd/metadata-child-schedule-proposal.md`, SHA-256 `607a2560bb28707893de9d89bcd2ae70f69851501738a1620a82e5f2d9cd9909`. Original metadata module: `392eafb2b9b4c96588e8b5de117e27c51b3d6a26be4098f57fd82a84822e497e`; reused consent support: `fba3da7c94aabbf59c5cb8b2fdf468e67f9513585333c270af20b9206519b4d2`.

## Reader-session feasibility and isolation

The design does not manufacture a second passkey ceremony. It creates explicit synthetic persisted session fixture data for an actual current owner and replacement credential, then delegates every read to the real production authority. This preserves the original runtime's synthetic-session evidence boundary.

- `qualified_family` returns the genuinely verified principal and qualification receipt. It asserts the principal's session ID equals the receipt's `login_admin_session_id`; its authority is the real `case.make_owner_login(qualify=True)` result. The proposal calls it once before later worker operations.
- The new principal copies owner/household/generation/profile/session-version/access-mode fields and changes only its UUID and three timestamps. A distinct-ID assertion prevents touching the winning session. Owner/profile generation 1 assertions match the accepted current owner and the original child guardian generation.
- `find_active_by_credential_id_hash_in_uow(bytes.fromhex(receipt.replacement_credential_id_sha256), now=now)` is the actual current API. The receipt digest is canonical lowercase hexadecimal. The method rejects missing/revoked/future-created credentials. Exact returned ID, credential version, owner, household, capability, generations, RP and origin are all checked before inserting the authority link. There is no first-active-credential assumption.
- `admin_sessions.insert_in_uow(principal, None)` and explicit `webauthn_session_authorities` insertion use the same owned original and commit together. Actual `ready.auth.require_current_in_uow` immediately validates that persisted principal and its credential link before commit.
- The principal repository joins actual current owner authority and active owner profile, matches owner generation/profile version, checks revoked state and authenticated/idle/absolute time bounds, and requires exact persisted-principal equality. The passkey authority additionally checks credential version, owner identity/generations, active capability, RP/origin and authority creation time. This is real validation, not a synthetic allow result.

No hidden credential expiry mismatch was found: the current credential/session-authority path has no credential age/expiry deadline. Its eligibility remains revocation/version/identity based. The actual principal expiry is refreshed coherently in both the synthetic context and its persisted row. `SqlOwnerMetadataReader` validates these same principal timestamps against its actual clock on every read.

At the year-forward step, only the synthetic session's three time fields change, using `WHERE id=?` and an asserted rowcount of one. The genuine qualification session's authenticated/idle/absolute/revoked tuple is read before setup and compared again at the end; no statement in the proposed code updates that genuine ID, credential or qualification record. The broader fixture's other sessions are untouched. The synthetic session remains openly synthetic; this timestamp update must not be described as successful login issuance.

The family guard remains the real enrollment writer guard. Both approvals happen before the year jump. The historical reader path calls actual owner-session authority but does not demand a new recovery qualification ceremony or use the winning session's freshness. Qualification's current-reader logic verifies immutable committed evidence and disallows time regression; the proposal neither mutates that evidence nor relies on qualifying a new write after a year.

## Original behavior and exact data retained

All eight original assertion statements' predicates are retained (the database assertion moves its same scalar SELECT into a canonical callback). The distinct reminders, first snapshot reread, second current subject reminder, both historical post-deadline snapshots, actual first-template expiry, unchanged approved state/closed time, suppressed first schedule fields and unchanged second snapshot all remain.

The unchanged accepted `consent_support._profile(rt, "k2")` supplies the exact original `Asha 花 é 🌻` label under real version-1 encryption, guardian generation 1, active/authority/version 1, absent traits/reminder/revocation and empty current receipt IDs. Its timestamp anchor becomes the same post-qualification case clock used throughout the new setup; no original child field is silently replaced by the enrollment helper's different label or policy.

The FACE receipt retains its original HMAC field order, guardian/actor identities, `phase1-v1`, `phase1-disclosure-v1`, granted flag and thirty-day relative expiry. It is appended by the real repository with the original `expected_latest_receipt_id=None`, `auth=object()` and explicit commit. This remains synthetic fixture input with genuine cryptographic signing, not a consent ceremony claim.

Both actual enrollment requests retain the original helper/parameter commitment and explicitly synthetic direct-service AuthContext. Genuine family qualification comes from the separate qualification prefix. Actual capture, calibration, preallocated template write and completion stay inside the existing enrollment mutation scope with their original commits. Current service and repository signatures match all supplied arguments.

The exact real codec, `RecordCipher(b"f" * 32, root_key_id="synthetic-face")`, `bytearray(b"synthetic-template")`, preallocated IDs, household/subject/consent linkage and `synthetic-0` / `synthetic-1` model versions remain. Final expiry uses actual `expire_template(first_template_id, now)` with commit; it is not a seeded revoked row or fabricated metadata view.

The accepted clock is `tuntun_testing.fake_clock.FakeClock`, whose actual `advance(float | timedelta)` supports both proposed advances. It is not the unrelated keyword-only clock from `tests.identity_support`. Two one-minute advances and the target `second.biometric_hard_expires_at + one second` preserve the original timing relationships without replacing or rewinding the clock. Reader session idle/absolute offsets remain fifteen minutes/eight hours.

## Custody, imports and quality

The existing consent profile helper owns a canonical worker, and the proposal correctly invokes it before defining/running the subsequent single exercise; it is not accidentally nested. Qualification also precedes the exercise. All remaining SQL/reader/writer work runs inside the one tracked exercise, with same-factory owned originals or the genuine existing service scope. Explicit callbacks return None, integer rowcount, scalar or a materialized tuple; the qualification-session Row is converted to a tuple inside the synchronous callback.

The metadata reader constructor adds neither a facade registration nor an original; construction after qualification is valid. It uses exact accepted factory/clock/keys and the existing actual authority. No new engine/factory/native owner, raw engine call, local closer, shared fixture edit or worker-policy change appears. Fixture cleanup remains sole owner.

The complete replacement has all dependencies: module-level `UUID`, `Any`, `pytest`, `timedelta`, `OwnerRequestContext`, `task1_test_identity_keys`, `consent_support` and `_canonical_await` already exist; required additional imports are function-local. Existing module-wide asyncio marking and support-plugin registration cover the single indirect reservation-input test. Reusing the accepted profile helper avoids copied child SQL, while keeping the novel session setup local makes its provenance and isolation visible.

## Runtime boundary

Only one existing definition/case is proposed. ROOT must still demonstrate successful real writer/reader traversal, terminal cleanup and untouched neighboring spans under the accepted supervised selector. No native timing/pass, applied-source equivalence, installed/attended provenance, fresh action grant or whole-goal result is claimed. This review ran no Python/import/test/static/native code and made no Python/shared-source or Git changes; only this Markdown review was written.
