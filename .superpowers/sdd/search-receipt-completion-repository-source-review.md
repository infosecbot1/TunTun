# Receipt completion repository and test migration — actual-source review

2026-09-24. Independent source-only review of ROOT's applied repository, reuse
module, three observer edits and direct-answer/ordinary-close migrations.

## Disposition

No concrete P1/P2 finding in this reviewed source. The implementation and migrated
test oracles match the selected live-only design and component plans. This is a
source-review conclusion, not GREEN evidence, production deployment approval,
restart commissioning or a broader persisted-authority/completion claim. ROOT owns
all runtime qualification. No Python edits/imports, tests, collection, lint, Git,
network, native or installed-state operations were performed by this reviewer.
This report is the sole written file.

The assigned repository identity was `4464f0f0`; ROOT announced subsequent
style-only changes while review was active. Review includes the final import order
at repository `45ab85f3` and the reuse module's line wrapping at `f89255e3`.

## Repository proof and write boundary

Reviewed the complete diff from saved repository beforeimage `bea4b008` and the
surrounding current claim/start, household/current/index, source-proof and candidate
paths against repository plan `ece48423` and root adjudication `4b094dec`.

- `search_status_repository.py:1080` reopens the retained route, authenticated
  subject sidecar, financial proof and canonical receipt under the actual claimed
  worker. It binds the original operation/turn/phase/source tuple, receipt metadata,
  retained admission session and process epoch, then compares the canonical
  whole-receipt fingerprint with the supplied genuine witness. It does not create
  a witness, accept a caller hash or refresh authority from SQL.
- The close/completion helper at `:1140` checks the exact permit event/owner,
  expected revision and witness identity, and runs `_coverage`, `_household` and
  `_prove_live_receipt` before its first mutation. Existing `_household` at `:1822`
  proves the household pointer and current/index agreement; it is not bypassed by
  the new branch. The cleanup branch at `:928` still requires a genuine claim and
  an answered/rejected validated receipt; other active transitions remain intact.
- The current and route-index CAS statements preserve phase, turn, receipt,
  reservation, route and admission identity. Each requires one actual affected
  row via `_write_one` (`:1456`). Only completion sets cleanup=true; both advance
  the same exact revision. Postwrite proof rereads compare against the **same**
  immutable witness before recording the candidate. The repository neither commits
  nor acknowledges, retires, retries or repairs the original.
- Start at `:423` preserves all existing process/current-subject freshness,
  UUID-uniqueness, retained-index/source, absent new-turn receipt and exhaustion
  checks. `_prove_completed_predecessor` at `:383` requires the genuine pinned A
  proof, exact final cursor and watermark, terminal receipt/cleanup=true and B's
  admission not preceding A's final transition. A pinned proof with missing current
  cannot become an empty start.
- Replacement's first write (`:537`) is an exact A-current DELETE. It never deletes
  or rewrites A's index, subject, route, receipt, consume or financial records.
  B's unchanged subject/current inserts and the exact old-pointer/watermark CAS
  (`:584`) occur in the same original. A failed late statement therefore requires
  whole-original rollback; no sequence or pin is deliberately consumed on failure.
- The only repository edits are the planned imports, predecessor helper, three
  start splice sites, close docstring/branch and three receipt helper/writer methods.
  The direct beforeimage diff contains no unrelated active-body, receipt bind/replay,
  selection, route-removal, subject-authority or installation/coverage edits.

The dependency facet was checked at `status_writes.py:1847`: it returns only the
actual start permit's pinned predecessor after authentic worker/attempt checks.
The admission boundary at `:1306` transfers only an adjacent same-household proof
and clears the prior slot's copy. No repository lookup reconstructs missing proof.
Thus empty-household starts remain possible, adjacent same-household replacement is
the new capability, and X/Y/X or a fresh graph cannot use SQL cleanup as authority.
These are deliberately bounded semantics, not a solution for historical restart.

## Applied reuse tests and observers

Read the entire actual reuse module and compared it with the complete reviewed
module in plan `c10be4d5`; differences are formatting and equivalent split string
literals, not changed selectors, assertions, mutations or fault outcomes.

