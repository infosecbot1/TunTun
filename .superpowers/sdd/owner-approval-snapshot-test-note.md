# Task5 snapshot tests — authoring-only checkpoint

Only `tests/integration/storage/test_owner_approval_snapshots.py` was authored.
Current SHA256: `b89c22f3588190486d0006b9965f1176c8adf2c20e8b213e7841d8fe843da502`.
Pre-static complete authoring SHA256:
`7138ea15b6cb726573f8ff6e3cc409ffd8e836955bdac66e0091091727708982`.
Preserved initial partial checkpoint: test
`e7c76f2e247ebd3ba77891fbd22d8c4891935464cfbb3c8b05ae3b22320f45bb`, note
`86a65d6847534fd68cf201e63f9ae3bbb2bb4bd161953d1ea9ff590073426d97`.
No module imports, collection, test execution or SQL ran. The initial authoring
checkpoint ran no formatter/statics; root subsequently authorized only the
single-file Ruff parsing/formatting pass recorded below.
This is neither behavioral RED nor completed Task5 implementation/acceptance.

## Authored coverage

- Frozen real producer `production` fixture, whose `finally` closes its factory;
  actual action/memory staging and actual pure support selection, never a fake
  authentication callback. Both worker stages use one owned UoW and unconditional
  rollback; original observation is passed through unchanged.
- Empty and mixed action/memory positives; typed UUID/time/int/bytes/null aliases;
  budget/provider/enrollment-cancel kinds; elapsed expired source and inactive
  actor remain visible; foreign household candidates excluded.
- Coherent positive before each missing/legacy/cross-linked evidence corruption;
  no partial success, uppercase source UUID rejection.
- Outer version 2 is schema-rejected, not manufactured by disabling constraints.
  The existing request row is deleted inside the failing transaction before the
  insert, so a duplicate primary key does not falsely satisfy the assertion.
- Source-only 4096/4097 candidate boundary, with explicitly legacy opaque scalar
  clones. Exact-capacity stage-one transfer is NOT claimed to authenticate these
  legacy rows; the pure authenticated next stage must deny them.
- 129 genuinely staged requests exercise parameterized <=128-ID stage-two
  batching and exclude per-proposal N+1. This is intentionally separate from the
  bulk legacy candidate-limit fixture.
- SQL observer has separate forbidden-column and write positive controls, each
  rolled back; selectors must avoid private body columns, SELECT *, writes and
  interpolated request IDs. Observer removal is in finally.

## Concrete schema limits (root agreed)

`apps/core/migrations/versions/0022_owner_approval_evidence.py:38-111` defines
request/event envelopes without a household column. Requests reference actual
sources; events reference requests; each FK cascades on parent deletion. A wholly
detached corrupt envelope cannot be assigned to a household by keyless stage one.
No unsigned payload parsing, unrelated global scan, or FK-disabled fixture is
introduced. Reachable cross-linked/missing evidence is covered instead.

Version is CHECK-constrained to 1. Consequently this module tests actual storage
rejection of outer version 2, while reachable signed identity mismatch exercises
authentication denial. These are different guarantees, not interchangeable proof.

## Follow-up relationship/boundary cases now authored

- Actual staged Reachy diagnostic requests plus explicitly synthetic signed
  acceptance events: original grant/claim selected; later source/claim receipt
  retained without replacing the signed original acceptance references.
- Matching positives precede wrong grant household/subject, wrong claim proposal,
  and contradictory prepared claim/grant references. Unverified combined snapshot
  is exposed only for asserting the bad row is retained; real final verifier must
  then deny it. No successful result is constructed from that unverified snapshot.
- Independently absent claim and grant remain absent while the genuine signed
  acceptance event remains sufficient historical evidence. This is an explicit
  synthetic retained-history deletion, not a claim of a deployed purge worker.
- Enrollment creation stages a real IdentityActionDraft and signs an explicit
  synthetic result association. Exact result, detached result grant, every
  original-grant match, duplicate result association, and wrong derived household
  are covered. Cancellation uses exact signed resource ID, accepts its distinct
  creation grant, and excludes unrelated same-subject enrollment.
- A dangling enrollment subject is rejected by the enabled schema FK, not made
  possible by disabling integrity. Reachable wrong-household association exercises
  the actual left-join retention obligation.
- Mixed cumulative bound: 1023 accepted actions contribute 4092 physical rows
  (request/event/grant/claim); one memory and three undecided action envelopes add
  four. Exact4096 succeeds despite duplicate claim/grant selector overlap; a later
  receipt adds the 4097th unique row and must fail. Unrelated grants/enrollments in
  the same household are deliberately present and cannot consume capacity.
