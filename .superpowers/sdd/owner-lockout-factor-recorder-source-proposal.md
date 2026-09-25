# Owner-lockout real factor recorder: bounded source proposal

Source assessment, 2026-09-24. This proposes the already-adopted Task 4 recorder integration. It is not runtime qualification, a public recovery endpoint, or completion of owner lockout or the project. No Python imports, execution, Python edits, Git operation, installed database access, native authentication, network, listener, VPN, robot, or cleanup operation was performed for this proposal. ROOT owns implementation and execution.

Read with `owner-lockout-retirement-design.md`, `owner-lockout-retirement-task-seams.md`, and `owner-lockout-task4-current-boundary.md` in this directory. The brainstorming skill informed the comparison and design self-review; existing approval for minor internal design applies. The unresolved owner HTTP/Edge per-listener and installed composition choice remains unresolved.

## Current source and exact target

Paths below abbreviate `apps/core/src/tuntun_core/` as `core/`.

- `core/services/auth/recovery.py:103` is the genuine producer. It preflights the PIN grant in a rolled-back UoW, verifies the actual code through bounded KDF outside SQL, verifies signed presence outside SQL, and then consumes PIN/presence/code and inserts one recovery challenge/grant plus two recovery audit events in one writer.
- `core/services/auth/owner_lockout_records.py:237` already defines `OwnerLockoutFactorEvidenceV1`. `OwnerLockoutRun.phase_shape` requires `candidate_verified`, revision 2, to become `factors_consumed`, revision 3. There is no `factors_verified` source symbol or state. Use the actual existing state, not an additional transition.
- `core/adapters/sqlcipher/owner_lockout_repositories.py:948` loads exact durable factor rows and audit events. Its existing `OwnerLockoutFactorVerifier` authenticates those stored relationships and signatures; it does not run a PIN or recovery-code KDF. Reuse that reader. Do not introduce another human-factor verifier.
- `tests/owner_lockout_support.py:2330` obtains real PIN and presence and calls real recovery, then separately constructs factor evidence, reseals the run, and performs fixture SQL. That separate writer is precisely the missing production integration. The fixture's earlier reservation/candidate construction is still fixture evidence, not a real reservation/attestation producer.
- `core/deploy/owner_lockout_scope.py` and `core/services/auth/owner_lockout.py` establish the existing closed-enrollment lease and exact-original terminal protocol. A recorder repository cannot replace that protocol with a short filesystem lease acquired inside its already-active SQL writer.

## Choice and bounded API

Recommended: keep the existing producer and add a run-specific recorder to its existing writer. A second recovery service would duplicate factor and audit semantics; a post-commit recorder would leave a consumed code/grant without its run evidence. Neither is needed.

Keep ordinary `RecoveryService` construction and calls working. Add an optional constructor dependency `owner_lockout_authority: ClosedEnrollmentAuthority | None = None`, and a keyword-only `owner_lockout_run_id: UUID | None = None` to `consume`. The dependency is the existing port, not a deploy adapter imported into the service. If supplied, require its exact factory identity at construction, along with `authentication.require_uow_factory(factory)`. Add the equivalent small factory-identity assertion to `LocalPresenceService` for this composed path; do not open a UoW merely to test its identity.

For the dedicated action `credential.owner_lockout.replace`, require a nonzero exact UUID run ID and the configured authority. A supplied run ID with another action, absent recorder facade, or absent authority denies before factor verification/consumption. Do not allow omission of the run ID to fall through to ordinary recovery and issue an unrecorded dedicated grant. Ordinary bindings retain their existing behavior.

The narrow repository port additions are:

```text
require_factor_target_in_uow(run_id, binding, *, now) -> OwnerLockoutRun

record_factors_in_uow(
    run,
    *, pin_grant_id, presence_receipt_id, recovery_grant_id,
    code_consumed_audit_event_id, grant_issued_audit_event_id,
    consumed_at, now,
) -> OwnerLockoutRun
```