- The adjacent tests (`test_search_status_receipt_reuse.py:365`, `:381`) use the
  same actual handoff/bridge/repository/capture series, genuine B subject/session
  preparation and genuine signed receipt producer. They compare A's exact index,
  subject, receipt, route, reservation, provider call, ledger, consume-idempotency
  and budget-turn rows. Start snapshots allow only current/pointer/new-sidecar
  changes and verify the precise new B key, revision0, empty sources and sequence+1.
  Full A/B receipts retain two indices and two financial/subject records.
- The five rollback selectors (`:437`) exercise the real A DELETE, B subject/current
  insert, pointer CAS or delivered-worker failure. They assert exact error identity
  or category/message, real rolled-back/full-exit state, full SQL restoration and
  identity of the original start token/pin before invoking explicit same-owner retry.
  Scratch trigger removal occurs only after these assertions and cannot substitute
  for native rollback. It changes no row snapshot.
- `_reject_start` (`:527`) observes actual SQL and requires **zero mutation
  statements**, affirmative native rollback and an unchanged full snapshot/pin.
  Canonical one-bit commitment changes are first accepted by the structural verifier,
  so the subsequent rejection specifically exercises the added equality proof.
  Impossible schema corruptions are separately labeled and tested as constraints.
- X/Y/X (`:693`) and a fresh same-epoch graph (`:712`) have no live predecessor and
  reject before writes. The latter explicitly disclaims actual process-restart
  commissioning, correctly limiting the test's evidence.
- The UNKNOWN-start child (`:765`) loses delivery after the real connection commit,
  then checks full native exit, visible committed B SQL, an unchanged live cursor
  and held original/candidate/pin. Actual acknowledgment stays unresolved; retry
  and new-owner acquisition are denied. Capture/database finalizers refuse the
  hold, and strong roots survive normal child exit. No fixture cleanup supplies
  successful recovery before the assertions.

Actual helper diffs contain exactly the three approved observation edits:
`test_search_status_validation_transitions.py:144` accepts the genuine key and its
single caller passes that key; `test_search_status_receipt_signing.py:252` scopes
the retained-index read by household, sequence and operation. `.one()`, current-row
reads, equality checks, native writer paths and signing verification remain strict.
The original P1 multi-index fixture defect is not reintroduced.

## Success migration and strict negative preservation

The answer-path change at `test_search_status_answer_path.py:325` retains the exact
old four assertions/comment in the default unprepared arm. Only captured successes
read completed SQL. The separate probe at `search_answer_direct_capture_probe.py:105`
forwards actual finish/body-finish/bind/writer/ack once, checks the original finishing
task, records actual pre/post SQL revision6→7 and verifies committed/full release
**before** acknowledgment. It checks retirement and settlement at acknowledgment,
after answer return and after ordinary successful database finalization.

The shared nonretirement assertion was relocated, not made optional for negatives:
`:462` requires nonretired/nonempty cursor, live start, no finish owner, cleanup=false
and no completion evidence. Its original error identity, held session/tracker,
cleanup-owner/settlement and same-finalizer-error checks remain. `_probe` calls this
strict validator both before and after refused negative database finalization.
Only the three success scenarios install the completion observer. No negative body,
scenario ID or original native-task/custody observer was replaced.

Ordinary-close migration changes only the obsolete terminal cursor assertion and
adds retired-slot plus real SQL current/index revision8 checks
(`test_search_receipts.py:551`). Existing retained receipt, canonical source and
financial assertions remain. It does not call `_pending` on a retired slot or
weaken the bridge's current-slot guard.

Independently hashed all five supplied narrow-inverse files and their saved
beforeimages; each pair matches exactly. Direct current-to-beforeimage diffs were
also inspected, so this is not merely trust in preconstructed inverse files:

| Beforeimage / matching inverse | SHA-256 |
| --- | --- |
| `test_search_status_answer_path.py` | `a30d7007e054ae498408aa4f833e4f5b3486167d39eeaa54e12607be2507de8a` |
| `search_answer_direct_capture_probe.py` | `2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934` |
| `test_search_receipts.py` | `348d63e73fefdb5c5b98bf2a65df193577ab5257ed7fd327eed2597610915b25` |
| `test_search_status_validation_transitions.py` | `a4f1a062fc07d8e140cacbb64b9b789103cd38fefafdcc2a33b2af513b388515` |
| `test_search_status_receipt_signing.py` | `3e15c6d597b5acd933a7e81a808283adec45cc89496d68e50fd5d55cdc128c51` |

