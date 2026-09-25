# First ordinary DPoP qualification — ROOT verification

2026-09-24. Worktree: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

## Outcome

The first genuine ordinary signed request now completes recovery qualification in its actual nonce/replay transaction. **12 new native integration cases, 14 inherited native controls, and 335 unit/security/contract checks passed** across bounded groups. The 335 include 16 new freshness cases; the earlier 24-case helper/security run overlaps and is not added.

This verifies an internal component, not Phase 1, public recovery, installed/native authentication, or home play. The full goal remains ACTIVE. The user's disk cleanup allowed work to continue; the latest check showed about 15 GiB available.

## Implemented boundary

- Optional, exact-type and exact-factory `OwnerLockoutQualificationService` is called by the actual `verify_once` writer. It borrows the same original and never allocates, commits, retries or opens an observer.
- The auth owner binds the original before entry and retains the closed installation lease through commit, positive terminal close and outcome inspection. Cancellation and lost replies preserve the primary exception.
- Actual signature verification, token/key/nonce binding, JTI insertion, nonce CAS, current principal and credential checks remain on the normal path. The returned next nonce is the one whose hash is read from actual SQL.
- When no qualifier is configured, fixed raw lookups detect any actual replacement-credential or login-evidence match before proof mutations. Matches deny, including corrupt/nonterminal history; only zero matches preserve ordinary behavior. SQL failures propagate.
- Configured matching authenticates the actual run/login evidence, current installation/owner/recovery scope, retirement/replacement history, canonical credential, current session/authority/proof and just-written replay/nonce projections. Missing pending evidence and orphan evidence deny.
- A shared helper preserves the ordinary integer-second ±120-second iat rule. The owner retains verified_at → observed → final → terminal, rejects regression and rechecks freshness/session expiry after awaits. Audit/receipt/run timestamps remain the original verified_at.
- The consumed login challenge is authenticated at its actual login time and compared against every actual consumed SQL column. Its later expiry does not invalidate a still-live normal session.
- Real audit append precedes immutable qualification INSERT and old-HMAC/state/revision CAS4→5 in that same writer. The receipt stores the draft event UUID, not the ledger receipt UUID. The exact existing 13-column sealed projection is preserved; no migration changed.
- Every terminal durable run read authenticates the actual linked audit row against the expected canonical event, public hash and chain HMAC. The pure receipt parser remains pure.
- A later genuine login/proof returns the original immutable receipt without a second event or pending evidence. The old winning session need not remain live. Every current proof still requires its own live authority and cannot reuse a consumed nonce.
- Separate recovery/session key hashes remain distinct fields; tests use fresh keys, but no new equality or inequality policy was introduced. No raw token, signature or private key is persisted in qualification/audit evidence.

## Terminal evidence

Full commands/results are adjacent `dpop_*-launch/result.json` artifacts. Intermediate entries with session IDs are not terminal evidence.

| Check | Terminal chunk | Result |
| --- | --- | --- |
| Freshness absent-helper RED | 3ab626 | Expected missing helper failures |
| New freshness16 + existing proof8 | 1638c7 | 24 passed; overlaps335 |
| Initial strict typing | 2afa10 | Lost caller type narrowing, corrected |
| Restored caller type guard | f8abc6 | Strict mypy clean, one file |
| Native missing-component RED | 5cf296 | Genuine replacement/login reached missing module in test body |
| Genuine qualification positives | 6a0f78 | 3 passed,41.22s |
| Disabled/missing-evidence/expiry/cancellation | 16365d | 4 passed,40.71s |
| Audit substitution + initial lost-reply oracle | 0a4ea0 | Audit case passed; lost-reply test oracle failed after positive close |
| Corrected lost real commit reply + later expired-session history | 14b440 | 1 passed,19.66s |
| Retained-clock regression + disabled/enabled unmatched | fbf3e9 | 3 passed,26.64s |
| Existing recovery-login regression files | ab4d17 | 12 passed,105.41s |
| Existing missing-qualification/retired-proof controls | bae526 | 2 passed,20.82s |
| Auth units + ordinary proof security | 2d70c9 | 300 passed,4.21s |
| WebAuthn/admission security + dependency contracts | 4e5d2b | 35 passed,1.04s |
| Final strict mypy | 4f1284 | 7 production files clean |
| Final Ruff / format check | f47cfe / 413e5a | 13 files clean/formatted |
| New-case collection | 91df08 | 28 =16 unit +12 native |
| Final SHA-256 source pins | bed875 | 13 files in dpop-final-pins.json |
| Diff check | 071abc | Clean |

