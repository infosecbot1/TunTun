# Owner producer epoch fences — ROOT verification, 2026-09-24

Status: bounded Task4 producer/final-writer component implemented and verified.
Overall Task4, Phase1 and original project goal remain active/incomplete.
No installed/public recovery, normal-login qualification or home-play claim.

## Implemented

- Login-options captures the existing recovery epoch in the same read as current
  owner. Its final writer uses fresh time and compares household, owner subject,
  owner generation, profile version and recovery epoch before quota cleanup or
  insertion. Ordinary options remain subject-null and sessionless.
- Owner local-presence captures the epoch in a fully exited read before nonce/
  signing; its final INSERT writer repeats current subject/current owner/epoch
  validation. Missing owner metadata fails closed before crypto. Only a verified
  active adult can use the explicit None generation.
- Shared reader is exact UUID/composite-key scoped and requires a positive exact
  SQL64 integer; it never initializes missing metadata or changes schema.
- Four raw owner fixture seeds now explicitly initialize their metadata in the
  existing transaction. No production default or shared lockout-custody bypass.
- Existing assertion, registration and PIN/KDF final-writer behavior is unchanged;
  new races prove genuine crypto finishes, recovery commits, then resumed work
  is denied without durable changes. PIN intentionally commits its read-only
  denial; WebAuthn denial writers roll back.

## Behavioral evidence

| Selection | Evidence | Result |
| --- | --- | --- |
| Login/presence real retirement races before production delta | 0e8fd9 | 2 missing-denial failures |
| Missing owner epoch before production delta | a4616e | 2 missing-denial failures |
| Initial native5 after first implementation | e83a33 | 5 setup errors, not behavioral GREEN |
| Actual sealed-worker snapshot regression before correction | a725b9 | 2 failed,4 passed |
| Same six snapshot cases after explicit-field correction | 2f5530 | 6 passed |
| Owner producer races, current source | 736d94 | 2 passed,6 deselected |
| Adult preservation + missing metadata, current source | 11c551 | 3 passed,5 deselected |
| Existing consumer final-writer races, current source | 86a842 | 3 passed,5 deselected |
| Existing post-retirement local/login/registration controls | c7339d | 3 passed,50 deselected |
| Final affected units: epoch14 + snapshot6 + async presence/console97 | 36b638 | 117 passed |

Eight new native cases pass across2/3/3 groups, plus three existing controls.
This is not a single all-repository or broad-native GREEN. Earlier unit111 and
snapshot6 runs overlap final117 and must not be added again. Native2 known
warnings are LangChain pending deprecation and pytest already-imported support
rewrite; pure run has only the existing LangChain warning.

The failed first native attempt exposed a real implementation compatibility bug:
the worker copies frozen records into a sealed owned type. Comparing that object
to a new _CurrentOwner with generated dataclass equality always rejects. ROOT
traced repository_facade.py's owned snapshot, reproduced the failure with its
actual _reject_worker_result, and changed only the four-field comparison.
The worker boundary itself remains unchanged. Independent reviewer corrected
their initial no-finding assessment and accepted the narrow correction.

Native tests retain accepted synthetic SQLCipher custody. Crypto callbacks call
the genuine operations. Writers pause before original allocation; recovery uses
the real committer and moves epoch1 to2. Full snapshots prove no stale writes,
and genuine fresh presence is consumed in a rolled-back original to prove real
persistence. Missing-login metadata allows exactly one legitimate rate admission.
Every owned worker/original has terminal/outcome/release assertions and normal
settlement. All ROOT runtime handles in this increment are terminal; no timeout,
manual resource closure, database removal or fabricated release occurred.
Failed scratch was retained. The initial native attempt ran all5 together;
corrected execution used the planned groups of at most3.

Commands/results are in producer_epoch_*-launch/result JSON, producer_consumer_races
launch/result and final static evidence JSON. The first native failure artifact
is explicitly condensed; its full e83a33 output remains in the task transcript.

## Static and independent review

Strict mypy7821ea:3 production files clean. Ruff2cbc5c and format24ef88:10 touched
Python files clean. Read-only diff8c984c clean. Final exact source pins are in
producer-epoch-final-pins.json; no Python edits followed these behavioral runs.

Independent producer review accepted the corrected explicit-field implementation
and six actual-worker tests. Independent test reviewer found no actionable defect
in all eight native cases, genuine crypto signatures, expected denials, PIN commit
semantics, persisted presence controls or custody/settlement. Source-only agents
did not edit Python or execute tests. ROOT performed implementation and runtime.

The four older raw fixture modules were source-adapted/linted, not broadly
executed; their existing wider custody qualification exclusions remain. The
accepted lockout_case was used for all native evidence here. No claim that every
historical native fixture or full suite passes.

## Continuation

Next adopted internal work: actual lockout run reservation/replacement challenge
and candidate staging, same-UoW factor recorder with exact frozen-run generation/
binding, genuine replacement ordinary-login and first-DPoP qualification, both
family writer checks. Public transport/UI, truthful recovery-retired approvals,
real onboarding receipts and separately unanswered owner/Edge installed exposure
remain later boundaries. No repeated major approval is needed for these completed
small internal producer fences.

Existing unrelated native-cleanup frontier and prior byte-capacity intermittent
timing caveat are untouched. Original delivery scope is not narrowed. No Git
writes, installs/downloads/network, installed DB/credentials, native authentication,
listeners, VPN, robot or manual cleanup. Existing venv only;180s process-group
bound,512MiB prelaunch disk guard,max2 runtime groups. Latest disk8c984c~2.8GiB.
