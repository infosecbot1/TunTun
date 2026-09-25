# Direct answer representatives — independent three-path source review

## Spec verdict: PASS for the corrected four-representative source

Reviewed the complete new probe together with the two frozen body refactors and their full beforeimage diffs under the binding representative brief, then re-read ROOT's narrow native-topology correction and subsequent receipt-source field correction. The body/evidence review remains valid. The original topology finding below and ROOT-discovered field mismatch are closed in source; no outstanding actionable source finding. Runtime qualification remains separate.

### Closed P2 — Initial background inventory omitted join and actual Reachy-stop tasks

`tests/fixtures/search_answer_direct_capture_probe.py:253-254` expects F's entire observed background list to contain only the safety supervisor. Lines `290-292` expect S to contain only that supervisor and reconciliation. These are incompatible with the real coordinator: `_run_cancellation_barrier` retains the safety supervisor (`turn_coordinator.py:684`), always retains a tracked-task join even for an empty task tuple (`:720`), and `_retry_reachy_safety` separately retains the actual stop attempt (`:915`). S additionally retains reconciliation (`:765`).

For these ordinary accepted synthetic safety ports, the exact inventory is **F: three backgrounds; S: four**. Require all genuine roles and results: retry supervisor `(True, ())`; actual stop's exact `SafetyReceipt` with the selected turn and all safety fields true; tracked join `()`; S reconciliation `()`. Do not merely loosen the count or choose an arbitrary task with a matching result.

The corrected `observe_owned` and `_check_background` implement the source-consistent narrow fix: delegate `_spawn_owned` once, select the exact coordinator, retain each actual not-done returned task with its full native `prefix:{turn_id}` argument, and cross-check barrier/background/reconciliation identities. The exact singleton role set is `outer_barrier`, `reachy_safety`, `reachy_attempt`, `tracked_task_join`, plus `budget_reconciliation` only for S: four/five coordinator-owned tasks, three/four backgrounds, plus the separately observed manager task. Every native role result specified above is asserted. Unrelated coordinators delegate unchanged. This is actual construction/retention correlation, not late-registry or task-display-name inference. The corrected source closes this finding without broadening F/S outcomes.

### Closed runtime-discovered source mismatch — receipt field name

ROOT's first positive run exposed an additional mismatch missed in the initial source review: `_SourceIds` defines `receipt_id` (`status_writes.py:64`), not `search_receipt_id`. Independently verified the native definition and the corrected probe line 352, which now compares `slot.cursor.sources.receipt_id`, the terminal source ID and the real receipt ID. This is a field-name correction only; native S success and pending finish assertions are not broadened.

## Quality verdict: PASS for the corrected source scope

No additional actionable finding in the reviewed freeze. The launcher imports only standard-library modules at module load, uses child-only native/test imports and an explicit four-key mapping, and checks exact PID/PGID JSON, normal zero exit and completed reap. Timeout kills/reaps the exact child and fails. S requires scratch deletion; F requires the held database path.

The native manager/barrier/background/reconciliation observers delegate unchanged methods and retain returned tasks before waits/callback removal, rejecting a custom task factory. They scope to the fixture's exact native roots once the body evidence exposes them. Original/setup/local inventories stay distinct, with terminal native outcomes and exactly-one passive entry checks. Cleanup owner `_Result(C)` and settlement identity remain distinct from raised M, with exact F first-error custody `[M, C]`. S preserves the genuine pending unbound SQL finish attempt while requiring successful native release; no fallback accepts F for S. Both database paths invoke the real finalizer outside the earlier body exception handler.

All original body assertions/default signatures/parameter IDs and the six non-start bodies remain preserved in the unchanged two source files. Exactly four temporary nodes request child execution; no remaining-five implementation or all-nine parent migration is present. Final representative acceptance still requires ROOT's completed qualification, not any production or accepted-helper change.

## Runtime boundary and reviewed hashes

Source-only review: no runtime/import/lint/format/Git/network or source mutation. ROOT reports initial lint `2a95c2` passing and dispatch run `42a23c` reaching the real completed body, common checks and exact C/M/error-task identities before failing the initial background singleton assertion. After correction, ROOT reports lint `6bdf40` passing and dispatch GREEN `4b63ca` (1 pass, 4.54s). First positive run `6f1058` reached successful native release/background checks and failed on the old source-field name; that corrected positive case and the other two representatives still need completed ROOT qualification. No broader GREEN is assumed.

Independently checked final reviewed SHA-256:

- Corrected probe: `21950c9891d5cd6e674b427791a7ae5559f5dae09846ac979c5b35581b75de69` (initial reviewed probe was `63ca485b99576f32546505a248a358cf47f42046223ab16f8146f032bc0ecd79`; topology-only correction was `9377f8eee1f1a0bcc1a0f2f1c130f064de81262aca9c8d573b56643c19c216b1`).
- Answer-path bodies: `738dd9079bdc8d7493adb5bac6029faf8b40f30fb04c5dd53834948664a0bb9e`.
- Answer-components bodies: `6c84d746bbdb1de9836a8fb12162d2709d086e8073d3baf480203e04755dbf04`.

Only this report was written. Any subsequent source edits require re-review. No caller expansion, Gate B/D or ordinary-close acceptance is granted.
