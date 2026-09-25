# Atomic owner-lockout factor recorder — ROOT verification, 2026-09-24

Status: the genuine same-writer factor recorder is implemented and verified.
Task4, Phase1 and the project remain incomplete. This is not installed/public
exposure or a home-play readiness claim.

## Implemented boundary

Dedicated credential.owner_lockout.replace recovery now requires the exact run
UUID and the composed closed-enrollment authority before allocation or crypto.
One actual scope lease retains the exact preflight, optional denial-audit, and
final writer originals through positive terminal release. Ordinary recovery
retains its public delegates and post-presence issuance behavior.

The repository authenticates the run and its complete binding, unchanged
candidate/challenge, original deadlines, current owner/profile/subject/epoch,
actual consumed factor rows and genuine audit rows. The real producer retains
the two actual AuditDraft event IDs. Strict existing V1 evidence is built and
the unchanged frozen prior-authority check runs before the old-MAC/state/revision
CAS from candidate_verified/2 to factors_consumed/3 in the same original writer.
There is no second factor transaction or post-commit fixture SQL repair.

Final fresh time is checked after recorder awaits, including factor expiry,
clock regression against both common factor time and the recorded update, and
the original reservation/candidate deadline. The recorder does not extend them.
A genuine presence verification denial appends its real denial audit through
a lease-bound original; audit failure/cancellation retains the verification
denial as primary and the actual audit failure as cause. Commit-response
uncertainty is propagated after original closure, without automatic readback or
retry authorization. No schema/migration/V1 evidence change was needed.

The fixture uses its actual offline closed authority and frozen service
recomposition, calls the actual scoped RecoveryService, then only reads back
the authenticated result. The former fixture factor-update/projection helpers
are removed. Reservation/challenge/candidate seeding is still synthetic;
actual reservation/attestation production is NOT established by these tests.

## Behavioral evidence

| Selection | Terminal output | Result |
| --- | --- | --- |
| Initial current-API transition and absent-scope regressions | 25ec17 | 2 intended failures |
| Actual same-writer transition and absent-scope denial | 8544ff | 2 passed |
| Real audit swap, failure after CAS, failure after audit | b6e390 | 3 passed |
| Repeat, complete binding, cancellation after CAS | 78966e | 3 passed |
| Real bad-presence signature with normal/error/cancel audit | fe7b41 | 3 passed |
| Freshness after CAS and recorded-update clock fence | 51e587 | 3 passed |
| New authority after real KDF, absent composed authority, original deadline | 1f5556 | 3 passed |
| Real commit then lost response; two inherited overflow controls | 42e85f | 3 passed |
| Strengthened lost-response allocation oracle | b2b05f | 1 passed, rerun not additional case |
| Inherited temporal negative controls | 06cfaa | 3 passed |
| Inherited temporal positive/ordinary controls | bca321 | 3 passed |
| Existing replacement, later grant, historical replay | 9cf65a | 3 passed |
| Affected async presence, console, record/link units and dependency contract | d380df | 139 passed |

There are 18 unique new native cases (17 recorder +1 deadline), and11 inherited
native controls (6 temporal +3 connected +2 overflow):29 distinct passing native
checks across separate bounded groups, NOT a single full-suite run. Collection
856f13 confirms18new+6temporal cases. Repeated positive/commit cases are not
double-counted. Only the initial2 cases have a new missing-feature RED claim;
the additional finite negative/control cases have passing verification, not
independent pre-implementation RED claims.

The successful recorder test spies on real appends and the real recorder to
confirm exact original and actual draft IDs; strict authenticated readback
confirms stored links. Failures retain complete database snapshots. Cancellation
checks real rollback, exit completion and terminal release. The post-KDF race
genuinely inserts a new ordinary PIN challenge and preserves that legitimate
committed addition while denying recovery. The late-factor deadline case issues
genuine factors at+90s then crosses the original120s deadline after CAS while
factors are still fresh. The lost-response injection calls the real native
commit first, targets only the exact factor writer, retains the identical
primary, checks the accepted custody's allocation delta is exactly two and
matches both lease-bound originals, then performs separate explicit readback
and denied retry. No fabricated release, fake audit success, manual resource
cleanup or quarantine clearing was used.

## Failed attempts and corrections

The first post-implementation runs6b8dde/ccd8cf failed at import with a genuine
ActionExecutionClaim circular import; neither is a behavioral verdict.
The annotation-only import in owner_lockout_ports now lives under TYPE_CHECKING.
All subsequent native imports and final strict typing pass.

The first denial-audit run943ec1 had1pass/2fail because pytest's anchored match
also includes PEP678 exception notes. The genuine expected primary was present.
The corrected oracle asserts exact str(denial), actual cause, transaction
outcome and snapshots; production semantics were not changed for this correction.
Final3-case rerunfe7b41 passes. Initial fixture import-order Ruff finding63126f
was corrected; final lint is clean.

Native runs retain the known LangChain pending deprecation and already-imported
support pytest rewrite warnings; the139-unit run has the former only.
No final selected run timed out or failed setup/teardown/native custody.
All ROOT runtime handles are terminal; scratch is retained.

## Static and review evidence

- Strict mypyf69513:4 changed production files clean.
- Ruffbb9942:8 touched Python files clean.
- Format08a6d1:8 already formatted.
- Read-only diff check99ab6e:clean.
- Hash outputa5ad99:exact8-file SHA256 values in factor-recorder-final-pins.json.

Exact commands and output are retained in factor_recorder_*-launch/result.json;
Ruff/format result files also include their command. Final source changes after
earlier passing groups add test cases/imports and strengthen the lost-response
oracle; no subsequent production behavior change. That final test successor
was rerun successfully. Existing inherited file pins are superseded only where
listed by the new pins; this does not qualify the whole dirty branch.

Independent source-only reviews accepted repository/port, service custody/time
logic, actual fixture integration, late-deadline/race cases and commit injection.
The final review's extra-allocation oracle suggestion was implemented and rerun.
A separate evidence audit reconciled18new+11inherited counts. ROOT alone edited
Python and executed tests/type/lint/format; agents reviewed source and Markdown.

## Remaining / continuation

Next real producer work: reservation/options/challenge and genuine attestation
candidate staging. Then ordinary replacement-login evidence and first actual
DPoP qualification, independently checked in both family writers. Dedicated
public transport/API/CLI/UI composition, truthful retired approvals and actual
onboarding receipts remain. Existing ordinary proof-wire repair and producer
epoch/admin-insertion fences are not newly reopened gaps.

The separate installed owner HTTP/Edge composition decision remains unanswered.
No installed database, credentials, native authentication, listener, network,
VPN or robot operations were performed. Prior unrelated native-cleanup and
intermittent byte-capacity caveats remain unchanged.

Constraints retained: existing linked dirty worktree and venv, no Git writes
or installs, ROOT-only Python/runtime,180second process-group bound,512MiB
prelaunch guard,max2 concurrent runtime groups,unique private scratch,no bytecode
or pytest cache. Disk1327f0 showed4.2GiB free. GoalACTIVE with genuine progress;
Phase1 and home play remain incomplete.