Use `UUID`, `ActionBinding`, and `datetime` types, with exact UUID/aware-time checks consistent with existing records. `run` is the authenticated object returned by this bound repository in the same original UoW. The IDs supplied to the recorder are obtained by `RecoveryService` from its actual successful operations and its own actual audit drafts. They are not an API DTO, a caller-supplied evidence record, a `verified` boolean, or an authority capability by themselves. The recorder resolves and verifies all other values from the actual SQL rows.

The port belongs in `owner_lockout_ports.py`; the implementation belongs in the existing `SqlOwnerLockoutRepository` bound facade. It does not create transactions, commit, acquire filesystem leases, fetch secrets, or call native authentication. `RecoveryService` must not import the SQL adapter: that adapter already imports `_recovery_audit_draft`, so a concrete reverse import would introduce a cycle.

## Timestamp prerequisite, with no record weakening

ROOT is implementing the temporal prerequisite separately. Use exactly these private service seams:

```text
LocalAuthenticationService._consume_in_uow_at(uow, grant_id, binding, *, now)
LocalPresenceService._consume_verified_in_uow_at(uow, receipt, *, now)
```

The ordinary public consumers continue to sample their own clocks and delegate to the corresponding existing logic. Ordinary recovery also preserves its fresh post-presence issuance time, required by `tests/security/test_recovery.py:490`. The private helpers share the existing logic; they do not bypass exact binding, liveness, current subject, or stored-presence checks. Only for the exact `credential.owner_lockout.replace` action, `RecoveryService` samples a common time after actual writer acquisition and current scope/run validation, then uses it for PIN consumption, presence consumption, recovery-code consumption, challenge/grant issuance, and both recovery drafts. This is a transaction's common consumption time, not a frozen global clock or a client-supplied observation time.

The current fixed-clock fixture masks the fact that production formerly sampled distinct times. The existing reader requires exact equality between `factors.consumed_at`, PIN `consumed_at`, presence `consumed_at`, code `revoked_at`, and recovery issuance/verification timestamps. Retain that contract. Do not loosen equality to an arbitrary time interval, rewrite existing durable timestamps, or silently add a permissive default field to V1.

After all awaited producer/recorder operations, immediately before commit, sample a fresh time. Reject clock regression before the common time and expiry of the PIN grant, presence receipt, newly issued recovery grant, run reservation, or candidate. A denial rolls back the whole writer, including all audits and the recorder CAS. A fresh deadline check before an awaited audit/recorder call is insufficient; that call can cross the deadline. `run.updated_at` may be the recorder's later fresh time, while factor `consumed_at` remains the common time. Final validation after CAS may roll that CAS back. No deadline is extended.

A distinct-timestamp evidence revision is possible, but it changes the current strict evidence/readback contract and is unnecessary for this bounded integration. The shared private linearization seam plus actual final freshness checks is the smaller change.

## Closed-enrollment ownership and factor transaction

For the scoped call, acquire one `ClosedEnrollmentAuthority` lease outside all SQL before opening preflight. Hold it through preflight, out-of-writer code KDF/presence verification, the final factor writer, and terminal release. For each UoW allocate the actual factory original, bind it to the lease before `__aenter__`, and retain that exact original until `lease.close_original` has proved its terminal outcome. Preflight must fully roll back and release before binding the final original. Do not use an implicit `async with` that can forget an unresolved original while releasing the filesystem lease.

Implement the scoped ownership wrapper inside `RecoveryService` using the existing committer pattern, while sharing the actual factor-verification and writer logic. Preserve the original exception/cancellation and attach cleanup diagnostics. Require positive `terminal_release_complete`, `transaction_outcome.exit_complete`, and the expected committed/rolled-back state before treating the operation as successful. The existing lease owns quarantine when closure is unresolved; do not implement another shutdown, quarantine, resource registry, or readback lifecycle.

