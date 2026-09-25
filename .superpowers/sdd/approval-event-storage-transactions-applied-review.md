# Event-storage transactions applied review

## Verdict

- **SPEC: PASS.** The applied source is the approved three-definition/seven-case replacement from proposal SHA256 `59b9763b62b19c103ea9cb2db68d6569a7375570e4113ffdcfef0c2df956c6c4` and proposal-review SHA256 `1515aa663f0ec0a5f60a76f50d40683b5db4509c6f8e67cd1d78e904cf5d3d31`.
- **QUALITY: PASS.** No blocking or advisory source-quality findings.

## Independent findings

The supplied diff SHA256 `689cf270e29279bc6db8885a0bd0ae40b19122481a65648ff397c69648af9a9e` exactly regenerates from frozen before-image `c0ea347af6d6693df4555dae4ecd88ff6cf21950b02a4f25ee1fe4b12792829f` to current event source `ea07b15c4bff15ea884be101a485a4ae2be5083cf6aaae2c68b4386cf0b5207a`. It has one contiguous hunk covering only the three named definitions and decorators. Each applied definition compares byte-for-byte with its proposal code block; imports, helpers, the other 23 tests, and all other definitions remain unchanged.

The seven-case matrix is exact: caller transaction has two namespaces by two commit states, unsupported outer slots has two values, and the immutability trigger has one case. The applied blocks retain five assertions, two real `IntegrityError` scopes, and four explicit `owner_original` allocations.

The caller-transaction cases construct the real action or memory draft, preserve action attachment ordering, and keep `stage_in_uow`, request loading, decision insertion, and the in-transaction row oracle in the same caller-owned original. `commit=False` rolls back, `commit=True` commits without a replacement rollback, and the separate read original checks the unchanged three-table SQL/count oracle before rolling back.

The schema cases preserve the signed decision bytes, mutate only the selected outer slot, execute the exact six-column `INSERT`, and assert an empty row set in the same failed-write transaction. The immutability case preserves the committed event, byte snapshot, exact no-op `UPDATE`, exact `approval evidence immutable` trigger match, rollback, and post-rollback byte equality. Neither path disables or replaces constraints, foreign keys, or triggers.

All direct originals are allocated inside the canonical worker, and every case ends with the existing custody observation. ROOT's saved static evidence `99bbc5` reports exact normalized bodies/matrices, Ruff, and format passing against current hash `ea07b15c…`. This review performed source/diff/hash inspection only; runtime and native execution remain with ROOT.
