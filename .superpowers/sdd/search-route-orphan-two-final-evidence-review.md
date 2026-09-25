# Orphan pair: final evidence review

Spec: PASS. Quality: PASS. No actionable finding in the frozen repair or bounded final evidence.

Read the full aggregate raw (commands, selectors, source hashes, initial refusal and every result chunk) and ROOT report. Independently recomputed raw/manifest hashes, verified all 50 manifest entries against current source, and verified the separate DB-root utility: all match. No imports, runtime, collection, lint, formatting, Git, network, native operations, deletion or source edits occurred; only this report was written.

## Results and counts

| ROOT gate | Terminal / session | Result |
| --- | --- | --- |
| Initial new-node launch | `bf5ed3`, exit 1 | Disk guard refused before pytest; zero tests |
| New rolled-back retry | `4a36f1` / 41739, exit 0 | 1 passed, 4.44s |
| Main | `9d65fb` / 37914, exit 0 | 26 passed, 80.39s |
| Regression | `e37750` / 20935, exit 0 | 36 passed, 89.96s |

Main selects the full seven-case caller, persistence seven, closing five and entry/default controls seven. Regression selects policy 21 and direct-answer 15. Their union is **62 distinct passing tests**; representative thirteen/new-node one overlap and are not additive. Each passing run reports one known LangChain warning with no skips, xfails or deselections.

The launch refusal is preserved and excluded from test counts. Its runner stops before pytest; the later unchanged-source retry passed. Saved main/regression commands use distinct scratch prefixes and separate process groups. ROOT reports no source/deletion changes between attempts and all runtime terminal. Future runs remain subject to fresh disk checks; recovered space does not authorize deletion or bypassing guards.

## Qualification and limits

Final source review `35d720b37d0ae250fff75a4a8c78a0cb7c26224df9670f7018fc0d55ed7a787b` remains applicable. Both original orphan IDs now execute their preserved real insertion/no-write SQL/snapshot/network assertions and native rollback in normal-exit children; the temporary node is absent. The strict checker requires exact SourceUnavailable C, original P/note, CLEANUP_FAILED with empty applied scopes, unsealed rolled_back route acknowledgment, separate stage-specific initial/route/cleanup futures, exact native M/cause/tasks, sticky held graph, ordered DB `[C,M]`, actual first-C finalizer refusal and exact normal child termination. No replacement error, repaired orphan, invented source or cleanup-success proof is accepted.

The full caller's seven cases are now included in passing qualification, but this remains test-lifetime containment of genuine failed native completion. It does not establish production durable cleanup, terminal authority, whole-project success, Gate B/D, Phase 1 or home readiness. Next entry work remains unreleased and cannot inherit a success claim from these selected default controls.

## Verified SHA-256

- Aggregate raw: `3bdd49e6d8c8f53b83fbdd25027156c722cbbb2260540cf46c21aab87f9d2612`
- 50-path manifest: `ddd61e256db5bff7f6d844024ab7672d5a566727d13bfd07acfb619165a6cec6`
- Caller: `5c1a0d7254bee78c6864d96e3247d114fce1709119977483a0237b0cbd0daf36`
- Probe: `05a10bab5f7be9a9db8660ce3e8cb3e84fe6b2c438312ce22d138603974f46fc`
- DB-root utility: `e99f421ba75bdb73aaec94173b6d684bb3ff6d1858df6af560a0cb0251b5e708`
