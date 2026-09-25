# Actual stream-close diagnostic

2026-09-21. Offline diagnostic completed successfully (exit 0), against actual OutputPipeline and actual AttemptRunner implementations. Helper fixture: `tests/integration/providers/test_output_pipeline.py::output_pipeline_case.__wrapped__`; provider, budget, authority, clock and turn registration are existing synthetic fixtures. Scratch script: `.superpowers/sdd/privacy_stream_close_diagnostic.py`. No production/test source edits, network, dependencies, Git commands, real providers or live systems.

Exact command, from the live-cloud-production-composition worktree:

```sh
.venv/bin/python .superpowers/sdd/privacy_stream_close_diagnostic.py
```

Exact terminal output:

```text
after_outer_aclose={"completed_attempts": 0, "inner_closed": false, "outer_closed": true, "reservations": 1, "source_closed": false, "terminal_budget_pairs": 0}
explicit_cleanup=all_iterators_closed budget_terminal=1 completed_attempts=1 pending_tasks=0
```

The script consumes one real forwarded nonterminal chunk, then explicitly closes the outer OutputPipeline generator. Capture-only callable wrappers return the original runner/provider generators unchanged and retain strong references to both, so GC cannot supply cleanup. At outer-close return both inner generators remain suspended, the sent reservation lacks terminal budget accounting, and turn-attempt completion has not occurred. Assertions check all of these facts immediately, without sleeps or collection.

The script's finally explicitly closes the outer, runner and source generators and restores the capture hooks. It then verifies closed frames, exactly one terminal budget pair and attempt completion, accounting-before-completion ordering, and zero remaining tasks. This joins the runner's real shielded provider close and terminal-accounting paths.

Next-action evidence: explicit outer close currently does not establish provider or budget termination. OutputPipeline must explicitly own/join its per-segment runner iterator close before the connected operation-tracker spec can treat successful outer close as completion. Passive registration alone would correctly leave an inner lease pending, but cannot repair this ownership gap. This diagnostic proves the first-payload/explicit-close path only; universal error cleanup in AttemptRunner and cancellation-resistant close retention remain separate acceptance cases. No repair was made.
