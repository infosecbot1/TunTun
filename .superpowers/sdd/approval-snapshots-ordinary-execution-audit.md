# Independent ordinary snapshot saved-execution audit

ACCEPT the bounded saved execution, case accounting and current preservation evidence. No discrepancy found. No tests, imports, static checks or native operations were rerun by this reviewer.

## Selection and result

`approval-snapshots-ordinary-final14.json` contains exactly ten distinct selectors, each present exactly once in the saved command. Seven are snapshot definitions. Direct source inspection of their parameter decorators gives this expansion:

| Snapshot definition | Cases |
| --- | ---: |
| empty household two-stage exact rollback-only | 1 |
| called action/memory typed scalar transfer | 1 |
| supported action kinds: budget, provider, identity_enrollment | 3 |
| elapsed request and inactive actor retained | 1 |
| reachable evidence corruption: missing, legacy, cross_link | 3 |
| noncanonical source UUID | 1 |
| invalid calendar timestamp | 1 |

The seven definitions therefore contribute eleven cases. The direct-memory composition witness contributes one; producer composition and identity services-only contribute one each: eleven + one + two = fourteen. Every selected snapshot/direct/producer definition has a singleton guest-services-only input parameter; the identity regression uses singleton identity-services-only inputs. The five newly migrated snapshot definitions contribute nine cases (3 + 1 + 3 + 1 + 1).

All five selectors from saved adjacent-final5 are included in final14. Those previous cases are repeated regression coverage, not five additional unique cases. Final14 is the current fourteen-case selection; adding historical 5 or direct3 totals would double-count.

The saved launch records session 7506 and terminal chunk `5bc146`, exit 0, with exact summary `14 passed, 2 warnings in 8.66s`. This is completed terminal evidence rather than launch or partial progress. The saved command retains the 180-second supervisor, 512 MiB scratch launch floor, separate child process session and failure kill/reap, disabled bytecode/cache, and unique `/private/tmp/tuntun-direct-composition.SPfLAR/ordinary14` pytest base directory.

The two warnings are the existing LangChainPendingDeprecationWarning concerning future `allowed_objects` defaults and PytestAssertRewriteWarning for already-imported `tests.owner_lockout_support`. They are not failures and must not be omitted from a warning-free claim. Saved command/terminal evidence alone does not independently prove no unrelated process was concurrent.

## Saved static evidence

`approval-snapshots-ordinary-static.json` records AST exit 0, original bodies normalized exact, matrices exact, mutation callback counts [0, 1, 1, 1, 1], SQL-expression counts [0, 2, 3, 1, 1], 58 unchanged top-level nodes, seven accepted definitions and nine new cases. Its target pin `e590568ebc3b1728655e0bde7af8fc6cb9ac68cd8d5e71cc4092774edc54433d` matches current source. Saved Ruff and format checks both exit 0, reporting all checks passed and one file already formatted respectively.

This audit inspected those saved results and pin consistency. It did not execute or independently audit the verifier implementation; separate applied-source review supplies the semantic review.

## Fresh 88-file preservation

Read-only JavaScript independently parsed both maps in `approval-snapshots-ordinary-final88.json`, compared them to prior adjacent after-pins, and recomputed each listed current source SHA-256. Both maps contain exactly 88 identical path keys, and the entire before map exactly equals the prior adjacent after map. All 88 fresh hashes match the new saved after map.

Exactly one entry changed: `tests/integration/storage/test_owner_approval_snapshots.py`, from `c6bd6da06cd46ba55f0b34bf0be2ceabb3224419bf1b742e28400fb0c022a493` to `e590568ebc3b1728655e0bde7af8fc6cb9ac68cd8d5e71cc4092774edc54433d`. The other 87 entries are unchanged, including direct-memory `52abd2e2...`, producer `7b3bc4fa...`, support `17f33038...`, custody `329785fb...` and every listed production file. This proves preservation for the specified 88-file set, not a workspace-wide assertion.

## Artifact pins and limits

- final14: `e99a2db0d4ae0abdc8229c15e3ea41f12a65a464ca19e48510f7c8d6b4b4357b`
- static: `a0d03a1ca05b9e5bd62f09510bd09cd302aa3072b0ef539a28379068979b9d91`
- final88: `871272bac5bafcbe51a5bf494ea7ade0d12957fab186309c1285b3742ea1256e`

Reviewer activity was shell reads, read-only JavaScript saved-JSON/selector/hash comparisons and this Markdown edit. No Python/import/static/native execution, rerun, Git write or source edit occurred. Acceptance covers these fourteen selected cases and saved/current evidence consistency only. Unselected legacy snapshot tests remain outside this result; no broader snapshot suite, provider execution, installed authorization, full HTTP runtime, home deployment or hardware readiness follows.