New native count: initial3 +original negative4 +retained clock1 +audit/commit2 +unmatched2 =12. Inherited native count: login12 +history/proof2 =14. No full-suite claim; behavioral groups were run separately.

All ROOT runtime handles are terminal, including final mypy72863, observation/unmatched62118 and collection7231. Each runtime used the existing venv, a 180-second process-group bound, 512 MiB prelaunch floor, max2 concurrent groups and disabled bytecode. Test and mypy groups used distinct scratch subdirectories under the unique /private/tmp root; pytest caching was disabled. Ruff commands used TMPDIR=/private/tmp without a per-invocation scratch argument. Native tests used the accepted original/custody fixture and real cryptographic producers. No setup/teardown/custody timeout occurred in these groups.

Existing LangChain pending-deprecation and native fixture import-rewrite warnings remain; mypy notes the existing unused LocalAuthentication config section. No dependency/config workaround was made.

## Corrections, source lineage and review

1. The extracted iat helper initially lost mypy's local narrowing of a JSON value. Restoring the verifier's original strict type guard before calling the helper fixes typing without weakening or changing accepted values. The helper independently enforces strict input for later rechecks.
2. Lost-reply test failure 0a4ea0 was an oracle error: successful AsyncUnitOfWork close deliberately clears its live `_sync` reference. The test now retains the actual sync original before close, compares the genuine commit identity against that retained reference, and separately asserts the live reference is cleared. No production fix was needed. Corrected14b440 reaches durable readback, replay denial and a new real login/proof after the old session's absolute expiry.
3. Initial Ruff ff953a reported four long test assertions. Formatting d5bd78 changed six files; final production source is formatting-equivalent to the initial positive run and matches the independent reviewer fingerprints. Later ed96f8 and375955 format only new test files; no production semantics changed.
4. The initial positive group precedes initial formatting. Some later native groups precede their test-only formatting successors. Final static checks and collection use the exact pinned bytes; this is not a claim of one complete behavioral rerun after every formatting change.
5. Independent applied-production review is in owner-lockout-dpop-actual-source-audit-review.md, with matching seven-production-file hashes. It found no concrete blocker. Independent applied-test review confirms the genuine producers, complete rollback images, exact original/positive lease observations, historical receipt oracle and corrected lost-reply identity. Final evidence review found counts, terminal states and failure lineage consistent; its scratch-wording correction is incorporated above. Source proposals are not runtime evidence; final Python pins are authoritative. Recheck a50fdf matches all13 pins; final documentation diff a905d1 is clean.

The test-first and verification workflows kept actual signature/audit/SQL effects in the test path and separated component evidence from deployment readiness. Failed evidence and scratch were retained; no manual cleanup occurred.

## Remaining work

NEXT: independent current-scope authenticated qualification checks in both ProfileService.create and EnrollmentService._request_in_active_uow. The source-only owner-lockout-family-next-inventory.md maps those seams; it is not implementation or a passing test claim.

Dedicated recovery transport/API/CLI/client/UI, truthful retired approvals, real onboarding receipts, the separate installed owner HTTP/Edge composition choice, and installed commissioning/home play remain. Generic approvals do not resolve that separate exposure decision. Do not relist genuine reservation/candidate/factors/finish/login/first-DPoP or ordinary proof-wire repair as absent.

No Git writes, dependency installation, network/listener changes, installed database/credential mutations, native authentication, VPN/robot changes, manual native release or quarantine clearing occurred. Earlier unrelated native-cleanup/intermittent byte-capacity caveats are unchanged. Full goal stays ACTIVE: this turn made verified implementation progress, not a blocked/no-progress turn.
