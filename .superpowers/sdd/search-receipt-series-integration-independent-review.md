# Receipt-series integration — independent source review

Spec verdict: **PASS for the frozen eight-path implementation**.

Quality verdict: **PASS; no actionable source defect identified**.

This is an independent SOURCE-ONLY review, not full receipt activation acceptance.
Compared all seven existing paths to `receipt-series-integration-before/` and
read the new probe, approved proposal sections 2–4, custody correction and release
brief. The first-five review is carried forward with a fresh final hash check;
the final signing read change was independently inspected. Read the full bridge
delta/new helper and caller bodies, parent extension and complete child source,
plus actual series close/finish, status weak-finish, database-finalizer and sidecar
authentication semantics. No source was authored by this reviewer. No Python,
imports, runtime, lint, formatting, Git or network operations were performed.

## Findings and concrete evidence

No blocking or nonblocking source finding in this freeze.

### Custody plumbing and complete passive audit

The five upstream files retain keyword-only `None` defaults and explicit
`is None` selection. Setup provider-review/index originals are separated from
operation originals. `_route`'s existing default-only transfer avoids duplicate
shared insertion when the explicit retaining factory is used. Both provider-call
and redaction repositories receive that same factory. `_attempt` and `_stores`
keep their original single shared append before entry and separate local lists.
All unrelated SQL, signing, acknowledgment, settlement and branch oracles remain
unchanged. Final signing `_assert_bound:275` now selects the explicit factory;
the raw-read bypass was deliberately present only for the preceding RED stage.

In `test_search_status_bridge_transactions.py`:

- `_receipt_owner:166` creates the actual qualified series with the original
  database factory/process binding, shares the exact originals list, resolves
  from real session admission, enters inline, and calls sticky `series.close`
  with the actual primary. No manual admission/retirement or proxy replaces it.
- `_receipt_entry_audit:404` observes actual entry before delegating saved native
  `__aenter__`. It neither allocates nor appends into custody. Each observed
  original is exact-once in operation OR setup custody, never both; setup belongs
  to the selected turn, engine identity is real and entry has not yet occurred.
  Scoped stage wrappers delegate the existing helpers/repositories and restore
  stage state in finally; candidate observation remains passive.
- `_assert_receipt_entry_audit:377` checks all seventeen observed stages, unique
  original identities, both actual repository factory identities, route-local
  count one and store-local count two with exact stage-to-original correspondence.
  It requires no invented redaction write: this succeeded chain constructs the
  real redaction repository but does not call `record`. This matches the inspected
  repository path, rather than manufacturing a new allocation to fill an audit.
- `_receipt_cursor:631` supplies the existing tenth captured `subject`, explicit
  setup/operation factories and genuine `_validated`/store/prepare/record/bound
  chain. Original receipt revision 6, answered/validation state, candidate source
  and terminal receipt identity assertions remain. Every actual failed original
  drainage error is appended to DB custody, preserving the primary and note.
- Later candidate/snapshot/rejected-bind/stale-permit originals are retained by
  `dependencies.original_factory` and checked with `_assert_receipt_original:347`
  before entry/use. These are not falsely attributed to the cursor-only audit.
  No database factory replacement, delayed repair of custody or deduplication
  is used. Default caller behavior/counts remain unchanged by source inspection;
  their compatibility gates are still required runtime evidence.

### All six callers and eight cases

The async owner/required dependency contracts migrate coherently; no old
synchronous tuple-unpacking caller or old `_receipt_sources` invocation remains.
Every begun receipt record uses the selected actual context and is attached to
that turn. Mechanics-only helpers and unrelated caller bodies are unchanged.

- First finish (`906`) preserves exact completion permit fields, one-shot finish,
  wrong-task bind/ack/retry refusals, rollback/retry/commit, pending replacement,
  old-owner/start rejection and durable equality. `_open_replacement:228` uses
  genuine manager finish/open, while `_assert_pending_receipt_replacement:329`
  checks the exact refusal and unchanged slot/permit/cursor/source/preparation.
- Weak owner (`1725`) constructs no initial turn outside the actual child. That
  child opens/prepares/begins, produces a genuine signed receipt and SQL snapshot,
  obtains the actual pending finish permit/weak task identity, and finishes its
  real manager turn before returning. Only record/permit/plain snapshot are saved;
  the caller is not put into cleanup-task custody. Await/delete/loop-turn/GC and
  both weak-reference checks remain. Exact same-permit bind/ack/retry refusals,
  genuinely closed rejected-bind original and replacement refusal are preserved.
  This tests actual weak finish ownership, not a collectible receipt-free task.
- Finish failure (`1792`) preserves the exact injected original error identity
  and absence of completion permit, restores the scoped seam, then requires
  genuine manager finish and pending replacement with unchanged durable sources.
- Late cause generation (`1829`, before/after) preserves real worker claim/event
  timing, acknowledgment generation, required follow-up revision, applied scopes,
  source preservation and finish completion. Scope/generation refusal (`1940`,
  two cases) retains distinct conditions, no completion permit, released lease
  and pending replacement. Actual cleanup owner tasks are retained, their
  `_Result.error` inspected, and actual manager task results must succeed; an
  unexpected native failure is not suppressed or recast as cleanup proof.
- Turnover (`2007`) keeps four genuine receipt/completion cycles plus a fifth
  prepared turn, all retired-slot field assertions, stale reservation/start
  permit rejection, distinct captures/subjects, common roots and every historical
  authenticated snapshot. Manual tracker retirement and synthetic replacement
  admission are replaced by the real series lifecycle, not by asserted flags.