- Impossible calendar time that the existing SQL GLOB permits must fail canonical
  conversion, paired with an initial coherent read.

## Fixture authority and remaining validation qualifications

The fixed private SQL fixtures follow actual migration 0004 challenge/grant/claim/
receipt columns and constraints, 0008 prepared/admin-session shape, and 0002/0003
consent/enrollment fields. Their opaque binding/receipt/consent MAC placeholders
are **not** real consumed-context authentication, enrollment authorization, or
event-producer evidence: the selector only reads scalar support crosschecks, and
the event is independently signed by the actual ApprovalEvidenceCommitments.
No test uses fake support vectors or an always-success verifier.

For capacity only, metadata clones copy opaque encrypted source bytes without
decrypting them; freshly signed metadata matches every selected scalar. They are
not claimed decryptable/executable action drafts. One initial action and one memory
request are actually staged; thousands of runtime instances are not constructed.
The 129-ID witness does stage each request against one real runtime.

No concrete schema/interface gap remains beyond the root-adopted wholly detached
orphan limit. All authored cases still need collection/fixture validation and
proper RED/GREEN once the source graph is frozen and root explicitly releases it.
The future selector module does not yet exist. Its absence is not behavioral RED.
In particular, failure of synthetic support setup must be diagnosed as a fixture
failure, never passed off as intended history denial. C2 implementation was not
imported or executed during authoring.

The current `ValueError` assertions should be reconciled with the final frozen
pure failure type before execution. Only relevant real failure types should be
accepted; do not broaden to Exception to hide fixture errors. No production
source, accepted tests, plans, schemas or shared fixtures were edited.

## Root-authorized static-only pass

Commands executed from the authoritative worktree, on this one new test only:

1. `.venv/bin/ruff check tests/integration/storage/test_owner_approval_snapshots.py`
   — chunk `c36d8a`, exit1: exactly four static findings (two SIM117 nested context
   statements, two E501 function signature lengths). All fixed via apply_patch;
   combined contexts retain the same exit order and exception/rollback behavior.
2. `.venv/bin/ruff format tests/integration/storage/test_owner_approval_snapshots.py`
   — chunk `27d7e8`, exit0, `1 file reformatted`.
3. `.venv/bin/ruff check tests/integration/storage/test_owner_approval_snapshots.py`
   — chunk `20cd30`, exit0, `All checks passed!`.
4. `.venv/bin/ruff format --check tests/integration/storage/test_owner_approval_snapshots.py`
   — chunk `dbea8a`, exit0, `1 file already formatted`.
5. `shasum -a 256 tests/integration/storage/test_owner_approval_snapshots.py`
   — chunk `0ff1fd`, exit0, final hash at top.

Complete exec result objects were returned to the parent-visible tool stream.
All calls terminated immediately; no session IDs or live handles were allocated.
This validates parsing/style only, not imports, fixtures, SQL or behavior. The two
owned files are frozen again pending root's explicit release.

## Root main-read fixture correction

Root identified the exact normalized claim identity as `claim_id`, not `id`.
Corrected the two claim-reference assertions and made cumulative unique-row
identity table-aware (`claim_id` for claim; `id` for the other support tables).
This preserves duplicate/overflow semantics and prevents a fixture KeyError from
being misreported as product RED. Prior static checkpoint test hash was
`f33b19c6e0886c1eef6929f572ffed7fe669f67a41e72b2d1d465099605ba734`.

Same one-file commands as above, all terminal exit0:
- Ruff format: chunk `690919`, `1 file reformatted`.
- Ruff check: chunk `040c13`, `All checks passed!`.
- Ruff format --check: chunk `cdc7a2`, `1 file already formatted`.
- SHA256: chunk `84f09f`, current hash at top.

Complete result objects were printed; no sessions/live handles. No imports,
pytest, collection, SQL or production edits. Both owned files are frozen again.

## Independently reviewed I1/M1 test-only corrections

Root transferred this test/note only; original b89c22f3 beforecopy remains intact.
No production, other fixture, plan or C2 edits. No imports, collection, pytest or
SQL executed; the following is authoring/static evidence, not RED/GREEN.

I1: destructive outer-version2 DELETE/invalid INSERT now runs inside the actual
factory UoW/run_sync with unconditional rollback, not SQLAlchemy logical begin.
Capture exact entire source/request stored rows before corruption and compare
after actual UoW exit; then repeat successful authenticated read. Observer controls
likewise use the real UoW and unconditional rollback. Its UPDATE now changes pending
to expired and confirms that change inside the transaction; exact source/request
restoration is checked after exit. These fixture-only byte oracles are deliberately
outside the cleared selector-observation interval; SELECT * is not a selector
permission. The observer is always removed in finally.

