# Direct storage restore continuity — independent task review

## Verdicts

- **Spec compliance: Compliant.** The frozen five-path delta implements the direct CLI checkpoint and ROOT's corrections without changing accepted native authority, quarantine, managed ownership, or diagnostic guards.
- **Code quality: Approved.** No actionable finding was identified in the reviewed scope. Final acceptance and the independent runtime gate remain ROOT-owned.

## Scope and evidence

Read the complete `direct-restore-continuity-task-brief.md`, including ROOT corrections, and `direct-restore-runtime-source-audit.md`. Compared the three production files and existing test to their saved `direct-restore-continuity-task-before/` beforeimages, read the complete new test, and then reviewed the frozen `direct-restore-continuity-task-review.diff`, task report, and complete raw terminal JSON. The frozen delta supersedes the provisional source observations; its differences from the prepared source are the reported nonbehavioral lint/format corrections.

This is independent of the direct implementation author. No runtime, imports, interpreters, linters, formatters, Git operations, code/test edits, external/installed activity, or delegation were performed. This file is the only write. ROOT supplied the matching current-five-file hash confirmation; hashes were not independently recomputed here.

## Findings

None. No Critical, Important, or Minor correction is requested for this task delta.

## Requirements and quality assessment

- `restore_ownership.py:129` adds only the approved optional `finish_scope` validation and callback to the accepted managed wrapper. At line 229, local cleanup occurs after projection terminal/outcome checking and before ownership-context exit, failure classification, and holder/state retirement. The callback is skipped for retained publisher/projection terminal quarantine. Managed callers omit it and retain their shared factory.
- `restore_ownership.py:262` builds the synchronous boundary around the existing wrapper. It rejects an existing event loop before engine creation; handles factory-constructor failure by disposing the engine and preserving the original exception; issues publication through `run_exclusive_sync(..., _publisher_lease=...)`; and marks publication complete only after the callback returns. Factory close precedes engine disposal, with first-error preservation through the accepted guarded `_preserve` helper. The B904 suppression preserves that deliberate error identity rather than changing chaining semantics.
- `probe.py:29` uses the accepted `owned_connection(path=..., key=...)` scope. The probe payload, identity revalidation, and integrity query remain unchanged. Direct source and staging probes therefore run under the same issued worker invocation; standalone probes use accepted private unscoped retention. No alternate close algorithm, inferred capture, or unknown-worker cleanup is introduced.
- `storage_probe.py:251` keeps the CLI-facing function and passes the configured database/key plus a fresh operation UUID to the synchronous wrapper. The former file-mechanics body is preserved under its locked name. At line 320, the pending check is the first exception action, before any staging, target, or rollback pathname cleanup; ordinary descriptor cleanup remains in the unchanged outer `finally`.
- The new real suite checks restored SQL content and actual `closed_restore`/fence operation identity, source immutability, local factory/engine cleanup order while the installation lease remains held, post-publication projection failure, exact source/staging native retention and three retries, standalone creator-thread cleanup, cleanup/constructor error precedence, and event-loop rejection. Quarantined fixture cleanup uses the original creator executor and keeps production quarantine/retention records intact.
- The legacy compatibility fixture is explicitly requested by exactly eleven byte-oriented restore tests and is not autouse. Those test bodies are unchanged. The new real suite does not consume the bypass; its actual SQL closure assertion would detect replacing real projection with the file-only stub.
- No lifecycle, previous-release rollback, fresh-Mac, startup, migration, ownership-store, managed switcher, or installer producer/failure path appears in the frozen scope. The accepted nonthrowing diagnostic-note guards and generic spelling remain intact.

## Verification assessment and limitations

The raw evidence contains a meaningful baseline failure: the existing CLI returned success, then `OwnershipStore.require_fenced()` raised `ownership_closure_unconfirmed`. The same node subsequently passed. Final supplied terminal outputs show:

- 8 direct real cases passing;
- 11 file-mechanics cases passing, with 3 unrelated nodes deselected;
- 3 exact probe/native compatibility cases passing;
- 4 managed default-caller compatibility cases passing;
- Ruff and format checks passing for all five paths;
- strict mypy passing for the three production sources.

The inherited LangChain warning and unused LocalAuthentication mypy configuration note are reported accurately and do not indicate a failure in this delta. The worker's report and explicit ROOT handback identify all worker handles as terminal.

I did not execute the gates or independently verify installed behavior. ROOT's new independent gate, including the accepted malformed-note regressions, was still in progress at dispatch of this final review; no result for it is inferred here. Approval covers synchronous direct storage restore continuity only, not previous-release rollback, installed readiness, whole installation continuity, or Phase 1.
