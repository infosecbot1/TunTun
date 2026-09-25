# Entry factory singleton — bounded evidence review

## Verdict

**Spec: PASS for the singleton qualification. Quality: PASS for the singleton qualification.** No new finding or relaxed acceptance is needed. The required 62-control refresh remains pending; this is **not final 63-check acceptance**.

## Reviewed evidence

Read the complete saved new-run JSON, both launch-refusal JSON files and the ROOT source report; rechecked the frozen caller/probe hashes against the independently reviewed source. The existing source review `ea0f4f73` remains applicable.

- Original RED `a596bea7`: 1 failure + 1 teardown error, after original body/harness completion and genuine native session failure. It is failure evidence, not an additional passing check.
- Exact original singleton selector: ROOT launch `cad81b`, session `72825`, terminal `944b07`, exit **0**; **1 passed, 1 known LangChain warning in 20.28s**. The saved command uses the bounded process-group wrapper, 512 MiB prelaunch guard, no bytecode/cache and a distinct scratch path. There are no skips, xfails or deselections in this run.
- Main control launch: session `82244`, terminal `a7b5d2`, exit 1 with `insufficient scratch space: test not launched`.
- Regression control launch: session `4576`, terminal `3dafe1`, exit 1 with the same prelaunch refusal.

Both control commands check space before creating the pytest subprocess. They executed **zero tests** and count as neither test failures nor passes. Their intended 26 and 36 checks are still outstanding.

## Qualified fixed contract

The passing original public parent invokes the frozen child and accepts only its exact scenario/PID/PGID JSON, normal zero exit/reap and retained database file. Therefore the pass qualifies the source's complete assertion chain, not merely an expected exception message:

- Original SQL/body assertions and both completion checkpoints finish before selected native capture close; earlier exceptional paths cannot supply acceptance.
- The genuine failed lifecycle factory allocation leaves its local original inventory empty and abandons the same native preparation with DONE/None settlement and no-transaction acknowledgment. Existing owner/adapter/setup originals remain separately retained and terminally released.
- Actual P, C and M remain distinct. The native cleanup owner and DONE cleanup settlement share the exact `_Result(C)`; the original cancellation note, CLEANUP_FAILED state, unapplied cancel scope, cursor, source IDs and native ownership are preserved.
- Saved same-task capture close produces the exact native M/cause through retained finish/manager/barrier tasks and the fixed background task results. Sticky tracker/binding/drain and database roots remain held. DB error/task custody is exactly `[C,M]` and `[cleanup.owner,capture.finish_task]`.
- The real database finalizer subsequently raises the same first C, before shutdown/disposal/lease release, and all held-state checks repeat after that refusal. A successful child exit contains this failure; it does not mean production cleanup succeeded.

These assertions were evaluated by ROOT's run of the unchanged reviewed source. No independent runtime, imports, collection, lint/format, Git, network, deletion or Python changes were performed by this reviewer.

## Freeze and limits

- Caller: `6e94104629537c6525d4527e4fde0553675e6a1d0fd98df25a9b9218a5c3021f`
- Probe: `93fd69702975e8f90f4d8006e0dcfe4d1603b83ce3808a5ab3a3bee5d92488d5`
- Source manifest: `6171896967c159cb0556c76c0da910ae26d6340f8f518389e4653fe277c03dc7`
- Singleton raw: `a1e40cf1e9bfdb91159edcffecf3435a5c09affabd2cb1f09f9dd8421f9e6d1d`
- RED raw: `a596bea7c2f0969a79b7c25f4d94d476ef32568ee7ea41536163f6c389d65192`
- Main refusal raw: `89d01f14ca45a0be89c08f32cf273ea27f5e4463bce5e39019e22d48424d40ff`
- Regression refusal raw: `98357f48b8266f8df4361052d6d826f2c1d92dde3c61f5d85d8cfd253808b138`

The ROOT source report's “NO postchange runtime yet” paragraph is a historical source-stage snapshot, superseded for this singleton by the saved terminal evidence above; it must not be used as current runtime status. Final evidence should incorporate the two control results only after actual guarded retries finish. Until then the measured new qualification is **one distinct passing singleton**, not 63. Other ten owned entry cases and broader lifecycle/Gate B/home completion remain outside this gate.
