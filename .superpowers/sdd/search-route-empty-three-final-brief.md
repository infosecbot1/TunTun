# Empty-three final migration — binding release

ROOT explicitly releases this final stage after representative11 PASS712d8c,
source99d8cd71 and evidence91b500dd PASS fully read6d8eea. Planb08da3dd applies.
Beforeimages saved in route-empty-three-final-before and verified67f7b5:
caller708e6079, probe319251f3. All ROOT runtimes terminal before edits.

## Exact ownership and edits

Caller worker edits ONLY tests/integration/search/test_search_owned_route_empty_released.py.
Keep original decorator and three parameter IDs. Replace only public function with:

```python
async def test_owned_empty_route_is_read_only_and_fully_released(tmp_path, stage):
    run_empty_capture_child(
        tmp_path,
        {
            "never_started": "empty_never_started",
            "rolled_back_start": "empty_rolled_back_start",
            "deciding": "empty_deciding",
        }[stage],
    )
```

Remove only the two temporary test_owned_empty_route_capture_representative_* parents.
The entire private helper/default/evidence must remain byte-identical, as must the
accepted already-released pair, orphan tail, imports and all other source.
No other extraction or behavior change. Return full delta and preservation checks
in search-route-empty-three-final-body-handoff.md and freeze.

ROOT edits ONLY tests/fixtures/search_route_empty_capture_probe.py:
add _SCENARIOS entry "empty_rolled_back_start": "rolled_back_start".
Between never_started and deciding branches, add the fixed rolled-back-start
branch requiring initial future DONE/noncancelled/None, actual nonzero transaction
UUID, claimed initial attempt, None cursor/before_cursor, exact same initial
start permit acknowledged and ordinary acknowledgment "rolled_back". Preserve
all previously qualified branch/common/close/native-task/first-C refusal checks.
Original body already performs real start write, rollback, genuine acknowledgment
and full-release assertions; no new synthetic transaction or observer is needed.

## Verification and prohibitions

Both paths frozen, ROOT no-cache Ruff/full-diff and exact preservation, independent
source review, then ROOT new rolledback node1, main24 (empty3+pair2+persistence7+
closing5+nativeentry7), regression36 (policy21+answer15). Final union60 distinct;
representative/newstage overlap. Save all raw evidence, independent final review,
all49path source manifest. Orphan2 still native, wholecaller not green yet.

ROOT sole imports/runtime/collection/tests/lint/format; agents source/report only.
Use apply_patch. No Git/install/network/nativeauth/installedDB/robot/VPN/cleanup.
No authority invention, exception/phase broadening, synthetic finish, retry/reset,
production cleanup success claim, Phase1/GateB/D/home acceptance.
