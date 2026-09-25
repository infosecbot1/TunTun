# Consent-boundary singleton: applied spec and quality review

**PASS — no blocking finding.** Reviewed frozen views source `b5503d72…`, applied
diff `2469d3b8…`, exact proposal `f5a95321…`, plan's lint amendment and revised
structural verifier. Source-only review; native execution/evidence remains pending.

The applied decorated singleton matches the reviewed replacement in substance:
one accepted canonical exercise, two owned sync intervals, all five unchanged
SQL calls/parameters and original consent/session/deadline assertions, real exit
before the gate, original two-second entered wait, one registered reader and one
settlement. Completion observation does not implicitly cancel the pending
reader. Only `controller_error` reaches the actual settlement helper; its
retained cleanup/error policy is unchanged. The inline reducer preserves
controller/operation/settlement identity and precedence, and validates expected
reader PermissionError only after settlement. No gather, second settlement,
foreign close, added authority or shared timeout change appears.

The sole incidental amendment is removal of the now-unused `_stage_preference`
import alias from the existing owner-memory import group. This is justified:
the singleton now uses `_accepted_stage_preference`, exact-word source search
finds no remaining `_stage_preference` use in the views module, and the shared
definition and its own call remain in `test_owner_memory_mutations.py` at lines
259 and 243. The module still imports the other existing symbols from that same
module, so this does not remove module initialization or shared behavior.

The revised verifier permits only this named alias removal from the baseline
import group before comparing every non-target top-level AST node. Exact target
function equality with the proposal and setup/SQL/gate/timeouts remain separately
required. It does not normalize away other import, helper or test changes.

ROOT reports structural RED `d240ec`, initial exact-body AST success followed by
Ruff F401 `d0e663`, confirming word search `9889aa`, and amended AST/Ruff/format
GREEN `98e447`. I inspected the amendment and verifier, not reran those checks.
The accepted 20-model evidence remains scoped as in model review `667600ee…`;
injected settlement/timeout seams and absent native/outer-canonical coverage
must not be promoted into stronger claims.

The next runtime gate is the frozen singleton plus relevant previously accepted
controls, under ROOT's existing bounded execution policy. No passing native
result, other C case acceptance, or major home-worker approval is inferred here.

## Pins

```text
b5503d7257c3fdddeb1f3ce85e18983d74b5ef48a5eed07925a276b1f5337972  tests/integration/storage/test_owner_approval_views.py
2469d3b80d3fd369fd3553499ec095a6997471ec73c93145b07800fa9feaf479  .superpowers/sdd/approval-views-consent-boundary-applied.diff
f5a9532185fca56a4cf076c73ff2ffb034680331ad2e528d2025adcf8954bc8d  .superpowers/sdd/approval-views-consent-boundary-exact-proposal.md
e34f0e6602cf9782917a8d41c031510e7fcf50cc249cd0d06af1ff9405f702e6  /private/tmp/tuntun-views-concurrency.dzudZp/verify-consent.py
17f33038a19355005a14e558b9919acc3f9529a259861ff662f33c0466edeabc  tests/owner_lockout_support.py
329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97  tests/fixtures/owner_lockout_custody.py
9e01c23028f2983c57786ed9d627ec76c4f3091cb83f4059e45666eabd891a7b  tests/integration/storage/test_owner_memory_mutations.py
```

Only shell source reads/search/hashes and this Markdown edit occurred. No source
edits, Python/import/static/model/native/test/Git/network/installed execution.

## Execution/count/pin audit addendum

**PASS for this frozen 51-case checkpoint.** The earlier pending-runtime wording
records the source-review stage; the saved runtime evidence is now inspected.
Session `37248` has terminal chunk `922bd5`, exit 0: **51 passed, 2 warnings in
32.97 seconds**, on views source `b5503d72…`. The command's parent waits/reaps its
child and propagates its return code. No active native session is indicated by
this terminal result.

The selection contains 29 unique function selectors, expanding to 51 cases:

| Component | Cases |
| --- | ---: |
| Newly migrated consent-next-change singleton | 1 |
| Prior A history/mutation migrations | 13 |
| Prior B reader/clock migrations | 14 |
| Prior small-D migrations | 3 |
| Two previously accepted views cases | 2 |
| Four revocation/composition controls | 4 |
| Pure pending-task helper and count-impact controls | 1 + 13 |
| Total | 51 |

Thus this is **1 new singleton + 50 overlapping controls**, not 101 new cases,
and the batch includes 14 pure controls. Do not call all 51 independent native
SQL cases or add the separately scoped 20 models to its test count.

The two visible warnings are the known LangChain `allowed_objects` pending
deprecation and pytest's already-imported `tests.owner_lockout_support` assertion
rewrite warning. They were not suppressed; no warning-free claim is supported.
The recorded command uses a 180-second process-group supervisor with bounded
kill/reap fallback, a unique private basetemp, disabled bytecode and pytest cache,
and a 512 MiB **free-space preflight**. That preflight is not an enforced scratch
usage quota or measured peak-memory result.

The saved static evidence retains structural RED `d240ec`, the initial AST-pass /
Ruff-F401 result `d0e663`, and amended AST/Ruff/format GREEN `98e447`; the green
output pins the same `b5503d72…` source. The earlier failure has not been hidden.

Fresh pin audit independently parsed the complete before/after manifest and
recomputed SHA-256 for **all 103 current source paths** before notifying ROOT
that the next candidate could proceed. Both key sets have 103 members; current
files matched all 103 after pins with **zero drift**. The only before/after delta
is the reviewed views module `2ac4ec17… → b5503d72…`; **102 files are unchanged**,
including the shared worker/custody primitives, production composition and shared
preference helper. This is a frozen-checkpoint statement, not a claim about later
candidate edits.

Evidence SHA-256:

```text
8a2e3911820817b2fa75e33a34d641b6c88600850f3980d9339c7ce45edb36c2  .superpowers/sdd/approval-views-consent-boundary-native51.json
544947034c61b342990f9223b29d20c90bce4f2aee35fcba9bf3c1e3a67ac8d4  .superpowers/sdd/approval-views-consent-boundary-static.json
7e943676bed1aef6cd5678eabbad932c39353a2fc4fe63bb706092766b2c819e  .superpowers/sdd/approval-views-consent-boundary-final103.json
```

No other C migration, complete views suite, Phase 1 completion or home-PTT
readiness follows from this checkpoint. The major home protocol remains a
separate design/approval boundary. This addendum used saved evidence reads,
JavaScript JSON/count comparison, read-only SHA-256 checks and Markdown only;
no Python/import/static/model/native/test/Git/network/installed action was run.
