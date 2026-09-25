# Event-storage transaction proposal review

- **SPEC: PASS**
- **QUALITY: PASS**

## Pins

- Proposal: `59b9763b62b19c103ea9cb2db68d6569a7375570e4113ffdcfef0c2df956c6c4`
- Frozen original: `6a464e96f93cdd7d8acc11503a003f0e184f9120d835884398c207e25bac08e7`
- Current unchanged comparison source: `c0ea347af6d6693df4555dae4ecd88ff6cf21950b02a4f25ee1fe4b12792829f`

## Findings

No blocking or advisory findings.

- The complete proposed replacements preserve the original seven-case matrix: caller transaction `2 namespaces x 2 commit states`, unsupported outer slots `2 values`, and immutability trigger `1 case`.
- The caller-transaction replacement keeps real `stage_in_uow`, request loading, event insertion, the in-transaction row oracle, and optional commit in one `owner_original` allocated inside the canonical worker. `commit=False` explicitly rolls back; `commit=True` explicitly commits; the independent read transaction retains the exact three-table SQL/count oracle and always rolls back.
- The schema replacement preserves signed bytes, single-slot mutation, exact `INSERT`, same-transaction empty-row oracle, and a narrowly scoped real `sqlalchemy.exc.IntegrityError`; no constraint-disabling operation is introduced.
- The trigger replacement preserves the committed real event, pre-write byte snapshot, exact no-op `UPDATE`, exact trigger-message match, failed-write rollback, and post-rollback byte equality. It exercises the enabled real trigger rather than a substitute oracle.
- The accepted production/event helpers and `owner_original` are already present and provide the required allocation, transaction-outcome, terminal-release, and custody observations. The final `require_owner_observation(case.custody)` covers each canonical worker run.
- The proposal requires changes only to the three complete definitions and decorators. It needs no import, helper, fixture, lifecycle, production, or unrelated-definition change. The currently unchanged bodies are intentional at this design gate.

Source-only review; tests were not run.
