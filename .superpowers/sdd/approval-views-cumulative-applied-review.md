# Applied cumulative-support review

Verdict: **SPEC ACCEPT; QUALITY ACCEPT. No blocking source findings.** Cumulative native execution/teardown remains a separate gate; the candidate singleton's reported native success does not establish this workload's feasibility.

Confirmed applied views SHA-256 `d72635404d06701dafdcc5e928fc966f3f47272e2581dfdebd1da558b3468697` and frozen `cumulative-before.py` SHA-256 `a0715a616acc46631ce406137709f4ab351180a0e07565aa92f59be316443321`. Independently compared full source text: everything preceding this final singleton definition is identical to the baseline. The complete applied target matches amended proposal `13bc4d4a8539da53c2576a6c170f13c5327956e5d256144d5eca4bfa8da958d6`, with only the known formatter join of two adjacent count-query string literals. Their concatenated SQL text is unchanged.

The B023 amendment is safe and bounded: `stage_batch(batch_size: int)` receives the exact current `batch` integer at `stage_batch(batch)` creation, and the loop uses `range(batch_size)`. It does not recalculate, split, merge or resize a batch. There is still one fully awaited/settled phase and one original transaction per `min(remaining, 128)` batch, with original real staging, success commit and rollback/re-raise on failure. `remaining` decreases only after proof. No retry or new timeout is added.

Original three count SQL values/conversions, seven assertions and both exact overflow errors remain. The real child decision and signed producer are retained, with exactly 4096 evidence rows required. Direct stage-one/selection/support probing stays together in one original and unconditionally rolls back before exit proof; the full reader remains a separate actual call with limit one. Returned count/probe values remain detached integers/`None`.

The six-field shallow surface retains the actual session/consent service objects, same factory, context, clock and key bundle. The accepted producer has no direct engine field. No active UoW crosses phase tasks, and observation plus no-active-owner checks separate phases. Previous review clarifications still apply: producer setup precedes initial counts but touches only uncounted device/session tables; “engine-free” means the explicit surface, not transitive factory/service reachability. Batch failure notes report pre-decrement remaining, not proof of commit outcome.

Read the complete applied diff and `verify-cumulative.py`. Its comparisons cover exact amended AST, original count SQL/conversions, ordered assertions, error calls, normalized batch try/commit/rollback body, complete direct probe/full reader and all other top-level nodes. ROOT reports RED `35c895`, initial B023 failure `c40142`, and final GREEN/Ruff/format `69c0f2`; these were not rerun here. Independent full-text comparison supports the unchanged-neighbor and exact-amendment conclusions without claiming an independently executed static result.

Keep existing ten-second per-phase limits and the bounded outer native runner. Do not infer timings from candidate overflow, shrink counts, split atomic batches, retry uncertain state or accept retained cleanup. Next is the exact cumulative singleton's native result and full fixture teardown.

Applied diff SHA-256 `d546956b33eac713fc8fb667b0b538c9c1c7cf80035bd49383c1f2c34ba441b8`. Only shell/JavaScript source/artifact/hash/text reads and this Markdown review; no Python/import/static/model/native/test/Git/network execution or source edit.

## Separate execution, pin and count audit

Non-author evidence audit appended to the source-review text above, whose
pre-append SHA-256 was
`1221b089cc88273bdbe665dbd3483d8e5e3a77a62a5c1d9f1ebfc040d2a08864`.
**PASS for the recorded singleton results and manifest lineage only.** This
auditor did not execute the tests or repeat the source/spec review.

| Saved run | Actual terminal evidence | Views source |
| --- | --- | --- |
| Prior consent + controls checkpoint | session `37248`, terminal `922bd5`, exit 0; 51 passed, 2 warnings, 32.97 s | `b5503d72…` |
| Candidate-overflow singleton | session `20395`, terminal `6fa233`, exit 0; 1 passed, 2 warnings, 3.00 s | `a0715a61…` |
| Cumulative-support singleton | session `16584`, terminal `885f1c`, exit 0; 1 passed, 2 warnings, 52.01 s | `d7263540…` |

Each singleton record names exactly its intended fully qualified selector. The
two are distinct from each other and absent from the checkpoint's 29 unique
function selectors, which expanded to 51 cases. These are **51 + 1 + 1 separate
historical results, not a combined 53-case run on current source**. The 51
checkpoint includes 14 pure controls; do not call all 53 native-SQL cases, count
its prior 50 again, or infer full-module/Phase-1/home readiness.

Parsed all three complete 103-file manifests. Their key sets match exactly;
candidate `before` equals the 51 checkpoint's `after`, and cumulative `before`
equals candidate `after`, for all 103 entries. Each later transition changes
only `tests/integration/storage/test_owner_approval_views.py`:
`b5503d72… → a0715a61… → d7263540…`; the other 102 hashes stay identical.
Freshly rehashed **all 103 current files** against cumulative `after`: 103
matches, zero missing and zero drift. ROOT was notified immediately afterward
that this audit no longer required its source freeze. This is a point-in-time
check; candidate's whole-file `a0715a61…` pin is historical, not asserted equal
to current `d7263540…`.

The saved singleton commands use the same bounded runner: child wait 180 s,
process-group SIGKILL on exceptional exit followed by wait up to 10 s, private
case-specific basetemp, disabled bytecode/cache writes. Their 512-MiB check is
available-space preflight, **not a hard scratch-usage quota**. Both warnings are
the already recorded LangChain `allowed_objects` pending deprecation and pytest
already-imported `tests.owner_lockout_support` assertion-rewrite warning. All
three saved runs contain terminal exit-code evidence; none is treated as pending.

Read-only verified artifact SHA-256 pins:

```text
ed837585a2bf74c70f96adec42b12ec62694a9a84922d1e6ad52a977c00703ac  approval-views-cumulative-native1.json
09a276ef42fea879e5b0aabe34e78a68e38d9a07181236a4318ddcdb2b85f7b0  approval-views-cumulative-final103.json
59f5d5ac1246a653cf1d227a1d6dab708e61285a75be3916019523bdd9b36d28  approval-views-candidate-overflow-native1.json
419c091547debb19599358e4a256df58bb4ae94a781ad40e9cc89b8c5ba83476  approval-views-candidate-overflow-final103.json
8a2e3911820817b2fa75e33a34d641b6c88600850f3980d9339c7ce45edb36c2  approval-views-consent-boundary-native51.json
7e943676bed1aef6cd5678eabbad932c39353a2fc4fe63bb706092766b2c819e  approval-views-consent-boundary-final103.json
```

All artifacts above are in `.superpowers/sdd/`. This addendum used shell reads,
read-only SHA-256 checks, JavaScript JSON comparison and Markdown `apply_patch`
only; no Python/import/static/native/test/Git/network/installed action or source edit.