A later ceremony coordinator can own this same lease and call a private in-scope entry into the same producer, provided it binds and closes the exact original with this protocol. It must choose one owner of the lease, not acquire another nested lease. The repository always receives an already-owned, already-entered UoW. No installed/public composition is selected by this internal seam.

Preflight under the lease:

1. Load/authenticate the run, verify its current installation scope using `lease.require_scope_in_uow(original, run.scope)`, and call `require_factor_target_in_uow` at a fresh time.
2. Require current owner/profile/subject generations and the frozen `recovery_generation_before`, exact candidate/binding, original run/candidate deadlines, state `candidate_verified`, revision 2, no factors/replacement/closure, and the exact open recovery challenge. Never promote an ordinary registration challenge.
3. Preserve the genuine PIN preflight and candidate loading, then roll back and positively close this original. Run the existing code KDF and presence signature verification outside SQL. The preflight authorizes no final write.

Final writer under the same lease:

1. Bind and enter a new exact original. Reload/authenticate the run and repeat installed-scope, current-owner, frozen-epoch, exact-binding/challenge, phase, and deadline checks. A stale preflight result cannot authorize this writer.
2. Sample the common factor time after these awaited checks. Consume the actual PIN grant and actual verified presence using the private timestamp seams. Preserve the exact active recovery-candidate comparison already performed by `RecoveryService`, then consume the matching code and insert the ordinary recovery challenge/grant using that same time.
3. Construct the existing code-consumed and grant-issued `AuditDraft` objects as named variables. Append those exact instances. Retain their `event_id` values directly. Do not query for the latest event by action/correlation, regenerate a draft to recover its ID, or rely on an unspecified `AuditPort.append` return type.
4. Call `record_factors_in_uow` with those actual IDs and times. It constructs and authenticates the existing evidence and executes the exact run CAS. All code consumption, presence consumption, PIN consumption, grant insertion, audit rows, and run transition remain in this one UoW.
5. Perform the fresh final deadline/regression check after recorder awaits, commit once, and positively close the original before returning the actual issued `AuthGrant`.

If the commit result is uncertain, preserve the primary and exact-original custody; do not automatically invoke `consume` again or spend another code. Only an eventual readback after original terminal release may discover the recorded `factors_consumed` run. A public replay/status proof mechanism remains part of the separate transport/coordinator work. This recorder need not invent a new proof mode or claim that retries are public-authorized. An already-recorded run must never mint another grant. A later replacement failure preserves the earlier committed factors exactly as the adopted design requires.

## Exact persisted fields and producer provenance

No migration or new evidence model is needed. Populate the existing `OwnerLockoutFactorEvidenceV1` as follows:

| Field | Source in the factor writer |
| --- | --- |
| `schema_version` | Existing literal `tuntun.owner-lockout.factors.v1`. |
| `run_id` | Authenticated target run. |
| `binding_commitment` | Existing authenticator, domain `auth.owner-lockout.binding.v1`, exact `canonical_bytes(run.binding)`. |
| `pin_grant_id` | Actual PIN grant consumed by this `RecoveryService` call. |
| `pin_credential_id` | That grant's exact `authentication_challenges.credential_id`. |
| `pin_credential_version` | Exact current referenced PIN credential row, positive version. |
| `presence_receipt_id` | Actual verified and consumed `LocalPresenceReceipt.receipt_id`. |
| `recovery_code_credential_id` | Newly issued recovery challenge's actual code credential, equal to the producer's matched candidate. |
| `recovery_code_credential_version` | Exact consumed code row version, matching the producer's verified candidate version. |
| `recovery_challenge_id` | Newly issued recovery grant's actual challenge ID. |
| `recovery_grant_id` | Actual `_IssuedRecoveryGrant.grant.grant_id`. |
| `code_consumed_audit_event_id` | The code-consumed draft instance actually appended in this writer. |
| `grant_issued_audit_event_id` | The grant-issued draft instance actually appended in this writer. |
| `consumed_at` | Common trusted factor transaction time; verify exact stored row equality. |
| `recovery_grant_expires_at` | Actual inserted recovery grant expiry, not a renewed deadline. |