M1: added deterministic duplicate-page capacity proof. One actually staged enroll
request seeds metadata-only signed scalar clones (same documented capacity-fixture
technique). 128 signed acceptances name exact enrollment IDs1..128 and one shared
create grant. Another3583 pending signed requests yield3839 authenticated envelopes;
128 receipts+1grant+128 enrollment rows bring cumulative unique count to4096.
Real stage1 reconstruction/MAC selection derives all vectors and count. The first
exact-ID route reaches128 enrollment rows; the grant route must traverse that full
duplicate page even at capacity. Baseline returns257 unique support rows; inserting
reachable canonical enrollment ID129 must raise the explicit support-overflow error.
The late row cannot be hidden by raw LIMIT128 then dedup/stop.

This witness is explicitly selector-only:128 sessions sharing one create grant is
NOT valid enrollment history or actual grant/provider execution. It deliberately
does not call the final full verifier or claim a valid128-session creation cohort.
Every support row is actual schema-valid private fixture data when later executed;
no unsigned payload decoding, invented selection count/vector, authentication bypass
or FK disabling is authored. Runtime fixture validation remains pending release.

Authorized static commands, complete responses printed, all terminal exit0:

- `.venv/bin/ruff format tests/integration/storage/test_owner_approval_snapshots.py`
  —36526d: `1 file reformatted`.
- `.venv/bin/ruff check tests/integration/storage/test_owner_approval_snapshots.py`
  —353a1f: `All checks passed!`.

- `.venv/bin/ruff format --check tests/integration/storage/test_owner_approval_snapshots.py`
  —c5a5de: `1 file already formatted`.
- `shasum -a 256 tests/integration/storage/test_owner_approval_snapshots.py`
  —27cb3d: `4cee2d6e8d71495a3dfc52fc249a23d61291187291a73278083f62d04e9e8b01`.

This supersedes the historical test hash at the top. No session handles were
allocated. Test/note frozen pending root release.

## Task5 source release / actual behavioral RED and initial GREEN

Read complete updated brief/current override and executing-plans skill; retained
the established isolated worktree and exact ownership. Read formal Task5 and named
transaction/schema/scalar sources. Fresh72a909 verified shared C2 SHA781ddfaa and
domain7e37c810, owned test4cee2d6e. Neither shared production source was edited.

