# Current recovery qualification reader — ROOT verification

2026-09-24. Existing live-cloud-production-composition worktree.

## Outcome and scope

The current-scope recovery qualification reader is implemented. Five new native
integration cases, three inherited DPoP cases and 335 unit/security/contract checks
passed in separate bounded groups. The initial three-case run overlaps the final
five and is not added. Strict mypy on two production files and final Ruff/format
checks on all three changed files pass.

This is a required internal primitive, not completed family writer integration,
onboarding, public recovery or home-play readiness. Full goal remains ACTIVE.

## Implemented

The required repository API accepts an exact already-authenticated OwnerLockoutScope
and observation time, not a public run UUID. It checks actual current owner and
recovery generation, independently discovers the unique current committed run and
qualification, authenticates exact complete scope/run/history/retirement/replacement/
login/qualification/audit, rejects future qualification time and rereads current
authority and full selected rows after awaited checks. Epoch MAX_GENERATION remains
valid for a historical read. Missing, pending, stale or conflicting evidence denies.

The reader stays in its caller's original; no writes, epoch initialization,
transaction allocation, commit or rollback. Historical winning-session expiry
does not erase completed qualification. The enclosing family writer will still
need its own fresh action authorization and physical installation custody.

Tests use genuine reservation/candidate/factor/finish/login/DPoP producers through
the existing accepted disposable SQLCipher fixtures. All user-table images are
compared inside the exact original before caller rollback and again after positive
release, so rollback cannot hide reader writes. Cases cover pending proof, genuine
receipt retained after session expiry, actual epoch advance retaining the stale
receipt, changed installation commitment, and time before actual qualification.
The internal fixture scope remains offline_fixture, not attended installation.

## Runtime evidence

Adjacent family_reader_*-launch/result.json files retain commands and terminal
results. Launch/session IDs alone are not pass evidence.

| Check | Terminal chunk | Result |
| --- | --- | --- |
| Missing-reader RED | 272dea | Genuine login reached expected missing method in test body |
| Initial three native cases | 224382 | 3 passed, 43.39s |
| Initial strict mypy | e196c0 | 2 files clean |
| Full five-case reader module | e773e8 | 5 passed, 85.40s |
| Auth units | d7a62e | 292 passed |
| Proof/WebAuthn/admission security and dependency contract | 8a075f | 43 passed |
| Inherited actual DPoP module | 3e61e8 | 3 passed, 43.71s |
| Final strict mypy | 7cc59c | 2 files clean |
| Final Ruff | 1b9f64 | All three files clean |
| Final format check | 5e264f | All three files formatted |
| Final SHA-256 pins | 322296 | family-reader-final-pins.json, three files |

All ROOT runtime handles are terminal, including reader95478, security54704,
DPoP73835 and finalmypy5916. Existing venv only; each runtime had the 180-second
process-group bound, 512MiB disk floor, max2 concurrent groups and disabled bytecode.
Tests and mypy used distinct scratch directories under /private/tmp/tuntun-family.AzDOhY;
pytest caching disabled. Ruff used TMPDIR=/private/tmp with no per-command scratch.
Latest disk check192e88 showed about15GiB free. Existing LangChain/import-rewrite
warnings and unused LocalAuthentication mypy-section note are unchanged.

Initial Ruff8ffca9 passed. Format735015 identified only wrapping in the new repository
helper/method and test module; d7e951 formatted those two files. Final static checks
and inherited DPoP tests ran afterward. Five-case reader and335 regression checks
preceded formatting. No semantic change and no all-final-bytes/full-suite claim.
No native timeout, fixture failure, cleanup failure or behavioral failure occurred
after the intentional RED.

Independent actual-source review owner-lockout-family-reader-source-review.md found
no blocker or need for further matrix expansion. Its source references predate
format wrapping only. This review is not substituted for ROOT runtime evidence.
The separate owner-lockout-family-reader-evidence-review.md found no contradiction
in the343 distinct pass count, RED, terminal states, formatting lineage or pins.
Final source recheck db411b matches all three pins and git diff --check is clean;
the source files are untracked, so source review/pins, not tracked diff alone,
establish this change's contents. ROOT read the complete current-scope delta and
setup-next-plan; both remain proposals, not implemented source.
The test-first workflow supplied the genuine missing-method RED; verification kept
internal fixture evidence separate from production readiness.

## Important next-scope clarification

Original setup receipts are required FOR ONBOARDING. The adopted design:191 permits
null original setup for trusted already-owned non-onboarding scope; :521 requires
the additional setup evidence for onboarding. Existing installed_intact scope
authority authenticates signed intent/ready, actual installed account/key, closed
SQL projection, restore binding and current owner. Therefore the already-owned
family guard can proceed now; it must not be serialized behind the missing onboarding
producer. Unsupported onboarding and offline fixture provenance cannot become a
production allow. Earlier wording suggesting every guard required a new setup
producer is superseded by this distinction.

Next: authenticated current-scope discovery under an already bound lease, then
shared pre-writer custody for BOTH identity and prepared-action mutations, mandatory
guard in ProfileService.create and EnrollmentService._request_in_active_uow, genuine
fresh family action grants and correct production facade/dependency composition.
Do not acquire the installation lock inside an already-open family writer.

Separate genuine onboarding records, recovery transport/API/CLI/client/UI, truthful
retired approvals, installed owner HTTP/Edge exposure decision, commissioning and
home play remain. No major new internal policy decision was identified. The specific
installed exposure choice remains unresolved by generic approvals.

No Git writes, dependency install, network/listener/VPN/robot change, installed
database/credential access, native authentication, manual cleanup/release or
quarantine clearing occurred. Prior unrelated native-cleanup/intermittent byte-capacity
caveats remain. This turn is verified implementation progress, not a blocked turn.