`_receipt_sources:267` preserves complete receipt/current/index SQL and adds all
twelve explicit sidecar columns. Actual repository `require` authenticates key,
turn, admitted time and HMAC inside the native worker; captured subject/generation/
profile/epoch are compared there and only plain values return. Historical rows
remain tested after replacement and turnover. `_receipt_apply_candidate:247`
continues the explicitly probe-only cursor mechanism: it does not claim durable
SQL cleanup. No fabricated receipt or route candidate substitutes for signing.

### Genuine source-linked fault and exact process boundary

The new child (`search_capture_series_receipt_fault_probe.py:46–83`) arms only
around actual signed verification after the receipt is committed/revision 6.
The complete audit verifies custody before delegating to the child's own target
entry observer. Saved real entry/read/rollback/close/unlock run; only the selected
original's `_release_result_sources_after_unlock` raises the exact sentinel.
Other releases delegate. Assertions require cleared sync/lock, actual owning task
and native rolled-back state, not forged transaction or cleanup flags.

Child `105–167` requires full observed audit coverage and exact-once target
retention, original exit-incomplete/terminal-release-incomplete, no finish task,
no body/session release, open series custody, and error order sentinel then actual
`search_capture_fixture_original_pending`. The original primary and real notes
remain. Outside the primary handler, the genuine DB finalizer must raise that
identical first sentinel; engine/pool/factory/process lease/epoch, registration,
original custody and incomplete outcome are rechecked. Restoring patches is not
used to recover/clear/reclose/release held roots.

Parent extension (`test_search_capture_series_fixture_faults.py:67–108`) leaves
the old seven-scenario test unchanged. It uses the current interpreter with `-B`,
absolute PYTHONPATH, repo cwd and inherited process group, preserves stderr,
requires exact normally reaped PID/zero exit and scenario/PID/PGID JSON, and checks
the retained scratch DB. Forty-second timeout plus five-second kill/reap is always
failure. Child success is emitted only after assertions; retained roots survive
until ordinary process exit. No successful cleanup is inferred from containment.

## ROOT-reported runtime evidence and acceptance limits

- Required RED `97e38d`, session `74816`: exit 1, one failure in 3.43 seconds.
  Actual committed revision 6 reached signing verification and failed before
  native entry with `('receipt custody before entry', 'signed_verification', 0, 0)`.
  This is the intended custody failure, not an earlier signature/lifecycle error.
- ROOT then changed only the final signing read factory-selection expression.
  GREEN `9e18b8`, session `92072`: exit 0, one pass in 3.30 seconds, including the
  exact sentinel/real finalizer refusal/normal child boundary asserted by source.
- ROOT reported whole-eight pre-RED format/lint PASS. At review completion the
  first-finish/authentic-weak two-node gate was running; no outcome is assumed.

These are ROOT-reported results, not runs by this reviewer. Full eight receipt
cases, authentic weak completion, old seven fault cases, upstream default/count
compatibility and broader frozen gates remain ROOT acceptance responsibilities.
If real manager failure/scope/generation execution raises SafetyBlockedError,
the approved negative containment conversion is required; these source oracles
must not be weakened. No broad receipt activation is inferred from one GREEN.

## Frozen SHA-256

| Final reviewed path | SHA-256 |
| --- | --- |
| `tests/fixtures/search_status_owned.py` | `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0` |
| `tests/integration/search/test_search_status_budget_writes.py` | `2d2aaf4acc28efd112ac40a46aeb7d485ce22c60038fe78a3a0535df61d989ba` |
| `tests/integration/search/test_search_status_route_writes.py` | `cd6e44037534521a2a4e4fb801122e08a0fa4e3e1561a86031b8338592b9eb43` |
| `tests/integration/search/test_search_status_validation_transitions.py` | `a4f1a062fc07d8e140cacbb64b9b789103cd38fefafdcc2a33b2af513b388515` |
| `tests/integration/search/test_search_status_receipt_signing.py` | `3e15c6d597b5acd933a7e81a808283adec45cc89496d68e50fd5d55cdc128c51` |
| `tests/integration/search/test_search_status_bridge_transactions.py` | `501837f9799cf4ab21452e9542c1ae7725e8369944a7c9c6914313c2ad530e41` |
| `tests/fixtures/search_capture_series_receipt_fault_probe.py` | `093dfc1b987a3bc5278c5683c643bf3304493a9f1634de1501d3330bd82f6b2b` |
| `tests/integration/search/test_search_capture_series_fixture_faults.py` | `798ab786e1d209f1de6882ba05fc32b787f213902b4ec9db38e5e7c2fc961c69` |
| Unchanged capture/series helper | `a80e9f94b55926692d0b05f18d44e9b1ea7e3fe47535c4d0853d1489f4d6182b` |

The first-five beforeimage hashes are recorded in the plumbing review. The
bridge beforeimage is `ca121dd27ca9d49f97e59c5246542b7c94f63984b79b20799aac20962c94dbdd`;
parent beforeimage is `124110db7f6f1389b285cbebaa47d39233475da864adabc03e2d59cac8a78ae3`.
The new probe had no beforeimage. Final signing supersedes deliberate pre-RED
`b2b63625cfd6a15210804bbcae8d8ee33e9e9d98bbf5f786f5e778f186ca33f1`.
