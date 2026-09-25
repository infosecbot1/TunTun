# Stage A independent evidence review

Spec: **PASS**. Quality: **PASS** for the Stage A extraction gate. No blocking discrepancy in the terminal evidence or frozen source relationship was found.

This follow-up preserves the independent source verdict `0f225ccb1b9629c409e8c6fb57ce58919a4ac23d3d0037ecebe14b6748c768df` unchanged. It adds evidence review only: no Python edits, imports, tests, collection, runtime, lint, formatting, Git writes, native operations, network, or deletion were performed by this reviewer.

## Evidence and source identity

Read the complete raw `.superpowers/sdd/search-route-entry-lifetime-extraction-terminal.json` and verified its SHA-256 as `212ca01a22345b5f9a4dec7c543e4604332e86973c64ae1da6e70bfc17ae5cc0`. It contains the exact launch command, single selected node, source hashes, initial launch chunk, and terminal chunk.

The selected node is exactly:

`tests/integration/search/test_search_owned_route_entry_faults.py::test_owned_route_factory_failure_abandons_only_unnoted_attempt`

Caller source at lines 260–261 invokes `run_capture_child(tmp_path, "factory_failure")`, imported from the factory probe at line 33. This ties the selected test to the wrapper and shared lifetime implementation already reviewed. No parameter expansion, alternate selector, or separate test was substituted.

The raw command specifies `.venv/bin/python -B -m pytest -q --tb=short -p no:cacheprovider`, a fresh `mktemp -d` basetemp, and only that exact node. The outer launcher checks at least 512 MiB free before launching, sets bytecode suppression and `/private/tmp`, launches the test in a new process session, waits at most 180 seconds, and on interruption or wait failure kills that process group and reaps the child with a 10-second bound. The reviewed source retains its separate exact-child 40-second communication timeout and 5-second kill/reap timeout. Thus the recorded command and frozen source preserve both required bounds without shortening them.

Launch chunk `e895e0` records session `42932`; terminal chunk `850149` records exit code 0 and the complete pytest result: **1 passed, 1 warning in 8.45s**. The warning is `LangChainPendingDeprecationWarning` from LangGraph's serializer import concerning the future `allowed_objects` default. There is no failure, timeout, skipped test, collection-only result, or unfinished session in this terminal evidence. No claim about full-suite execution is inferred from the singleton.

Independent read-only hashing after that result confirms the raw evidence's source identities still match disk:

- Shared helper: `ab8d24532376da0b05bebf18c98dee5a628cd071515c680ca8f2f02e1a0615e4`.
- Factory probe: `1d7bbe61af01383c0f4a29f6f8cdb13559d2b8029819266f93a635366333f537`.
- Unchanged caller: `6e94104629537c6525d4527e4fde0553675e6a1d0fd98df25a9b9218a5c3021f`.
- Preserved independent source review: `0f225ccb1b9629c409e8c6fb57ce58919a4ac23d3d0037ecebe14b6748c768df`.

The 53-entry source manifest hashes to `5b072419b16003a8778405ebc72393597c35df1cd4a60fa9f42ec59dfb268002`; independent `shasum -a 256 -c` passes all 53 entries (review output `5fbdd5`). This includes the two released sources and unchanged caller, complementing the prior source review's 51 immutable old-manifest guards.

## Stage boundary and acceptance meaning

Source search still finds the factory probe as the sole consumer of `run_entry_capture_child` and `run_entry_capture_probe`. The exact planned constructor path, `tests/fixtures/search_route_entry_constructor_capture_probe.py`, is absent (review output `43f15a`), and caller bytes remain the accepted `6e941046...` value. The existing Stage B planning/brief documents do not constitute activation of a second code consumer.

The source review already accounted for every original factory assertion and call-order boundary, including mandatory strict domain validation, actual cleanup.owner/_Result.error custody, committed/rolled-back complete outcomes, exact real M/task/cause/drain/fault checks, and first-C finalizer refusal. The unchanged reviewed bytes plus this passing exact original node satisfy the finite runtime qualification specified for the sole affected Stage A path. This is evidence for preserved failed-close containment, not successful native cleanup or recovery.

The factory singleton remains one of the accepted 63 controls; rerunning it for extraction qualification does not add a distinct new covered test and does not establish 64-test coverage. No constructor behavior, Stage B implementation, full control union, Phase 1 completion, or wider home completion is accepted by this review.

## Remaining gates

ROOT must fully read and accept this evidence report and record the Stage A freeze before releasing Stage B. The shared helper/factory bytes above must remain frozen during subsequent caller/constructor activation. Stage B still requires its separately authorized implementation, source review, exact new-constructor singleton, full 64-test union containing all accepted 63 controls, immutable-source verification, and the applicable final independent evidence review. This report does not release Stage B on its own.

ROOT consolidated its report after a stale-status observation from this reviewer. The complete revised report was reread (review output `439619`): it now consistently records targeted runtime passed, terminal session, the known warning, unchanged Stage A scope, and evidence freeze pending. No documentation discrepancy remains. The raw terminal artifact and verified source hashes remain the primary evidence for this verdict.
