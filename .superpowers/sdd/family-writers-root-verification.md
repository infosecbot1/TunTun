# Family writer activation — ROOT verification

Subsequent same-turn increment:family-accepted-base-root-verification.md records
the now-applied explicit nonfamily base and first consent caller. Its2-file pins
supersede the overlapping fixture pin here; other18unchanged. Remaining61+1calls.
The evidence below describes this activation slice at its recorded byte boundary.

2026-09-25. Mandatory qualification is now applied in both actual family writers,
with production dependency composition and genuine isolated positive execution.
This is source/offline verification, not installed, onboarding, or home-play acceptance.

## Applied behavior

- ProfileService.create requires the factory-bound guard, checks actual current
  owner qualification in the active original, then resamples trusted time and
  repeats the existing 120-second passkey check before encryption/insertion.
- EnrollmentService._request_in_active_uow requires the same real guard. It
  resamples time, rereads authenticated current consent in the same original,
  rechecks exact receipt/freshness and passkey age, then checks privacy before insert.
  Unrelated cancellation/capture operations were not newly qualification-gated.
- The full/services/private builders require the concrete exact-factory closed
  authority. One InstallationOwnedMutationScope and one real guard serve identity;
  production action_memory reuses that exact scope. The actual owner_lockout
  integrity facade is registered after authentication construction and before any
  original allocation. Production fixes trusted installed_intact provenance;
  the issued fixture fixes offline_fixture. No caller override or allow fallback.
- Actual replacement/login/DPoP yields the principal used by genuine prepared
  action staging and replacement-key WebAuthn step-up. Profile creation uses the
  identity coordinator; enrollment uses ActionMutationCoordinator and
  IdentityLocalActionProvider, not a bypass of staged-action ownership.
- The old in-memory identity helper has an explicit factory-bound deny-only guard.
  Its legacy family-positive consumers still need migration; no simulated allow.
- Forty-four auth-only test expressions now compose the same real
  LocalAuthenticationService directly:40 local auth,2 recovery,2 action repository.
  Same keys/factories/accounting facades remain. The peer test preserves distinct
  factories. The full subject-revocation test is byte-preserved and still unmigrated.
  A no-allocation/no-clock-read constructor unit verifies exact factory binding.
  These44 callsite adaptations are NOT44 native passing tests.

## Terminal verification

| Check | Terminal chunk | Result |
| --- | --- | --- |
| Required writer RED | 4d97fc | 4 expected failures before writer activation |
| Actual builder/scope RED | a86a1a | Expected old-scope mismatch |
| Required builder authority RED | a7f1f2 | 3 expected missing-parameter failures |
| Narrow auth helper RED | 9d852d | Expected missing helper import, exit2 |
| Initial writer/signature unit checks | 62de71 | 7 passed,1 deselected |
| Initial genuine composition controls | 2a3d19 | 2 passed,3 deselected |
| Initial unchanged auth/security/contracts | 0b7c3f | 364 passed,23.07s |
| Genuine profile positive, isolated | 0946db | 1 passed,21.65s |
| Genuine enrollment positive | fbc1cc | 1 passed,20.30s |
| Four actual writer rollback boundaries | 615098 | 4 passed,80.09s |
| Final unit/security/contracts | 63f321 | 369 passed,5.48s |
| Final composition/signatures/profile/enrollment | 461e23 | 7 passed,53.71s |
| Final strict mypy | a7fcf3 | 4 production files clean |
| Final Ruff | e7473d | 19 files clean |
| Final format check | 1c18bc | 19 files formatted |
| Hash/diff/free-space check | 89f6b4 | 19 hashes; tracked diff whitespace check clean;9.0GiB free |
| Mechanical migration preservation | 461e23 follow-up call | All3 exact successors; revocation body preserved |

Count:369 final units/security/contracts +7 final composition/signature/positive
checks +4 writer boundaries =380 DISTINCT passing checks. This comprises364
inherited regression cases +8 new unit/signature checks +8 new native checks.
Earlier intermediate passes overlap and are not added. The prior custody/guard
399 also overlaps these364; do not sum the slice totals.

The eight native cases cover two genuine composition controls, both positive
writers, post-real-guard121-second passkey expiry for both writers, final enrollment
privacy denial, and recovery epoch advance after genuine profile grant issuance.
Each failing writer consumes the actual fresh grant before denial, then proves
full SQL snapshot equality, unchanged durable grant and positive exact-original
rollback/release. Observation wrappers delegate actual guard/SQL/lifecycle work.
The privacy case injects a negative after the real check; it is NOT native privacy
activation. Genuine FACE consent has no expiry, so no expiring FACE receipt was
fabricated and no consent-expiry runtime coverage is claimed.