Added ONLY the two declared callable NotImplementedError scaffolds to the new
selector, then executed:

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_snapshots.py::test_empty_household_two_stage_snapshot_is_exact_and_rollback_only -q --tb=short
```

RED93191/e2addd →61cf5e exit1: **1failed,1warning in1.64s**. Actual production
fixture and real run_sync reached load_approval_evidence_data line17, which raised
NotImplementedError. The traceback passed actual async_unit_of_work.py worker;
no import/collection/fixture failure counted as RED. Complete tool output retained.
The one inherited LangGraph allowed_objects deprecation warning is unchanged.

Implemented both selectors (no scaffold remains). Same exact command GREEN71648/
d00b4e →e25600 exit0: **1passed,1warning in0.86s**. Full module1922/ca9fee started
with the prescribed `.venv/bin/pytest tests/integration/storage/test_owner_approval_snapshots.py -q --tb=short`;
still running at this checkpoint, with observed failures awaiting terminal diagnostics.
No runtime success of that module is claimed yet.

Initial statics: formatterea567f `1 file reformatted`; Ruffd09e87 found I001/E501;
strict83551/d82b42 →8bc8e2 found4 typing diagnostics (RowMapping argument and
tuple concatenation). Replaced mapping annotation with actual RowMapping plus
exact string-key check, typed the evidence prefix, split long SQL. Formattera53925
left file unchanged. Strict40543/0b4f85 →e82ae7 exit0: `Success: no issues found
in 1 source file` (unused LocalAuthentication config note). Ruffe6facd still has
one extra import separator; holding source edits until the SQL run terminates.

Initial full module1922 →e663e3 terminal exit1: **5failed,26passed,1warning in48.74s**.
All five failures were private capacity-fixture INSERTs of generated
conversation_session_id, before selector assertions. Complete exec response was
printed, but diagnostic output was tool-truncated (13658 original tokens); full
synthetic SQL parameter dumps are not claimed preserved. Named failed cases were
candidate_limit[4096/4097], cumulative_support[False/True], and duplicate_enrollment_page.
Systematic-debugging skill used; actual migration0015:29–30 confirms GENERATED
ALWAYS. Corrected only the bulk clone column list and `_clone_signed_action` to
omit that generated column; underlying session_id/admin_session_id unchanged.
This is fixture repair, not additional behavioral RED or source policy change.
Removed remaining extra import separator after SQL terminal. Ruff9f9629 exit0:
`All checks passed!` on source+test.

Focused correction command (only the five failed capacity cases):
```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_snapshots.py -q --tb=short -k 'candidate_limit or cumulative_support or duplicate_enrollment_page'
```
Started72956/3e4b7f; terminal evidence follows after completion. Source/test bytes
remain unchanged during this run.

Focused72956 →3324bc terminal exit0: **5passed,26deselected,1warning in332.68s**.
All capacity fixture corrections now reached their actual selector assertions,
including the exact4096 duplicate-page positive and unseen4097 negative.
No runtime policy change was needed. Full prescribed module33216/3ef754 is now
running on frozen final bytes; combined snapshot+producer gate follows sequentially.

Final check-format45c5a4 exit0: `2 files already formatted` on source+test.
Fresh manifest64c6c5 exit0:
```text
20a372fd00b60f631fd69cb782fe475776c0357b2fe0e7f1fb8778ffabf2ec0e  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py
5a6fbbcb6c8b976d710376b1c416b910908063896c7d6b6a7b50a239ea2dc356  tests/integration/storage/test_owner_approval_snapshots.py
```
Root notified that both paths are frozen for independent review. No shared source
changes or fixture-import changes. No other task-owned handle remains live besides33216.

## Frozen full-module GREEN

Prescribed full module33216/3ef754 →e91566 terminal exit0:
**31passed,1warning in458.73s (0:07:38)**. Warning remains the inherited LangGraph
allowed_objects pending deprecation; no failures or source/test edits during run.
Final strict34741/1e4e2d printed `Success: no issues found in 1 source file` plus
unused LocalAuthentication config note; poll74d01a confirmed terminal exit0.

Next exact required combined gate started only after33216 terminal:
```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_snapshots.py tests/integration/storage/test_owner_approval_evidence_producers.py -q --tb=short
```
Its session/terminal evidence follows. Root and independent reviewer have frozen
source20a372fd/test5a6fbbcb; no edits are permitted during that review/test window.

## Final combined GREEN / SQL lane released

Exact combined command above:44828/205089 →607d1c terminal exit0. Complete final
output:
```text
........                                                               [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17
  /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17: LangChainPendingDeprecationWarning: The default value of `allowed_objects` will change in a future version. Pass an explicit value (e.g., allowed_objects='messages' or allowed_objects='core') to suppress this warning.
    from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
82 passed, 1 warning in 300.67s (0:05:00)
```

All task-owned handles are terminal (RED93191, focused empty71648, initial strict83551,
initial full1922, strict40543, corrected capacity72956, final full33216, final
strict34741, combined44828). No nested unconsumed exec cell remains. Every exec
response was printed immediately; the one initial large SQL diagnostic truncation
is explicitly recorded above. Root acknowledged heavy SQL lane release. No new
tests or source changes planned.

Self-review against brief: selectors retain all household candidates regardless of
status/kind/expiry/legacy marker, and fail combined candidate/envelope overflow.
Source memory version is read, not substituted. Fixed SELECT lists and parameterized
128-ID batches transfer only immutable scalar tuples; no body/decrypt/auth/JSON,
clock sampling, transaction management, or callbacks inside selectors. Stage2
unions proposal and authenticated exact IDs with all reached prepared/claim refs;
wrong links survive to strict conversion/full verification. Per-table identity
dedup and global evidence+support count remain distinct; keyset progression over
full duplicate pages is now exercised with exact capacity then an unseen row.
Enrollment uses exact signed ID plus all create-grant matches and LEFT subject
join; cancellation does not invent creation-grant equality. Canonical timestamps
and UUIDs reject invalid/alternate storage; actor generation has no JS-safe cap.
Actual UoW rollback restoration and SQL-observer positive controls passed. Empty,
mixed, wrong-link, purged-support, schema rejection, all-kind and capacity witnesses
all passed on frozen files. Request staging compatibility also passed.

Preserved limits: selectors are not full history authentication or public owner
authorization; the pure boundary/reader own those. Capacity clones are signed
metadata fixtures, not reloadable private action bodies. Shared-grant enrollment
duplicate-page case is selector-only, NOT successful history/provider proof.
Wholly detached envelopes lacking a household cannot be inventoried keylessly.
No new writer/provider, grant authority, mutation, retention or endpoint behavior
is delivered here. Root separately identified a future C2 commitment-comparison/
known-key correction; these results cover frozen C2 781ddfaa/domain7e37c810 and
must not be represented as verification of its later corrected bytes. Root owns
fresh dependency integration gates and final acceptance. Selector/test stay frozen.
