# Overview HTTP — installed-provenance feasibility review

## Bounded conclusion

**The original twelve HTTP cases have a source-supported normal-auth/read/preparation route under the unchanged full production composition, without family qualification or an alternate authority. They do not, however, exercise the installed closed-enrollment scope verifier.** Merely constructing the production `installed_intact` authority is not a positive installed-scope proof.

**Genuine issued dispatch plus the unchanged synthetic HTTP owner/passkey seed does not satisfy a future closed-enrollment check.** The seed inserts the credential directly and leaves the installation ownership row eligible; it produces neither the matching `closed_enrolled` SQL transition nor an enrolled filesystem fence. This is a concrete evidence/setup distinction, not permission to weaken checks or relabel provenance.

No code, new phase, account binding, seed change, authority injection, lifecycle change or runtime is approved by this review. The separate full-runtime lease/privacy/custody design remains necessary and is not reviewed or superseded here.

## Actual authority call paths

| Original operation | Actual checks/producers | Installed closed-scope verification? |
| --- | --- | --- |
| `ProductionContainer.build` | Exact application/release-layout comparisons; creates exact `ClosedEnrollmentAuthority(..., execution_provenance="installed_intact")`; identity/action builders bind the real installation mutation scope to the same factory. | **No.** Authority construction checks exact types/provenance; scope construction checks factory binding. Neither calls the lease scope verifier. |
| Login options and signed login verification | Real current-owner SQL, recovery epoch, credential/challenge bindings, real WebAuthn assertion and sign-count validation; real session/token/nonce/session-authority writes and commits. | **No.** The original `build_production_owner_auth_ports` supplies neither optional lockout login recorder nor qualifier. Normal login uses the real raw factory path. |
| Signed GET, DPoP and post-reader revalidation | Real token/session/proof signature, nonce and session-authority checks; current principal/credential/current-owner SQL. Normal proof rejects matched lockout authority that would require qualification. | **No.** `verify_once` takes the non-qualifier path for this actual constructor. No fabricated qualifier success is needed on the original empty lockout-history seed. |
| Overview reader | Same-factory original; two delegated `require_current_in_uow` calls; actual bounded selector and signed consent assessment; explicit rollback and publication-time checks. | **No.** These are normal current-owner/session and consent-read checks, not `closed_owner_identity_projection_in_tx`. |
| Actual profile-delete preparation | `build_owner_profile_mutation_runtime` creates **AtomicMutationScope**, real household owner-passkey authority, profile mapper, source receipt and staged approval request/prepared record. `prepare` commits on that atomic original. | **No.** The real action-mutation coordinator is supplied but not executed by `prepare`; its installation-owned scope is not opened by this call. |
| External=True branch | Real bound passkey options/assertion, real grant; direct same-original `consume_in_uow`, actual claim authority, prepared external-pending transition and commit. | **No.** The original test does not call action execution, post-commit dispatch or a family writer. Claim authority validates proposal/binding/current consumed grant/assurance/time, not installed enrollment closure. |
| Signed consent/profile/corruption/session-revocation fixtures | Actual signed receipt and original direct SQL inputs through the proposed owned routes; existing consent helper writes a signed receipt, not `ConsentService.grant`. | **No.** Do not confuse this data setup with a family authorization producer. |

The decisive source locations are `owner_passkeys.py:303–315,428–445,595–617,629–833,1534–1551`, `owner_mutations.py:183–200`, `api/mutations.py:256–354`, `services/actions/claims.py:226–267`, and `owner_overview_views.py:117–206`. The actual HTTP final-two-case body calls prepare and direct grant/claim transitions exactly as above.

The production action-memory runtime does retain the real `InstallationOwnedMutationScope` for future action execution (`action_memory.py:746–799`), and identity family writers retain the real guard. Leaving those real collaborators composed does not mean the selected original operations invoke them. Even opening an installation-owned scope acquires/binds custody; it is **not authorization on entry**. Signed installed records and owner projection are checked only when the actual lease's `require_current_scope_in_uow` / `require_scope_in_uow` is invoked.

## What the genuine issued producer establishes

The existing `issued_install` fixture uses its test-kit external authority and verified preflight, the actual consumption/prepare functions and actual dispatch. Its existing test-boundary signer produces the real signed intent/ready bytes. `_prepare` itself calls `installed_ownership_context`, checks preflight target/approval/policy/public-key identity, then binds intent to real UID and the exact test home's path hash/device/inode. Dispatch initializes that exact database and signed ready record through the genuine producer.

Consequently the existing fixture can supply the **account/test-signer/intent/ready** inputs for unchanged cryptographic/context checks, provided its bindings remain alive and the exact issued layout is used. This follows from the genuine signed-producing code path under explicit synthetic issuer inputs; it is not new execution evidence, attended owner presence, real installed Keychain provenance or home deployment approval.

