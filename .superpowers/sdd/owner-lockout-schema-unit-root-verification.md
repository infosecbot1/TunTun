# Owner-lockout schema unit: ROOT implementation verification

2026-09-24. Scoped implementation/test checkpoint, not joint Tasks1–3 or home readiness.

## Source changes

- Added `apps/core/migrations/versions/0026_owner_lockout_transaction.py`: `2e3fbe71eda28ab358d631a3b81643b8d6717d5b6bc5033675b2eaddc41e5963`.
- Updated one mapping in `apps/core/pyproject.toml`: `203e94ef6223f12b0fd35b138a62b32c9424da4c86815aff2168fc9f53a4ef54`.
- Updated only the existing wheel-smoke command's reviewed assertions in `Makefile`: `6825bfdb856f34a8a09fce6283015a23d1046f95d8639b8a1419b48945b4e647`.

Beforeimages, exact planned afterimages and assembled preformat migration are in `owner-lockout-schema-implementation-source.json`, hash `56d16638b0310a08f2a36efc7a22b9a3da37270d1bae27043688c9e015894eba`. Existing unrelated dirty edits and0025 mapping/assertions are preserved. The first saved expected Makefile string accidentally interpreted JavaScript replacement-string dollar escaping; the actual applied Makefile never lost its double dollars. ROOT corrected that artifact with callback replacement, then `55754c` verified whole Makefile/pyproject exact expected bytes. Migration AST matches the complete frozen recipe with only one documented capability-CHECK SQL whitespace wrap; other literal splits preserve values. No partial identity fixture or current service helper changed here.

## Fresh finite evidence

- Preimplementation full module: `286479`/session64637 -> `0c7d02`, exit1, **14 failures + 6 setup errors**, one known LangChain warning,9.04 seconds. All unique exception lines were separately inspected: missing0026 ResolutionError/CommandError/KeyError only, no teardown error. This is missing-schema RED, not consumer-denial behavior. Raw returned object is preserved in `owner-lockout-schema-red.json`; direct conversation rendering was truncated.
- Current migration module: `640e27`/session15787 -> `c0a25d`, exit0, **20 passed**, one known warning,6.87 seconds. Exact command/scratch/output in `owner-lockout-schema-green.json`.
- Current package/storage/deploy graph selectors: `46bb4a`/session60844 -> `d825e7`, exit0, **3 passed**, one known warning,0.53 seconds. Exact command/scratch/output in `owner-lockout-schema-source-green.json`.
- Ruff `fc01a7` exit0; formatcheck `f5f5cf` exit0. These preceded current runtime; no source changed during/after GREEN. Hash recheck `da766f` confirms current three files. All ROOT runtime handles terminal.

Twenty-three distinct focused selectors pass across the two current GREEN groups. The earlier single native smoke and source-only repeats are not added to this count. Read-only exact GREEN scratch inspection `da766f` found no DB/WAL/SHM remnants; successful guarded fixture teardown removed only its synthetic files. No timeout, kill or manual cleanup occurred. No installed database or package build/install was touched.

## Remaining boundary

Independent actual schema/Makefile/package review is assigned to `owner_lockout_persistence_design`, artifact `owner-lockout-schema-implementation-review.md`, still pending at this report checkpoint. Broader current/historical migration regressions remain unrun and require their existing fixture-custody checks. Current normal WebAuthn options must gain the reviewed retention helper and its seven cases before that compatibility unit is accepted. Strict records, live guards, closed scope, repository and internal finish composition remain unapplied. Original terminal/readback/commit-before-effect and closed-scope negative bodies are being completed by separate source-only agents; they gate joint Tasks1–3 acceptance, not this isolated migration test result. No public recovery/Task4 producer, login qualification, family enablement or full-goal completion is claimed.