The untouched capture observer, answer fixture and answer-component test hashes
still match their plan beforeimages (`580c9d93`, `28668eec`, `db705af0`).

## Reviewed final source identities

Paths below are relative to the worktree. Source hashes are not runtime evidence.

```text
45ab85f3adc1f058fef34aa609bc68c7855485875364315733d3abed140406a8  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
f89255e36e4eea8d016fed86e294246a5f5cd374f29b0474c0b551131b468998  tests/integration/search/test_search_status_receipt_reuse.py
1649e23ddf5b7830f810a184e9ed2110096e4dd07598850659720494951cdf33  tests/integration/search/test_search_status_answer_path.py
628519c372b45156f4a1fe2d909461107f948029db4ef8e0cd578dc087a1ec44  tests/fixtures/search_answer_direct_capture_probe.py
c91ab2299130e1b6cb4eb2d6caf8337c0b7db2d7e04f20ebec2f147eb473d59d  tests/integration/search/test_search_receipts.py
8799cde01130cc6d3f729f0aead64fd9f76877536d8573a77418c1df2a3c8fff  tests/integration/search/test_search_status_validation_transitions.py
4dc5bdf52aa5084c64cc3c171ec9b50c9384e634700823ce0eb504b396026016  tests/integration/search/test_search_status_receipt_signing.py
ece48423245053ed19afc2b99706c5c50c49d97402cb6b9e119dc21fbb1434f7  .superpowers/sdd/search-receipt-completion-repository-plan.md
c10be4d5c644ab08e7fd7081322b909a99d8e72f54e21eda809d58d53bdabf51  .superpowers/sdd/search-receipt-completion-reuse-tests-plan.md
c5ed56560ed3565fca735998ac575a9210df104f052e1a0e902b93675888771b  .superpowers/sdd/search-receipt-completion-answer-migration-plan.md
```

The reviewed source is ready for ROOT's existing finite runtime and integration
gates. Actual GREEN counts, negative preservation runs, held-child normal exits and
native fault coverage must come from ROOT's terminal evidence, not this report.

## Unit-interface compatibility extension

2026-09-24. Reviewed the complete bounded unit-interface plan `8ec15514`, the
direct saved-beforeimage diff and the relevant old/current production declarations.
The unit module changed from
`a11ac7f372aa7108af6bf1f2c0a82cdfe6ed9ea15f95c013afcf8b7fd75c4352` to
`df1cf315abb8b1b0d76007f529974b6117d532e2c8ff6953a74d401de668a0f9` with **exactly
seven added string entries in two closed allowlists**, and no other diff:

- Start-field tuple: `_subject`, `_predecessor`.
- Worker-method set: `require_start_process`, `subject_for_start`,
  `_record_inserted_receipt`, `receipt_witness`, `start_predecessor`.

The preexisting/new classification is correct. Saved production beforeimage
`b20942e1` already declares `_subject` at line89 and the process/subject facet
methods at lines980/985. It contains none of the four added predecessor/receipt
witness interfaces; those are present in current production at lines120 and
1039–1055. The three preexisting omissions must not be attributed to this receipt
completion change.

The live unit source retains strict tuple equality for the ten start fields and
strict set equality for the fourteen facet callables. Mutation/source/candidate
field tuples, frozen/slotted/no-dict/no-post-init checks, opaque constructor and
real-start `FrozenInstanceError` checks remain unchanged. The forbidden
`make_lifecycle_permit`, `make_restart_permit` and `pre_cancel` assertions remain
unconditional. No import, helper, forbidden writer/factory or production edit is
part of this compatibility correction.

No P1/P2 finding in this seven-entry source delta. ROOT's reported two-failure,
ten-pass baseline and subsequent requalification are separate runtime evidence;
this extension neither reruns nor claims their results. Only this Markdown report
was appended, with no Python/runtime/Git operations.
