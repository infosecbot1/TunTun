# Owner-lockout candidate ROOT verification — 2026-09-24

## Outcome

Genuine internal replacement-passkey attestation, distinct signed candidate intent and atomic candidate staging are implemented. **15 unique new native cases**, **9 inherited native controls**, and **225 affected unit/security/contract checks** passed across bounded groups. The 225 include 22 new candidate-proof unit cases.

One new native case proves the connected internal path: actual reservation → actual WebAuthn candidate verification → actual PIN/presence/recovery recorder → actual finish/retirement/replacement, with authenticated SQL readback. This is not installed/native-authenticator, public recovery transport, normal replacement-login, first-DPoP, family-access or home-play evidence. Phase1 and the full project goal remain incomplete.

Worktree: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`, existing linked branch `feat/live-cloud-production-composition`. Previous goal turn was verified reservation progress; this turn advances the authoritative implementation and connected evidence. ROOT alone edited Python and ran tools; agents independently reviewed source/evidence.

## Implemented contract

- `owner_lockout_candidate_proof.py` verifies actual P-256 request intent under its distinct candidate domain. Exact canonical payload binds run, existing opaque reservation HMAC commitment, recovery key digest, domain-separated digest of the entire validated actual attestation DTO, and bounded issued time. Finish payload/domain cannot substitute. The proof is neither WebAuthn validation nor factor/session authority.
- `OwnerLockoutCandidateService` freezes a validated DTO before allocation. An actual closed lease retains one bound preflight original through positive rollback/release before genuine WebAuthn verification outside SQL. Candidate metadata comes only from the real verifier, with required UV and stored RP/origin/handle/challenge.
- A second original under the same lease rereads and compares the complete run and canonical challenge, current stored scope/epoch and request proof. The replacement binding preserves all prepare IDs and changes only action name/parameter commitment.
- `stage_candidate_in_uow` independently strict-parses/authenticates old and new phases, checks canonical credential collisions and frozen prior authority excluding only the authenticated run challenge, then CASes reserved/1 to candidate_verified/2 using the old integrity seal. It writes only seven run columns and authenticates actual SQL readback.
- Candidate verified time is the final-writer observation; expiry remains exactly the original reservation deadline. Retained entry/read/verification/writer times, candidate/update time and final fresh proof/deadline checks prohibit clock regression or extension after awaited staging.
- Exact same-DTO pending replay uses the stored private attestation commitment and fresh signed intent, returns unchanged evidence from one rollback reader, and cannot reverify/regenerate/restage. Changed DTO denies even with a valid new signature.
- Cancellation/errors preserve original custody and primary identity. A lost actual commit reply propagates without automatic observer/retry; explicit authenticated retry reads the durable candidate without a new stage.
- No schema, record version, ordinary finish-proof behavior, credential authority, factor authority, session, recovery epoch or retirement is issued by staging. Those remain the responsibility of actual existing downstream producers.

## Authoritative execution evidence

Full commands/terminal outputs are saved as `candidate_*-launch.json` and `candidate_*-result.json` beside this report.

| Check | Terminal output | Result |
| --- | --- | --- |
| Proof absent-surface RED | 64e9ee | Expected test-body missing-module failure |
| New proof22 + inherited finish-proof53 | 651175 | 75 passed, overlapping final225 |
| Native absent-service RED | 778271 | Expected test-body missing-module failure; genuine reservation/fixture setup and cleanup |
| Genuine stage, exact replay, wrong WebAuthn challenge | 336b23 | 3 passed,15.60s |
| Actual resealed challenge/prior-credential/epoch changes after crypto | ecfb93 | 3 passed,15.24s |
| Initial collision + independently expired proof group | 2943cd | Collision test fixture AttributeError; proof-expiry case passed |
| Corrected actual canonical credential collision | 893bcc | 1 passed,5.91s |
| Changed-DTO replay and invalid request signature | 1fd6ff | 2 passed,11.00s |
| Post-stage expiry/regression and actual task cancellation | 65fe98 | 3 passed,16.54s |
| Actual commit with lost reply + explicit unchanged retry | 9eb700 | 1 passed,6.00s |
| Real reservation→candidate→factors→finish connection | 489607 | 1 passed,8.90s |
| Inherited reservation3 + factor-recorder3 | 601fb4 | 6 passed,34.28s |
| Inherited finish/consumption/history controls | 4f2b1e | 3 passed,23.65s |
| Affected unit/security/dependency checks | 34171a | 225 passed,5.09s |
| Final strict mypy | 254c7a | 4 production files clean |
| Final Ruff | 437ebe | 10 files clean |
| Final format | c75a9f | 10 files already formatted |
| Collection | 9e2ca2 | 37 cases:22 new unit +15 new native |
| Diff check | 2331eb | Clean |
| SHA-256 source pins | a857eb | 10 exact file hashes recorded |

Native count: initial3 + writer5 (state3,collision1,proof-expiry1) + boundaries6 (request2,clock2,cancel1,lost-reply1) + connected1 =15. Inherited native controls are9, separately counted. The earlier75-proof run and225 final checks overlap; do not add them. The failed combined group2943cd contributes only its passing proof-expiry case; corrected collision is counted once.

The225 selection includes the new candidate-proof module and prior local-presence/local-console, lockout records/links/finish-proof, real WebAuthn security and dependency-direction modules. No broad historical native or installed suite was run. There is no single full-suite green claim.

All runtime groups used the existing venv,180-second process-group bound,512MiB prelaunch disk guard,max2 concurrent groups,unique `/private/tmp` scratch,no bytecode/pytest cache and accepted synthetic SQLCipher custody. All ROOT handles are terminal, including mypy72738 and collection28735. No manual release, cleanup, quarantines clearing or replacement native engine/factory was used.

Native groups/collection emitted the existing LangChain pending-deprecation and already-imported pytest fixture rewrite warnings. Units emitted the LangChain warning; mypy emitted an unused `LocalAuthentication` config-section note. Passing terminal native groups have no setup/teardown/custody/timeout failures.

## Corrections and source lineage

- Both64e9ee and778271 are absent-surface REDs, not preexisting behavioral defects. The unit/module and native service were intentionally missing when assertions reached their test bodies.
- The collision test in2943cd incorrectly treated `case.old_canonical` as a credential. Source tracing showed it is `OldCanonicalChallenges`, a prior-login bundle. The test now reads the actual credential bytes by `case.old_id` through the accepted rollback observer and supplies those bytes to genuine attestation. 893bcc confirms the intended production collision denial. No production change or weakened assertion was needed.
- Intermediate Ruff9c4787 found two long SQL string literals in the writer test. Only line wrapping changed; final437ebe/c75a9f pass. All production bytes were already formatted before native checks. The two final test-literal wraps were not a behavioral rerun of the entire matrix.
- The fixture gains only the synthetic recovery signing key and a same-factory precomposed committer on its existing pre-seeding `reservation_inputs` branch. The latter was added after earlier component groups and exercised by the connected case; it allocates no original itself. The old default finish fixture is preserved, including its synthetic reservation/candidate setup.
- Exact final source pins are in `candidate-final-pins.json` and supersede overlapping reservation pins. Plan appendices are reviewed input; actual pinned Python is authoritative.

## Connected evidence and remaining boundary

The new connected test starts with no recovery run/snapshot/receipt, calls the real reservation producer and genuine WebAuthn verifier, and consumes the actual candidate-produced binding through existing PIN, controlled console-presence, recovery and finish services. It checks actual original allocation/outcome before observers, authenticated factor/commit-effects readers, retained PIN/recovery rows, real new canonical credential material, retirement receipt and epoch advancement. Login/qualification evidence remains absent as expected.

Software-generated UV `none` attestation and controlled console observation are synthetic fixture inputs. They prove the internal software integration, not physical authenticator/native console or installed robot readiness. This closes the former internal candidate/connection gap; it does not make ordinary login/recovery services generally absent or replace their independent tests.

Independent reviewers found no blockers in the complete draft or applied production, accepted the final writer and custody oracles, and reconciled15+9+225 plus failed predecessors. Their final read-only check of this report and the updated boundary found no contradictions. Post-document diff4bed55 is clean; recheck19b4b9 exactly matches all10 pins, saved in `candidate-final-doc-checks.json`. The verification workflow retained exact failures and prevented promoting this finite component result to whole-project completion.

NEXT: actual replacement-login evidence and fresh normal-session proof key; actual first-DPoP qualification atomically with nonce/replay rotation; current-scope qualification in both family writers; dedicated recovery transport/API/CLI/client/UI, truthful retired approvals and real onboarding receipts. Separate installed owner HTTP/Edge composition and installed commissioning/homeplay remain open. No generic prior approval is interpreted as resolving that specific installed decision.

No Git writes, dependency install, network/listener change, installed DB/credential mutation, native auth, VPN or robot operation occurred. Prior unrelated native-cleanup/intermittent byte-capacity caveats remain. Disk220d50:about20GiB free. Full goal stays ACTIVE.
