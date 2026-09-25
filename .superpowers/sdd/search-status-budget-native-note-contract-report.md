# Native UoW secondary notes — bounded source diagnosis

2026-09-23. SOURCE ONLY. No Python, SQL, imports, collection, static checks,
runtime, Git, install, network, credentials, device or cleanup operations were
performed. Only this new report is owned/edited. Existing contracts, source and
tests remain unchanged. The budget writer retains sole Python/SQL authority.
Using-superpowers was read (its dispatched-subagent exclusion applies), and
systematic-debugging was used for source-level cause/path analysis. Runtime
reproduction and any correction are future separately authorized work.

All references below are repository-relative to
`Project_TunTun/.worktrees/live-cloud-production-composition` and are exact
source line anchors observed during this diagnosis. The budget writer is active,
so its production/test line numbers are observations, not a frozen package claim.

## 1. Decision and exact contract scope

The actual budget failure paths can retain unsafe secondary exception text in
notes even though the budget shell itself adds opaque notes. This is a concrete
gap against the current budget brief's safe-secondary-note requirement when
exercised through the required genuine original UoW. A shell-only safe-note test
cannot discharge that requirement. There is no evidence that the previously
accepted transaction-outcome feature promised to sanitize native exception notes.
These are different conclusions, not a reason to waive the current requirement.

Evidence:

- `.superpowers/sdd/search-status-budget-writer-implementation-brief.md:178–189`
  requires preserving primary exception/cancellation when exit or acknowledgment
  fails, adding **only safe secondary notes**, using the genuine original UoW,
  retaining unresolved state and original-task recovery. The brief provides no
  exception for notes emitted by that original during the shell's exit.
- That brief at `:22–30` and `:256` also freezes the original UoW and excludes
  cleanup redesign from this writer's authority. Scope exclusion is not evidence
  that unsafe inherited notes meet the stated behavior.
- `.superpowers/sdd/search-status-budget-shell-tests-preparation-brief.md:42–50`
  repeats safe notes plus genuine recovery. The preparation report at `:69–76`
  explicitly limits its assertion to shell-added notes. Root handoff at
  `.superpowers/sdd/search-status-budget-shell-tests-root-handoff.md:30–34`
  retains this limitation, explicitly waives nothing and reserves adjudication.
- `.superpowers/sdd/search-status-source-writer-interface-report.md:118–151`
  requires primary-preserving original-UoW exit/ack and retained unresolved state;
  it does not define a native exception-note sanitization format. Its root
  adjudication at `search-status-source-writer-interface-root-adjudication.md:35–38`
  adopts original owner commit/exit/ack and primary preservation.
- `.superpowers/sdd/transaction-outcome-contract.md:17–20,50–51` makes the
  **TransactionOutcome observation value** content-free; `:63–64` expressly
  preserves existing exception/cleanup behavior. `:74–92` defines outcome and
  ownership retention, not note content. The accepted root report
  `transaction-outcome-root-acceptance.md:22–34` describes that same bounded
  guarantee. Its prior clean review is not proof of a broader note guarantee.

Recommended disposition: continue independent budget implementation/testing and
freeze its evidence honestly, but hold final acceptance of its safe-note behavior
until a separately scoped native-note correction and genuine integrated evidence
exist. A narrow native correction suffices; no redesign of accounting, ownership,
retry, cleanup sequencing, outcome observation or policy is needed. This report
does not authorize that correction or alter the writer's existing file boundary.

## 2. Exact cause and affected flows

Two helpers, not just the sync helper, format arbitrary secondary payload text:

- `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py:23–28` calls
  `primary.add_note` with action, exception class name **and cleanup_error text**.
- `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py:39–46`
  independently does the same. Fixing only the synchronous helper is incomplete.

Formatting invokes the secondary exception's string conversion. In addition to
copying its payload into a note, a failing custom string conversion can interrupt
the intended primary-preserving cleanup path. This is a source-derived risk, not
a reproduced failure. Neither helper validates secondary content as safe.

| Actual path | Native note attachment | Budget consequence |
| --- | --- | --- |
| BEGIN/retry-sleeper error then connection close error | Sync `:105–113` | Entry can return the original failure already carrying secondary text before the budget shell marks `entered=True`. |
| Callback/bind/commit error or cancellation, then rollback or connection close error | Sync `_terminate`, `:174–198` | The shell passes its exact primary into native exit; sync adds payload to that same object. Successful later original close does not remove the note. |
| No body primary, rollback error then close error | Sync `:179–194` | Rollback becomes primary and close text is appended. A lone close failure is primary, not a secondary-note case. |
| Owner cancellation while a genuine source/commit/read worker also fails | Async `_terminal_call`, `:157–182` | Worker error text is appended to cancellation before exit begins; opaque shell notes cannot undo it. |
| Boundary rejection or retention rejection with concurrent cancellation | Async `:170–176,188–194` | Cancellation payload is secondary note content on the selected rejection. Existing precedence/quarantine must stay unchanged. |
| Native sync exit raises separately from body primary; async owner/result-source release fails | Async `_finish_exit`, `:295–318` | Async helper adds secondary close/release text independently of the sync helper. |
| Original `aclose` fails and ownership release also fails | Async `:428–449` | Async close primary can carry another native secondary payload. Recovery authority remains the same original task. |

The shared async helper also serves `run_exclusive_sync` at `:644–653`; removing
payload in the helper necessarily changes its secondary note format too. That is
the same correction surface, not a new budget/exclusive-execution redesign.