## Failures, corrections, and source lineage

First profile attempt f77746 failed at the existing10-second DPoP setup wait
BEFORE fresh family grant or profile creation, while the364-case regression was
running concurrently. The parent exited1 and accepted fixture ownership settled;
no unresolved cleanup was reported. Same source and unchanged timeout passed once
alone0946db. Later final positives461e23 passed too. Load/concurrency is a plausible
contributor, not a proven cause or a production timeout repair. Native groups were
subsequently run alone; no timeout or safety policy was relaxed.

Independent review caught two test-oracle object-identity assumptions: the real
action coordinator reconstructs an equal AuthContext. Both observers now require
exact AuthContext type plus equality; grant/binding/original/lease checks remain.
No production normalization was weakened. Enrollment and final native positives
ran after this correction.

Initial Ruff e7a458 found only import/line wrapping issues. Format189292 changed
four files; later boundary format9c7194 changed one. Final lint/format/mypy and
final positive/composition run use the19 pinned successor files. The four-boundary
behavior run615098 precedes its formatting-only successor and unrelated narrow
auth helper additions. Do not describe all380 as one all-final-bytes execution.

Independent applied activation/boundary and auth-only reviews find no concrete
remaining source blocker within those bounded slices:
owner-lockout-family-activation-applied-review.md and
family-auth-only-applied-review.md. The latter confirms exact40/2/2 substitutions.
ROOT read both complete reports. Test-first, parallel source review, and bounded
verification kept deny-only units, genuine offline SQL/crypto, and installed claims
separate.

Final independent evidence review:family-writers-evidence-review.md confirms
380distinct outcomes,19matching hashes,scoped static results and62+1remaining
caller count. Its sole wording clarification is applied: git diff --check means
no whitespace errors, NOT a clean worktree. Latest disk1bf217 shows14GiBfree;
earlier9.0GiB observations above remain accurate for their recorded times.

## Remaining delivery and migration

Fresh source inventory97084c shows63 full-builder callsites across27 test files:
one is already the accepted owner_lockout_support fixture;62 still need migration.
There is also one direct services-builder caller. In-memory family-positive
fixtures are a separate obligation. Broad identity/native/full-suite is NOT green
or claimed runnable merely because required constructor wiring is now applied.

family-builder-caller-migration.md classifies the real remaining consumers.
family-builder-auth-only-delta.md is now applied for44 auth-only expressions;
its old same-factory KDF explanation was corrected to distinct raw factories.
Next: expose an explicit non-family identity base inside the existing genuine
issued_install/lockout_case custody lifetime, then migrate actual consent/persona,
builder/revocation, action-memory and family-positive/reopen consumers without
attaching issued layout to an arbitrary engine or adding default authority.
family-accepted-base-delta.md was fully ROOT-read in c50aef. It proposes one early
identity_base fixture branch plus the existing eight-purpose child-consent test
migration. It is NOT applied or runtime evidence; requires independent proposal
review/TDD and preserved default-branch verification before adoption. Direct
nonfamily consent service auth inputs are explicitly not WebAuthn qualification.

Separate original onboarding receipts, public recovery transport/API/CLI/client/UI,
retired-approval UI, installed owner HTTP/Edge choice, commissioning and home play
remain. Missing original setup blocks onboarding, not adopted already-owned
non-onboarding installed_intact qualification. No new major internal policy choice
is required for the applied writer wiring.

All ROOT runtime handles terminal, including42741,79668,35928,66114,97693,68798
and earlier69639,53969,10579,68781,69149,52074,79609,92773,92523.
Commands/results are family_writers_*, family_*_red*, family_profile_*,
family_enrollment_positive*, family_boundaries*, family_auth_narrow* JSON records.
Final19-file hashes:family-writers-final-pins.json.

Existing venv; ROOT-only Python/import/runtime;180-second process-group bound,
512MiB disk floor,max2 groups; native groups alone after initial timeout.
Unique scratch:/private/tmp/tuntun-family-writers.XKBC08; no bytecode/pytest cache.
No Git writes/install/network/listeners/installed DB/credentials/native auth/VPN/
robot/manual cleanup/quarantine clear. Existing LangChain and pytest import warnings
and unused LocalAuthentication mypy section remain. Full goal ACTIVE; verified
progress, not a blocked turn or Phase1/home-play completion.
