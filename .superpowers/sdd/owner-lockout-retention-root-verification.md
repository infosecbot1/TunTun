# ROOT challenge-retention implementation verification

2026-09-24. Bounded unit complete and source-reviewed. This is ordinary WebAuthn options creation with durable challenge retention and bounded cleanup, not authenticated recovery, connected Tasks1–3 acceptance, Task4 qualification, installed operation or home-play readiness.

## Current source

- Production `apps/core/src/tuntun_core/services/auth/owner_passkeys.py`: `7223c6ce3235a876d74259bd0ab9b91211e161d9c7893fbff51a4a3efcf6dd1f`.
- Tests `tests/integration/storage/test_production_owner_passkeys.py`: `ae4ec1cf8d0e1e93c8b6ccd333f051cf2f9196642f943bc8b01e2281cd0ffddd`.
- Shared custody `tests/fixtures/owner_lockout_custody.py`: `830098bf452e8a3f289b6a91e10339706199a2488c0b7496482a1e8864b26956`.
- Independent actual-source review `owner-lockout-retention-implementation-review.md`: `4ad4f4b0b157001d762b9d4827fee0cf823c12a1853741aefe50ad4786fc2124`, fully read by ROOT. No open P1/P2 in this bounded unit.
- Current production source packet `owner-lockout-retention-production-current.json`: `b9c4691667e51b2f9a1bcb25a0ea1634159041a4cb4a65e4627383dbef23bf66`. Prior `-production-source.json` is historical preformat material; do not use it for current byte association.

Only the bounded DELETE candidate selection changes: exclude the three durable challenge-reference families before the unchanged64-row limit. ROOT full-file equality proves every other production byte is unchanged from d0daa6a1. Independent inverse check corroborates it. Quota query/constants, real service orchestration and deadlines remain unchanged. Test AST9bd5d9 matched the accepted plan and preserved73 unrelated existing definitions; two seed helpers only gained optional custody routing.

## Actual RED / correction / GREEN

1. Initial native group b49aa8/session60725 ->1bf9f3, exit1:7 setup failures,1 known warning,1.76s. This is **not behavioral RED**. The shared observer used `connection` as its receiver name; genuine SQLAlchemy first_connect passes a distinct `connection=` keyword, causing a TypeError before options.
2. Read actual SQLAlchemy constructor and first_connect. Corrected only observer receiver at3uses to `sql_connection` plus explanatory comment. Genuine args/kwargs forwarding, capture chains, release gates and retained primary/custody remain unchanged. Raw whole before/after: `owner-lockout-retention-custody-correction.json`. Failed scratch `/private/tmp/tuntun-lockout-retention-red.TKXbYt` remains preserved; no manual cleanup or fabricated release.
3. Same existing quota control after fixture correction:2520a0/session47028 ->7aa056 exit0,1passed1knownwarning2.58s. Real native setup/service/guarded teardown now works. This is an overlapping control, not an extra distinct acceptance case.
4. Behavioral RED on unchanged production d0daa6a1:ceeec7/session57005 ->f57d70 exit1,6failed1passed1knownwarning12.75s. Three retained-family cases reach old cleanup's genuine FK IntegrityError; three missing-table negatives fail DID NOT RAISE; quota passes. No fixture cleanup failure. Saved raw evidence `owner-lockout-retention-behavioral-red.json` includes earlierFFFFFF progress and terminal result. Scratch `/private/tmp/tuntun-lockout-retention-red2.K5E98N`.
5. Applied only reviewed reference exclusions. GREEN2b5539/session7945 ->422550 exit0: **7passed**,1known upstream LangChain deprecation warning,13.89s. Same exact seven selectors and unchanged tests/helper. Raw `owner-lockout-retention-green.json`; scratch `/private/tmp/tuntun-lockout-retention-green.QfXIdh`.
6. Final Ruff350d5f exit0; format032071 exit0 (3files); strict mypyc6de6d/session80943 ->e8c953 exit0 (one production file; existing unused LocalAuthentication config-section note). Raw `owner-lockout-retention-types.json`. Diff whitespace954ca7 exit0. Read-only find of exact successful fixture/behavioral-RED/GREEN roots found no DB/WAL/SHM remnants; only normal proven fixture teardown, no manual deletion.

All ROOT subprocesses are terminal. Every runtime used existing virtualenv, unique private scratch,180-second process-group bound,512MiB free-space guard, no bytecode and no pytest cache. No native-auth/Keychain/installedDB/provider/listener/network/hardware/VPN operation, dependencies, Git writes or main-plan edits occurred.

## Separate source-staging progress

ROOT fully read terminal/readback plan2d942391 and review2adb6565; fully read closed-scope successor96eba2f1 and review415773d0. Narrow wrong-factory TypeError oracle correction independently closed. Original finite test-body gaps are now supplied, not new design work.

Staged exact3 test blocks: terminal/readback integration58b0c4c7, held-child probeeb862959, closed-scope014150c5.4+15 authored cases; no import/collection/runtime yet because actual connected support/records/repository/scope/committer prerequisites remain unapplied. Source packagee4c5e995, AST258b64 exact after import-order normalization; Ruffa0738f exit0, format267d19 applied and final format2a269d exit0. See `owner-lockout-final-tests-staging-release.md`; actual-source staging reviewba426b0b is fully read and accepted, no P1/P2. All agents completed.

Plans' historical shared-helper32856 pin must use current830098bf constructor-compatible successor, not restore old collision. The shared accepted contract is unchanged. Stage the common support once from main plus accepted custody/canonical/remaining/preservation amendments; retain the partial local-grant fixture and explicit pre-effect version-overflow check. Do not recast already supplied bodies as design blockers or add Task4 as a staging prerequisite.

Next: compose strict records and remaining live guards/repository/scope/committer/support and finite tests; execute their existing bounded gates and affected regressions. Accepted receipt138 and proof61 stay unchanged and were not rerun for status. Schema23 earlier checks remain separate; broader head/historical/native regression selection still needs fixture qualification. GoalACTIVE/incomplete; this turn is progress, not an impasse or completion.