Do not store PIN/code text, verifier material, private keys, browser secrets, or raw transport tokens. The frozen recovery epoch, candidate, installation scope and action parameters are already authenticated by the immutable reservation/candidate/binding and run MAC. Duplicating them into factor evidence creates competing sources without adding authority.

The only run-column changes are `recovery_grant_id`, `factor_evidence_json`, `state='factors_consumed'`, `revision=3`, `updated_at`, and the resealed integrity fields. Preserve every reservation/candidate/binding/closure field. Use `run_columns`, `OwnerLockoutRun.model_validate(..., strict=True)`, and `parse_run_columns` to verify the proposed complete row before writing.

## Recorder and consumer invariants

`require_factor_target_in_uow` should use the existing authenticated loader, `require_current_scope_in_uow(committed=False)`, challenge verifier, and strict phase/binding validators. Split a small candidate/challenge validation helper out of the existing factor-dependent method if needed; do not emulate evidence merely to reach it. It must compare the complete supplied binding to the run binding, including session/proposal/turn/idempotency fields, not only action name or a parameter digest.

The recorder must reload and authenticate the stored old row and require exact equality to the supplied pre-consumption run before constructing the new run. After constructing the in-memory `factors_consumed` run, use the existing `_factor_rows`/`require_factors_and_challenge_in_uow` readers to authenticate the actual stored PIN, credential, code, presence, recovery challenge/grant and exact audit rows. This reuses durable evidence verification; it performs no second KDF or native prompt.

Call `require_exact_prior_authority_in_uow` for the proposed run before the CAS. It already authenticates the unchanged frozen snapshot, permits only the six exact run-owned artifacts, and normalizes only the actually consumed code in the preserved-owner commitment. It rejects unrelated authority additions, artifact collisions, modified prior rows, changed PIN/unused-code state, or snapshot enlargement. This check runs after the producer's mutations but before commit, so denial rolls all factor mutations back. It does not retire authority or advance the epoch.

CAS the existing run row using ID, original revision 2, original state `candidate_verified`, original integrity key ID and original integrity MAC, requiring exactly one affected row, matching `record_replacement_in_uow`'s pattern. Seal the complete new row, never mutate only an unsigned JSON member. No factors-to-factors overwrite, append of another code, implicit reopen, or deadline extension is allowed.

The replacement consumer keeps its independent current scope/epoch/deadline checks and exact recovery-grant consumption. It continues to reject retired PIN/recovery grants and already-consumed recovery authority. The new recorder creates no replacement credential, admin session, passkey assurance, normal-login evidence, qualification, provider receipt, or enrollment receipt.

## Finite verification using accepted custody

Extend `tests/owner_lockout_support.py` with ROOT's planned `factor_inputs` early-yield mode immediately before the existing real recovery call. Retain the same `issued_install`, `new_owner_custody`, observed engine/factory, synthetic credentials, genuine producer calls, exact-original ownership and fixture cleanup. Yield real PIN grant, presence receipt, code identifier/text, immutable run and binding. Use the registered bound facade and synthetic closed-enrollment authority. Change the normal fixture to call the composed recorder path and remove its separate factor-evidence SQL writer; keeping it as a hidden repair would conceal a missing production record.

Use `owner_original`, `_tracked_worker`/`_settle_worker`, `require_owner_originals_released`, and observer admission from `tests/fixtures/owner_lockout_custody.py`. Do not open ad hoc connections/engines, use sleeps as race evidence, replace native SQL with mocks, release a fixture resource while a retained original is unresolved, or delete paths to hide resource failures.

The bounded new cases are:

