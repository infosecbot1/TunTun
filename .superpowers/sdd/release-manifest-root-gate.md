# Release manifest preservation: root verification gate

Status: accepted source/offline; see release-manifest-root-acceptance.md.
Full Phase 1 remains active and unaccepted. No installed/home evidence was run.

Follow-up type-check resolution: release-typing-root-diagnosis.md, fresh strict
no-cache source-aware check65eb29 passes all three files. The earlier four
diagnostics below were caused by missing workspace import paths. Source unchanged.

## Current-source identity

HEAD f779ee813929fdcf142d4adc681d2704c83f3a09, unchanged linked worktree.
Root fully read the five-path diff and new test (413137,8454a0); all five hashes
match the author report (92f5dc). Four tracked paths were clean before this task.
The extra existing-test hunk is formatter-only; no test behavior changed there.

## Requirement evidence

- Producer: scripts/run_release_ceremony.py writes a per-release sibling record
  before the existing staging rename; record schema and four fields unchanged.
- Readers: ceremony and collector resolve current, require a proper directory
  beneath releases, and select only its sibling. Existing bounded/canonical reads
  and no-symlink checks remain. No fallback, dual-write or migration added.
- Complete candidate: verifier uses _tree_manifest without name exclusions.
  Actual installer tests cover neither name, either name and both names; assert
  exact original bytes and complete tree equality, then manifest-only tampering
  and existing artifact tampering each cause rejection.
- Reader negatives: both readers reject missing/symlinked sibling records despite
  valid root/candidate decoys; a current switch cannot reuse A's record for B.
  Releases root, ordinary file and outside directory targets reject first.
- Positive reader/hash: ceremony accepts sibling; collector hashes actual sibling
  bytes despite both candidate-local decoys, using synthetic target receipt flow.
- Source consumer check: full collector binding and installer/verification read
  (ffc338,d014ba); scoped consumer search91d6ea. Path-independent receipt/hash
  consumers retain schema and semantics; expanded target-host/supply-chain tests
  cover the shared fixture's downstream use.

## Fresh execution

Exact commands and complete terminal outputs:
release-manifest-root-final-terminal.json.

- Expanded offline covering suite: launch53332/f6959e, terminal42fdf5 exit0:
  92 passed, 1 warning in4.41s. All commands use private synthetic fixtures and
  recording external boundaries. No production ceremony or installed state run.
- Ruff check310158 exit0; formatf1133d exit0, five files already formatted.
- git diff --check ab1d3a exit0.
- Strict mypy3c9b27 exit1: four errors, no blanket passing claim.
  HEAD beforeimages loaded through --shadow-file406e2a also exit1 with identical
  four errors and notes; only changed script's import line shifts1429→1435.
  Three import-untyped diagnostics concern existing Core Keychain imports, and
  scripts/evidence.py:634 returns Any. The unused override note is identical.
  These are pre-existing failures, not a clean type-check gate.
- LangChainPendingDeprecationWarning originates from unchanged dependency
  langgraph/checkpoint/base/__init__.py:17, also present in original RED evidence.
  No dependency upgrade or warning suppression performed.
- Previous signed-time2/shared-commissioning3/PTT-timer8 preservation hashes all
  pass fresh d97034. No unrelated source changed by this repair.

## Independent task gate and remaining review

Task review release-manifest-task-1-independent-review.md, root fully read ef7bc3:
spec compliant and approved, no Critical/Important. Minor: inherited dependency
warning; retain baseline evidence and track dependency remediation separately.
Unverifiable-from-diff schema/check/hash items are resolved by unchanged-code
source inspection above plus expanded fresh92 covering actual consumers.
Final integration review7af8bb approved this repair without Critical/Important/new
Minor findings. Five hashes match e48342; plan/ledger and acceptance completed.
No whole-branch acceptance.
ROOT owns source/runtime; all root command handles terminal at this checkpoint.
The first-owner/other major choices, installed/home commissioning, timed trials,
release gates and standing external/Git restrictions remain untouched.
