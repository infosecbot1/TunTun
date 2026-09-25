# Task 1 source and authority events — final freeze

Implemented only the three assigned source/test paths plus this report. No commits,
Git writes, installs, network, listeners, browser, provider/hardware, credentials,
process discovery, or database operations. Baseline preservation belongs to root.

## Behavior and interfaces

All selected internal interface names are implemented. Optional authority clock
creates the source prospectively during construction; default remains None.
Actual native close includes decoded native token, native tick and sanitized fault
code; actual successful reopen records the OPEN observation. Native results/errors
remain independent of instrumentation, including BaseException from observer hooks.

The source retains one immutable snapshot, exactly nine canonical component slots,
at most three origin registrations, and one bounded activation family tuple.
Retiring a registration preserves observations; identity membership makes retired
and copied operation handles inert. Frozen request handles carry their own request
time and a self-identity seal, so copying their fields does not produce an accepted
handle. No request-handle registry or event history grows in the source. The first
valid ACK wins and carries its own invocation timestamp. Generic, wrong-generation,
and incomplete Reachy receipts fail the existing strict matcher.

Every publication/snapshot lock acquisition is nonblocking. Clock sampling and
receipt validation happen outside the lock. UTC tzinfo is normalized after checking
an exact aware datetime with zero offset, without changing its observed value, so
custom tzinfo callbacks never run during publication. Inside the critical section
the source checks the native token and performs bounded immutable replacements.
Exact native observation and primitive field types reject equality-spoofing objects.
Clock health remains unhealthy on the token after invalid/raising/rollback samples;
new tokens reset health. Known authority time is never overwritten. Snapshot reads
do not sample a clock. Snapshot identity plus native-token checks invalidate prepared
reads after component updates or token changes. Unavailable reads raise
RuntimeError('privacy_observation_unavailable'), agreed with root.

Origin strings are activation/startup_recovery/periodic_recovery; clock protocol is
now()->datetime. Activation job is derived from the actual authority generation;
recovery requires turn None. Root confirmed retaining the bounded activation family
after retirement to prevent a different turn claiming an unchanged exhausted token.

## Observed RED and GREEN

Before production edits:
`.venv/bin/pytest tests/unit/privacy/test_runtime_observations.py -q`
failed the real-authority `hasattr(authority, "observations")` assertion: 1 failed,
1 inherited warning, 0.32s. Adding lifecycle/pairing/rollback tests yielded 4 failed,
1 warning, 0.36s (missing constructor keyword in the added behavior tests).
Initial implementation yielded 4 passed, 1 warning, 0.55s.

Additional behavioral RED:
- Exhausted-token registration after retirement accepted a changed turn: 1 failed,
  7 passed, 1 warning, 0.80s; fixed by bounded activation-family retention.
- Handle mutation was allowed: 1 failed, 17 passed, 1 warning, 1.06s; fixed with
  frozen opaque handle dataclasses. Follow-up: 18 passed, 1 warning, 0.86s.
- Non-native equality-spoofing observation was accepted: 1 failed, 18 passed,
  1 warning, 1.22s; fixed with exact observation/field checks and typed lookup.

Final regression, after all source/test edits:
`.venv/bin/pytest tests/unit/privacy/test_runtime_observations.py tests/unit/privacy/test_authority_store.py tests/unit/privacy/test_native_atomic.py -q`
returned exit 0: **47 passed, 1 warning in 0.91s**. The 19 new cases cover default,
construction/close/reopen, timestamp pairing, stale completion, exhaustion, both
native post-CAS fault injection paths, bounds, copied handles, replacement owner,
invalid/raising/rollback clocks, hook exceptions, gated-clock stale publication,
actual lock contention, invalid receipt matching, handle immutability and exact types.

Final statics:
- `.venv/bin/ruff check apps/core/src/tuntun_core/services/privacy/observations.py apps/core/src/tuntun_core/services/privacy/authority_store.py tests/unit/privacy/test_runtime_observations.py`: exit 0, All checks passed!
- `.venv/bin/ruff format --check apps/core/src/tuntun_core/services/privacy/observations.py apps/core/src/tuntun_core/services/privacy/authority_store.py tests/unit/privacy/test_runtime_observations.py`: exit 0, 3 files already formatted.
- `.venv/bin/mypy --strict apps/core/src/tuntun_core/services/privacy/observations.py apps/core/src/tuntun_core/services/privacy/authority_store.py`: exit 0, Success: no issues found in 2 source files.

Inherited warnings preserved: LangChainPendingDeprecationWarning concerning future
allowed_objects default; mypy unused overrides LocalAuthentication/Quartz/Security.
Intermediate mypy first reported missing handle field annotations; annotations and
frozen implementation are now clean. Intermediate Ruff formatting/import errors
were corrected; no outside files formatted.

All asynchronous terminal handles have completed: 28859 (17 passed), 70027
(intentional immutable-handle RED), 9068 (18 passed), 20035 (intentional exact-type
RED), 57708 (final 47 passed), 35410 (final mypy success). No running terminal job
or spawned child agent remains.

## Frozen SHA-256

`shasum -a 256` on final files:

- observations.py: `cfa745a91043382e37702fcc573aba9984028e5d4e6c08a9ca58e29e0bbceea4`
- authority_store.py: `d0ee84b9dec8bd23b6b808eb9d99f9af619733a9b6f83c2622e02cd2f48ec935`
- test_runtime_observations.py: `a60ac7f2e17b9b4cedcd02cb0c5c65df56ebd3476ba43fdf458b5c282aad1fb4`

## Self-review and remaining scope

Reviewed all source publication methods and authority hooks after final formatting.
No adapter await, receipt matcher, native atomic policy or worker accounting was
wrapped or changed. Clock-gated concurrency proves the publication lock is not held
while calling the clock; contention intentionally drops writes and makes stale or
contended reads unavailable. A dropped close event can leave the source unavailable
until a later actual authority event; this is the specified best-effort behavior,
not reconstructed authority timing. Finishing under contention similarly drops the
telemetry retirement but cannot exceed three slots or affect policy execution.

No outstanding known implementation issue. Independent spec/quality review is
required before consumers; root coordinates it. Consumers, production composition,
public authenticated reader/projection/UI, installed application, and full Phase 1
are outside Task 1 and are not represented as complete or physically verified.

## Review-v1 repair and v2 freeze

Read the complete `.superpowers/sdd/privacy-observations-task-1-review-v1.md` and
verified the reported defect in the same-token record_authority branch. The prior
self-review missed that a healthy `_timed` result was discarded. A later repeated
exhausted-token event could consequently roll back from an unretained clock sample
without marking the token unhealthy.

Added the deterministic real-native-authority test
`test_repeated_exhausted_close_retains_clock_watermark_and_sticky_fault` before
production repair. It closes from GENERATION_MAX-1 at 00, creates the activation
operation and first component invocation, closes the same exhausted token at 10,
then at 05, then at 20. It checks the watermark, sticky unhealthy flag, increasing
revision, unchanged first authority event fields/components, same live activation
handle and rejection of a different activation turn.

Observed RED on v1:
`.venv/bin/pytest tests/unit/privacy/test_runtime_observations.py::test_repeated_exhausted_close_retains_clock_watermark_and_sticky_fault -q`
exited 1: **1 failed, 1 warning in 1.67s**, with
`later.observed_at == clock.value` failing because 00:00:00 was retained instead of
the observed 00:00:10. This was a behavioral failure using the actual native authority.

The minimal production repair publishes the existing `_timed` immutable replacement
for a same-token authority event. `_timed` changes only revision, clock health and
observed_at; origin, authority_observed_at, native tick/failure, component facts and
the activation family are retained. No public or internal API change. Only
observations.py and test_runtime_observations.py were edited for the repair, with
this report appended; authority_store.py remains byte-for-byte at the v1 hash.

Focused GREEN using the identical command exited 0: **1 passed, 1 warning in 0.75s**.
Full Task1 regression was run once after the repair and test formatting:
`.venv/bin/pytest tests/unit/privacy/test_runtime_observations.py tests/unit/privacy/test_authority_store.py tests/unit/privacy/test_native_atomic.py -q`
exited 0: **48 passed, 1 warning in 1.89s**.

`.venv/bin/mypy --strict apps/core/src/tuntun_core/services/privacy/observations.py apps/core/src/tuntun_core/services/privacy/authority_store.py`
exited 0: **Success: no issues found in 2 source files**.

Initial scoped Ruff check reported only the new test's local import ordering. That
mechanical import order was corrected after the regression, with no behavioral or
production changes. Final commands:
- `.venv/bin/ruff check apps/core/src/tuntun_core/services/privacy/observations.py apps/core/src/tuntun_core/services/privacy/authority_store.py tests/unit/privacy/test_runtime_observations.py`: exit 0, **All checks passed!**
- `.venv/bin/ruff format --check apps/core/src/tuntun_core/services/privacy/observations.py apps/core/src/tuntun_core/services/privacy/authority_store.py tests/unit/privacy/test_runtime_observations.py`: exit 0, **3 files already formatted**.

Inherited LangChain warning and unused mypy override note remain unchanged.
All repair terminal handles completed: 77213 RED; 29382 focused GREEN; 51925 format;
91375 regression; 63037 mypy; 55886 initial Ruff ordering finding; 28442 format check;
84384 pre-import-order hashes; 16733 final Ruff; 7655 final format check; 17003 final
hashes. No terminal or child agent remains running.

Final v2 SHA-256 (supersedes earlier frozen source/test hashes):
- observations.py: `3afb40c067608445a9062475252e2eab78086a33ec00a6941fbbe1ab6b6cba83`
- authority_store.py: `d0ee84b9dec8bd23b6b808eb9d99f9af619733a9b6f83c2622e02cd2f48ec935`
- test_runtime_observations.py: `849ac0c055656b38f2600648a6d247bcb1a63bbbdcd56f061736964b64de76d0`

Repair self-review: no lock, ownership, capacity, receipt validation, source identity,
native policy or cancellation behavior changed. Same-token events now invalidate
prepared snapshots and retain the latest accepted chronology watermark, while faults
remain sticky. The single review-v1 Important issue is repaired; independent v2
review is pending root coordination. No new known concerns or out-of-scope actions.