The existing fixture patches the deploy ownership module's account/installed-authority/approval producers. It does not patch the production container's independently imported `owner_home`. The original unrelated `privacy-enabled` application root still fails production's exact layout comparisons. A reviewed test account/application-path binding to the issued layout is therefore necessary for construction; no path fallback or alternate authority follows from this review.

## Exact missing closed-enrollment producer

`ClosedEnrollmentAuthority` construction only checks types and the allowed provenance literal. Both provenance values use the same actual record/SQL validation path; there is no `offline_fixture` bypass of these checks.

The lease scope verifier requires, in order:

1. The exact live bound original and held positive lease.
2. `installed_ownership_context` for matching UID/home/database and actual supplied installed signing authority.
3. Canonical, correctly signed intent and ready records, exact intent binding and ready linkage.
4. An existing filesystem fence whose reason is **`enrolled`**.
5. Same-database SQL ownership state **`closed_enrolled`**, exact intent bytes/digest, matching fence closure ID, household and owner IDs.
6. One active, nonrevoked owner projection with valid positive owner/profile/subject generations.

The HTTP seed at `test_production_owner_passkeys.py:260–338` supplies household, active owner/profile/authority generation 1, current-owner generation 1, recovery epoch 1, and actual test EC public credential/user handle. Together with the original RP/origin/label updates and a compatible existing clock, these are the fields required by the **normal HTTP** checks. The private key then signs genuine login/step-up assertions; no synthetic AuthContext is needed.

But that seed's literal `INSERT INTO webauthn_credentials` bypasses `_insert_webauthn_credential` (`owner_auth_repositories.py:397–445`). The repository producer, unlike the seed, performs the real `close_ownership_in_tx(state="closed_enrolled", closure_id=credential.id, household_id, subject_id)` transition. Issued genesis is initially `eligible`, with no closure identity. The original seed never changes this row or publishes the enrolled fence.

Calling `InstallationOwnershipReconciler.reconcile` afterward is **not** a valid repair: with eligible SQL plus existing owner history, `require_exact_genesis_in_tx` rejects positive eligibility; the real reconciler fences **`inconsistent`**, not enrolled (`ownership_reconciliation.py:120–160`). Production construction merely stores that reconcile callback in startup recovery (`container.py:3039`); the original fixture never starts production. Do not add startup or reconciliation and assume it validates this seed unchanged.

If a future design requires a genuine positive installed-scope witness, it needs a separately reviewed same-owner setup through the existing real credential/enrollment transition and actual reconciliation/fence projection. That cannot be represented as the unchanged raw seed, supplied by direct closure SQL/fake fence, or inferred from these twelve HTTP cases. No such setup is proposed or authorized here.

## Decision and claim boundary

For preserving the **original unstarted full-container HTTP obligations**, no inherent need to alter authority policy, inject offline authority or manufacture family qualification was found. The present authority concern is a bounded composition/evidence limitation: exact layout binding and lifetime still need the separate design, and HTTP success would prove only the real normal-auth/read/preparation chain actually traversed.

If the desired claim instead includes startup reconciliation, positive `installed_intact` enrolled scope, recovery replacement, qualified family access or attended/home installation, the unchanged seed is insufficient. A genuine producer-backed extension must be explicitly designed first. Weakening signed-record/fence/owner checks, switching provenance to evade mismatch, substituting authority, or treating synthetic issuance as attended production evidence is a **major authority-policy change**, not test composition. Nothing in this source review approves it.

## Pinned evidence and method

Fresh read-only hashes `70432f`:

- Prerequisites: `9d57b4e1966ff455892959d54ab9e4ce56ca63d0739c7bb3b10da114dd04511b`.
- Scope: `6906bff57a94dd0056c68586894bc78fcc96c833c5df37eba530770fc7a803e5`.
- Installed ownership: `4c2da77602c84f99d1f03b304cc6d780628c18ddfdfe3531ab83ccfc100d3817`.
- Issued producer: `7a4cdbe37c04442d8d2ff7e05c290a9d5198b9c895a8f9e97aab65c71c71756a`.
- Original HTTP module: `fdb0b7cf6b1521c01068bb04607f51c84826131f47a7f584dc09e61a575ac622`.
- Original passkey seed: `0a6d6f3372dea539c67ca03a3fd283da043c621be6357de152f4edec7db388c3`.
- Production container: `820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752`.
- Owner mutation composition: `d6fd3a10065a8117e3f495a7cff6daa7c366cb3df41211527de3b745ed66144c`.
- Owner-passkey service: `e57458a4b8a5a9b4082786997c4a279e0fff1873710eb53029d140c37d58f78c`.
- Closed-owner SQL projection: `ef007893161e07af4101aeca00a0fd61a9ff84bb0d74b04657d2d08a52818610`.
- Actual reconciliation: `3296d5614e1c4bad48a8f5d159aaf028075f6cba9a4ef1952c05d20eabb8779c`.

This is source feasibility only. No Python/import/static/test/native/lease/installed-state/network operation, source edit or cleanup was performed. No HTTP execution or installed-scope success is claimed.
