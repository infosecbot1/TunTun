# Route-policy closed-owner plan: independent review

## Verdicts

**Spec: PASS for the bounded two-path implementation proposal.** No blocking source/API mismatch found. This is plan approval, not implementation acceptance, a child GREEN, whole-policy qualification, or Gate B/D authority.

**Quality: PASS.** The plan isolates one deliberately failing cleanup owner, preserves its real body and teardown, and specifies one exact outcome rather than a success-or-error alternative. No actionable finding remains in this revision.

## Source checks

- Plan lines 30–45 preserve the entire policy body at `test_search_status_route_policy.py:534–578`: exact caught P, genuine worker callback and rolled-back original, completed exit, authentic acknowledgment, closed-owner rejection, zero releases, and signed accounting. Passive evidence is added before leaving that scope; `body_complete` is last. The target alone becomes a `tmp_path` parent; `_case:190–207` and the other policy identities stay unchanged.
- Plan lines 53–58 target the correct live imported drain binding. Shared `_owner` assigns the exact `capture.record` before yielding and owns its original factory/list (`search_status_owned.py:178–242`). Finding that actual capture by database/record/list identity is coherent; adapter, owner and setup inventories remain distinct. The saved drain still executes once in the original task, after fault restoration.
- Pending cleanup settlement is correct, not an omitted successful settlement: `test_search_status_route_writes.py:150–180` awaits the existing owner directly; only native `_OperationHandoff._wait:727–775` publishes its `_Result` into settlement. `_capture:713–725` returns the real C in `_Result.error`, while `_clean:778–846` retains the sticky fault and clears the record through genuine failed finishing. Neither an added `_wait` nor a fabricated settlement is appropriate here.
- The frozen utility reuse at plan lines 60–64 is compatible. `_observe_native_tasks` and `_check_background` (`search_answer_direct_capture_probe.py:78–204`) use only the exact object's `sessions`, `tracker`, and `admission`, all fields of `CapturedSearchSubject:119–140`. The initially empty evidence prevents setup admission observation; installing the actual capture before drain/owner exit enables genuine finish-task observation. There is no answer-wrapper dependency, copied fixture facade, source replacement, or reverse import cycle. The four named utilities are the reuse boundary; answer-specific checks and dispatch must remain excluded.
- Seven distinct task references are predicted: cleanup owner, capture outer finish, manager finish, coordinator outer barrier, and three background tasks. Native coordinator coverage failure precedes reconciliation (`turn_coordinator.py:742–801`); the nested stop task is genuinely retained at `:908–925`. The exact synthetic safety receipt is an existing unrelated teardown port, not new search resource-cleanup evidence.
- Plan lines 70–75 correctly distinguish body P, returned cleanup C, and raised manager M. Accepted capture close appends its actual outer task and M (`search_subject_capture.py:338–373`) without consulting pre-existing DB errors. Thus retaining C after drain but before owner exit produces the proposed `[C, M]`, while capture-local errors remain `[M]`. Native manager/barrier identity, cause, terminal results, sticky state and inventory checks remain mandatory qualification assertions.
- Actual `_database_at:124–125` raises its first retained error before shutdown creation, disposal, unlink or lease release. Calling its exit outside the M handler therefore permits exact C refusal with retained roots. The parent must require normal exact-child PID/PGID/JSON/zero-exit/reaping; timeout or a nonzero child cannot count as containment success.

## Evidence and limits

ROOT-reported baseline `8c51a2` / session `63698`: 1 FAIL + 1 teardown ERROR in 1.33s. The saved trace shows normal `typ=None` body exits, M caused by `operation_coverage_unproven`, and baseline database errors `[M]`. The revised plan explicitly does not claim its new C retention or detailed task invariants were measured in that baseline. No runtime, imports, lint, format, production change or test activation was performed by this reviewer.

The four separate UNKNOWN/incomplete-original cases are properly excluded. Their existence does not block this slice or permit a whole-module GREEN claim. The source freeze/review and strict one-case runtime gates at plan lines 81–84 remain required; any different native outcome must stop qualification for investigation.

## Frozen SHA-256

- Reviewed plan: `27ff49dffa5f3d2191805ddbc5c079a54ba7442e3b8e6d3a3c537b8c7ab2673c`
- Baseline artifact: `e20fc28c286f1a543685a314b95477961f9b8430927b76b61d712695e6ed7d08`
- Policy source: `c555981c7c4a4e379d5f1e33916dee996a6db8e352d517bbc124fbfa7bfa6c81`
- Shared owner: `74b69ddbc6b3b80ee4f47f31934aed37d1852e9ef56283c91d671eee640d17d0`
- Accepted capture: `ec8a488ebf0e058d3433c3bee4d7d2595cadd67b68063a42c203f3173fa33759`
- Frozen direct-probe utility dependency: `2aaa86d5e3a08863e4c74950093eab89c511d9708c4b94af6935186a01e65934`