1. **Real success and advancing time.** Start with `candidate_verified`/2; real PIN/code/presence succeeds; actual code/presence/PIN and both audit IDs are exact; run becomes `factors_consumed`/3 in the same original commit. Advancing-clock proof confirms the common-time equality and later `updated_at` without a frozen global clock. Existing replacement reader accepts it.
2. **Scope/binding/phase rejection.** Parameterize wrong run, different complete binding, stale epoch, expired candidate, absent authority, and already-recorded run. Assert no factor effects or second grant/run transition. Strict corrupt MAC/scope cases may reuse established reader coverage rather than expand an unrelated matrix.
3. **Writer race.** Pause the real out-of-writer recovery KDF or presence verification. Have a real ordinary authority producer add/change an owner row, release the barrier, and verify the unchanged frozen retirement set denies with no recorder or grant commit. The held closed-enrollment lease already serializes a correctly composed competing replacement; do not deadlock a test by synchronously acquiring that same filesystem lease on its event loop. Exercise stale recovery epoch as an existing stale-run case before lease acquisition, and independently assert the final-writer epoch guard is called against the reloaded run. No snapshot can be refreshed silently.
4. **Late deadline.** Advance the clock across the earliest PIN/presence/run/candidate deadline from an awaited audit or recorder seam. Assert rollback of code/PIN/presence, recovery challenge/grant, both audit events and run transition. One representative deadline with parameterized deadline owner is sufficient.
5. **Audit and CAS failure.** Fail second recovery audit append; separately fail exact run CAS after audits. Observe every targeted table only after positive original rollback. No consumed factor without a run, no run without its actual audit rows.
6. **Evidence mismatch.** Call the internal recorder with a different genuine grant/audit ID or presence ID from the same scope and demonstrate its existing durable readers reject it before CAS. Include exact timestamp mismatch to preserve V1 checks; do not fabricate a second verifier.
7. **Repeated/competing producer.** Two genuine attempts for one run produce at most one factors transition and one recovery grant. A retry cannot spend another code or replace the evidence; committed factor state remains intact after final replacement rollback.
8. **Terminal custody.** Cancellation/failure at the factor CAS or commit boundary retains the actual original and lease until terminal; observers wait for release; exhausted close preserves primary/quarantine and opens no observer/readback. Reuse existing finite native-terminal machinery, not a second cleanup harness.

Retain ordinary `test_recovery.py` and `test_owner_recovery_runtime.py` compatibility coverage, then the affected lockout transaction/record tests. ROOT should run the smallest affected finite set first and only broaden for concrete failures. Existing synthetic installation provenance stays `offline_fixture`; passing these cases does not establish installed/public recovery, real attestation staging, normal-login/DPoP qualification, family gates, or retired-approval UI.

## Implementation boundary and self-review

Expected source changes: `recovery.py` (scoped lifecycle, genuine draft IDs, same-writer recorder), `owner_lockout_ports.py` (two narrow methods), `owner_lockout_repositories.py` (target validation and authenticated factor CAS), a factory-identity assertion in `local_presence.py` if needed, and accepted fixture/focused tests. The temporal private helper prerequisite is being handled separately by ROOT. `owner_lockout_records.py` needs no evidence fields or state change; a small reusable pending-factor deadline helper is acceptable if it avoids duplicated strict rules. Existing migration history is untouched.

No complete user-facing ceremony is claimed: real reservation/options and attestation staging, separate transport/proof/nonce/replay, normal-login evidence, first actual DPoP qualification, family qualification checks, approval UI and onboarding receipt remain the separately tracked integrations. External HTTP/Edge and installed composition still require their specific unresolved decision.

Self-review: one actual factor verifier; one final factor writer; exact event IDs; frozen run/binding/epoch and retirement set; truthful common timestamp with final freshness; unchanged strict evidence; exact-original ownership through terminal; no nested lease; no schema fork; no hidden fixture repair; no public exposure or project-completion claim.
