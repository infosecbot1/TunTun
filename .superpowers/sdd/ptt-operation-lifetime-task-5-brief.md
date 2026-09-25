### Task 5: Actual factory/callers and connected acceptance

**Files:** Modify `apps/core/src/tuntun_core/adapters/openai/poc_voice.py`,
`apps/core/src/tuntun_core/adapters/reachy/production_ptt.py`,
`apps/core/src/tuntun_core/services/poc/live_voice_turn.py`,
`apps/core/src/tuntun_core/bootstrap/live_voice.py`;
`tests/unit/poc/test_openai_poc_voice.py`,
`tests/unit/poc/test_reachy_a05_talk_runtime.py`,
`tests/unit/poc/test_live_voice_turn.py`,
`tests/integration/test_installed_guest_ptt_offline.py` and
`tests/integration/test_managed_reachy_ptt_cleanup.py` and
`tests/integration/test_live_voice_sql_sessions.py` where required.
Root owns spec/plan/checkpoint/reviews/verification/progress/handoff records.
**Report:** `.superpowers/sdd/ptt-operation-lifetime-task-5-report.md`.
**Consumes:** all frozen APIs above.
**Produces:** `ReachyLiveVoiceTurn.execution: PttExecutionPhase | None = None`,
actual installed phase and both real guard capability identities.

- [ ] RED real factory enters ownership before client construction, carries exact
  capability through pipeline/supervisor and blocks real session release during
  final transport close. Use actual production tracker for both native/None paths,
  not a substitute finalizer mock. Capture lost-owner factory-return failure.
- [ ] After validated sessions.open, require exact active binding and construct
  phase before client allocation. Install transport, forward attachments into
  pipeline, call ready and return phase. Preserve explicit legacy None tracking.
  On client wrapping failure fault; phase close/body exit precedes _cancel_open.
- [ ] Forward synchronous cleanup registration through actual SqlGuestVoiceSessions
  to its real SessionManager for the exact currently owned durable turn. Preserve
  opaque binding validation; terminal/foreign wrapper cannot register against a
  different active turn. Actual installed RED established the missing method;
  verify real SQL wrapper scope and both installed guest cases after repair.
- [ ] Both real runners call begin immediately after candidate acceptance and
  pass execution to supervisor. In finally always run existing remaining cleanup:

  ```python
  outcome, failure = await _close_live_voice_execution(live_voice, outcome, failure)
  cleanup_error, cleanup_cancellation = await _run_turn_cleanup_uninterrupted(
      live_voice=live_voice,
      outcome=outcome if failure is None else None,
      bridge=bridge,
      safety_binding=safety_binding,
      safety_binding_entered=safety_binding_entered,
  )
  ```

  This is the production caller's existing-variable shape; preserve its following
  concrete error aggregation. One private helper in production_ptt.py performs
  the same-task close and report/outcome/error fold, and poc_voice.py imports it
  alongside its existing Reachy turn DTO dependency. No new cleanup Task. In the
  simulated caller pass its `lease` variable and preserve existing finalize/
  bridge-close blocks. None-phase returns the original outcome/failure unchanged.
  Preserve first failure/cancellation identity, normalize only COMPLETED after
  observed seal, and ensure diagnostic annotation cannot throw before remaining
  cleanup (including factory failure before _cancel_open). This minor internal
  consolidation resolves the review's plan-mandated duplication under the user's
  standing small-design approval; it does not change external behavior/authority.
  Move real transport closure out of tracked finalizer; require_closed, choose
  finish only for completed/proven/unsealed/no-error/no-cancellation, else cancel.
  Session retry does not reclose transport. Normalize only COMPLETED to CANCELLED
  for seal before disposal. Production separate cleanup Task remains unretained.
- [ ] Verify clock/constructor/bridge-spawn failures, cancellation before bind,
  transport close repeated cancellation/factory failure, separate finalizer,
  final ACK/seal race and all installed fixture owner teardown before loop exit.
  Keep original successful guest and delayed-timeout receipt assertions unchanged.
- [ ] Run combined original35-suite receipt/operation gate plus new phase,
  session_deadlines, voice_turn, managed cleanup and simulated voice suites. Save
  unique JUnit, compare all original914 case IDs, exact frozen hashes, Ruff/format
  all scoped Python and strict changed-source mypy/full diffcheck. Obtain task
  and fresh final integrated reviews; audit405baseline with only scoped overlaps.
- [ ] Close only verified checkboxes, record source/offline acceptance and remaining
  search/global/privacy/home work. Keep full goal active and Git untouched.

Self-review: all spec sections map to Tasks1–5; methods/types are shared exactly,
no new owner authority or timeout. Connected acceptance cannot be inferred from
Task1 utility or an isolated successful turn. Use actual callbacks/Tasks and
Events for temporal claims; tests clean up owners before event-loop shutdown.