Actual budget writer shell: `apps/core/src/tuntun_core/services/budget/guard.py:564–609`
captures primary, passes it into `original.__aexit__`, then attempts the same
original's close and acknowledgment. Its own additions at `:590,599,607` are fixed
strings. Native exit can mutate primary.__notes__ and return normally, so the
shell's `except` need never run for the unsafe note to survive.

The committed read shell at `guard.py:696–729` repeats the relevant native
entry/run/exit/close behavior. Cancellation plus failing driver close there can
attach text to cancellation while the original committed write acknowledgment
remains intact. Note safety and transaction correctness are independent checks.

This diagnosis is restricted to secondary notes added by these cleanup helpers.
It does not claim that primary exception messages, pre-existing notes, causes,
tracebacks or API/log publication are sanitized, or that any actual private data
was disclosed. Those are not established by the inspected contract/source.

## 3. Existing evidence and minimal real test seams

Prepared budget tests are source-only evidence at their handoff, not a passed
gate. `tests/integration/search/test_search_status_budget_shell.py:256–285`
calls the real async exit and then raises its secondary sentinel. Its absence
assertion exercises shell-added notes without forcing a native cleanup failure.
The actual driver-close fault at `:368–383` and committed-read cancellation plus
driver close fault at `:592–619` reach native note paths but do not assert the
absence of secondary message text. These are direct integration seams to extend.

Storage tests already exercise the real adapters but several explicitly require
the old payload format:

- `tests/integration/storage/test_transactions.py:323–392,413–435`: scripted
  connection failures execute actual UnitOfWork entry/rollback/close logic;
  `:340,362,384–385,428–429` expect close/rollback message substrings.
- `tests/integration/storage/test_async_transactions.py:671–720,1149–1177,1232–1279`
  cover original primary through async exit/entry failure and same-owner recovery;
  `:705,1174,1265` expect secondary message substrings.
- That file at `:1429–1468` uses actual async ownership release failure and close
  retry; `:1455` expects its message. At `:2449` an existing quarantine/cancellation
  assertion expects `CancelledError` in the note; preserve the behavioral proof
  with an opaque stage assertion if the selected note format omits class names.
- `tests/integration/storage/test_transaction_outcomes.py:517–575` gates genuine
  driver commit, cancels its owning task, and tests unknown through actual exit;
  `:559–562` currently expects the driver's message in cancellation notes.
  `:581–649` separately provides real owner/result-source release recovery seams.

Smallest sufficient follow-on scope:

1. Change only the two native `_record_cleanup_failure` implementations' note
   construction. Prefer the existing fixed prefix plus the caller-owned action
   label; all current actions at the cited call sites are literals. Do not embed
   secondary message/repr/args or stringify it. A content-free note retains the
   fact and stage of failure. Type-only text would remove the reported message
   leak, but fixed stage text avoids needing class-name content as a safety claim.
   Keep all cleanup/outcome/lock/task/retry control flow and exception precedence.
   Use the base exception note operation to avoid invoking an overridden
   `primary.add_note` hook while preserving the selected primary; this is within
   the same two tiny helper bodies, not a new exception framework.
2. Replace existing secondary-message expectations with the chosen exact opaque
   stage notes AND a unique secondary-secret absence assertion. Retain all primary
   identity, cancellation, close counts, lock/outcome and original-task recovery
   assertions. Add one secondary exception with failing/counting `__str__` to a
   real native cleanup path to prove note creation does not call it. A direct
   helper-only unit test cannot substitute for the real adapter paths above.
3. Extend budget native driver-close cases: primary write failure/cancellation
   plus close fault, and actual committed-read cancellation plus close fault.
   Inspect the entire delivered primary note list for the sentinel; do not
   filter to shell prefixes. Include async worker-error-plus-cancellation and
   release-secondary coverage from the real storage seams so both helpers are
   exercised. Restore negative fault seams before same-task original recovery.
   Unknown must remain unknown; no fabricated transaction observation, source,
   candidate, rollback proof, successful cleanup or new recovery owner.
4. The runtime owner must obtain genuine RED against current helpers, then GREEN
   after correction, and regress the three storage transaction suites plus
   budget shell/integration gates and applicable statics. Preserve cancellation
   barriers and finally-drained tasks. This report ran none of those commands.

Updating old assertions is an explicit, reviewable note-format change; deleting
those tests or retaining payload merely to satisfy them would leave the gap.
Do not strip/scrub all notes at the budget layer: that misses native paths before
the shell and would mutate unrelated primary diagnostics. Correct the source of
these new secondary notes instead.

## 4. Frozen source observations

SHA256 read without importing or executing repository code:

| Inspected file | SHA256 |
| --- | --- |
| `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py` | `1280ff9480dd838fd84d77c179d1556254c12d7f2fdccfebe7d483d3219045cb` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py` | `abd65d2e5e3f08169923e4fe3d96ff1193abf6a59490a037e6240d69795d0968` |
| `.superpowers/sdd/transaction-outcome-contract.md` | `7dcb23158a9af1b8988b2c9a4e5d2a3770290b873860a8c7e15b38e06ca7ed36` |
| `.superpowers/sdd/transaction-outcome-root-acceptance.md` | `e4d03e0611cb6037bda8bbac99426eba47789328a532cf687690e4597347e5d3` |

Report's own final hash is supplied separately at handoff. No original accepted
artifact was changed; no earlier acceptance was retrospectively rewritten.
