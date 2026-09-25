# Task 1 — native provider privacy admission

Status: DONE; five implementation/test files frozen for independent review.
All changes are uncommitted. Root-owned container and runtime-wiring test files
were not edited. No conflicts were encountered.

## Files

- Added `apps/core/src/tuntun_core/services/providers/privacy_admission.py`.
- Modified `apps/core/src/tuntun_core/services/providers/route_authorization.py`.
- Modified `apps/core/src/tuntun_core/services/providers/gateway.py`.
- Added `tests/integration/providers/test_native_privacy_routes.py`.
- Added `tests/unit/providers/test_native_privacy_gateway.py`.
- Added this report.

## Implementation

Strict immutable binding and native permit capture exact epoch/generation/raw-word
state. Permit construction validates exact authority/binding types and current
open state. The route service accepts keyword `privacy_authority`, captures before
the first await, persists the private binding, checks immediately before the SQL
write, after commit, and after context exit. Consume validates the stored binding
and returns the exact retained permit, or None in explicitly unbound mode.
Suppressed transaction exceptions cannot produce successful returns.

Gateway claim retains and type-checks the consume result. Send and stream check it
before and after network-start bookkeeping, immediately before callback/context
invocation. Existing conservative terminalization handles late rejection;
controlled-search preclaimed policy is unchanged.

Self-review identified one compatibility detail: strict canonical parsing with a
new optional field otherwise rejects old canonical envelopes missing that field.
The parser now accepts the exact old canonical serialization with only
`privacy_binding` absent, preserving every other canonical/schema check. Bound
consumers reject this form with the stable privacy error; unbound mode remains
compatible. This behavior has dedicated RED/GREEN evidence.

## RED evidence

1. Before production changes:
   `.venv/bin/pytest tests/integration/providers/test_native_privacy_routes.py -q --tb=short`
   — exit 1, **1 failed, 1 passed, 2 warnings in 0.86s**. Closed native store with
   valid real SQL route receipts failed with `DID NOT RAISE PermissionError`;
   open positive control passed. To isolate behavior from a missing constructor
   keyword, the initial test injected `_privacy_authority` into the unchanged
   service. Final tests use the required constructor keyword. No missing-interface
   TypeError is claimed as behavioral evidence.
2. Before gateway production edits, using the newly implemented real native permit:
   `.venv/bin/pytest tests/unit/providers/test_native_privacy_gateway.py -q --tb=short`
   — exit 1, **8 failed, 8 passed, 2 warnings in 3.08s**. Both send and stream,
   closure during accounting or network-start, and close/reopen combinations
   failed with `DID NOT RAISE PermissionError`; open/unbound controls passed.
3. Legacy compatibility:
   `.venv/bin/pytest tests/integration/providers/test_native_privacy_routes.py -k legacy -q --tb=short`
   — exit 1, **2 failed, 24 deselected, 2 warnings in 0.88s**. Both observed
   `route_authorization_corrupt` instead of the specified compatibility behavior.
   An earlier draft run failed in test setup because run_sync returned a SQL result;
   corrected to rowcount before this behavioral RED. That setup failure is not
   counted as RED evidence.

## GREEN and static checks

Final focused command:

```text
.venv/bin/pytest tests/integration/providers/test_native_privacy_routes.py tests/unit/providers/test_native_privacy_gateway.py -q --tb=short
```

Exit 0: **54 passed, 2 warnings in 10.92s**.

Covering command:

```text
.venv/bin/pytest tests/integration/providers/test_native_privacy_routes.py tests/unit/providers/test_native_privacy_gateway.py tests/integration/providers/test_route_authorization_once.py tests/unit/providers/test_gateway_ordering.py tests/integration/providers/test_attempt_runner.py -q --tb=short
```

Exit 0: **193 passed, 2 warnings in 32.81s**. Warnings are the inherited LangGraph
pending deprecation and provider_routes pytest assertion-rewrite warning.

`ruff check` on the five files: exit 0, **All checks passed**.
`ruff format --check` on the five files: exit 0, **5 files already formatted**.
`mypy --strict` on the three production files: exit 0, **Success: no issues found
in 3 source files**; only the existing unused LocalAuthentication/Quartz/Security
override note. Commands use the existing `.venv/bin/` executables. Ruff import
sorting/formatting was applied only to the five owned files before these checks.

Tests cover real native authority and private SQLCipher issuance/consumption,
subject/consent/commit/context-exit closure and close/reopen, persisted exact binding,
cross-epoch/generation fences, both binding-mode mismatches, legacy JSON, retained
permit identity, one-use semantics, gateway no-transport rejection and terminal
recording, open/unbound compatibility, type/range validation, and existing SQL
receipt/budget/consent/order/attempt behavior via covering suites.

## Frozen SHA-256

```text
37198e80f21137f3c6a6e4f1e69c690bb6b8f27ee8b12a4a340b3d988151f966  apps/core/src/tuntun_core/services/providers/privacy_admission.py
e335d940c1ccec9ac23f176ea080b742743deb621aa5265824bcbf13ee0bb7f3  apps/core/src/tuntun_core/services/providers/route_authorization.py
0bcbe6df44bfe95b9f2cecbb393f30c9f61dd27f438e54a294bfff6dca45a17c  apps/core/src/tuntun_core/services/providers/gateway.py
748de28e35cdcb59e56ba2c18ef497d6e7190bd0d4bd294e9b5292139153ce46  tests/integration/providers/test_native_privacy_routes.py
088ccf09bbc5e60d6a334278ae20b0a9873274be1ee2790c22f328a9d3328b26  tests/unit/providers/test_native_privacy_gateway.py
```

## Limits / next owner

Root owns production container identity/wiring verification and preservation audit
against the unique pre-existing dirty baseline. Independent review remains required.
This change establishes the generic gateway invocation boundary; it does not make
an arbitrary callback's later socket writes atomic with native closure. Active
transport closure, transport-internal await fences, all-media admission, complete
Privacy Shield, full Phase 1 and home readiness remain open. No network, installed
DB, keys, credentials, devices, providers, dependency installs or Git writes were
used. SQL fixtures and gateway transport/terminal collaborators remain synthetic;
native authority and SQLCipher route transactions are real.

## Final-review correction — full native integer range

The final reviewer/root identified that inherited ContractModel/JCS validation
rejects integers above 2**53-1, while native generation/raw-word values span 62/64
bits. Per the updated approved design, `generation` and `raw_word` now persist as
strict canonical ASCII decimal strings. Generation spans 1..GENERATION_MAX and
raw word spans 0..2**64-1; signs, whitespace, non-ASCII digits, leading zeros,
exponents, non-string inputs and overflow reject. Capture and freshness checks
use exact decimal conversions of the native integers. ContractModel/JCS and
public DTOs are unchanged. This correction touched only privacy_admission.py,
the two owned test files, and this report; route service/gateway hashes remain
unchanged.

Behavioral RED before the fix:

```text
.venv/bin/pytest tests/integration/providers/test_native_privacy_routes.py tests/unit/providers/test_native_privacy_gateway.py -k full_range -q --tb=short
```

Exit 1: **4 failed, 54 deselected, 2 inherited warnings in 0.87s** (session23285).
Real native capture and real SQL authorize/consume roundtrip tests at
initial_generation=(1<<53)+1 and GENERATION_MAX-1 all failed with the Pydantic
ValueError `integer must be in the RFC 8785 safe integer domain` before any
implementation change. These are runtime representation failures, not missing
interfaces.

Focused GREEN, same two-suite command as above without `-k full_range`: exit 0,
**101 passed, 2 inherited warnings in 13.72s** (session14487).
Covering GREEN, exact five-suite command recorded earlier: exit 0,
**240 passed, 2 inherited warnings in 35.83s** (session41675).
All five paths pass Ruff check and format --check (5 already formatted); strict
mypy passes all three production paths, with only the existing unused-platform
override note. Added coverage verifies full numeric ranges, malformed serialized
bindings rejected before consumption, canonical decimal grammar, and retained
native generation fencing. Existing legacy/unbound compatibility tests still pass.

Self-review confirmed no shared canonicalization relaxation, no float conversion,
bounded string lengths before int range checks, exact native-store retention,
and unchanged post-await freshness comparisons apart from decimal conversion.
Files are frozen again for the same independent final reviewer. Prior hashes for
the helper/tests above are superseded by:

```text
ff66603ff4214a26ce3a0ab320361b249f6dcab29bf6757f59548d020c6ebd9f  apps/core/src/tuntun_core/services/providers/privacy_admission.py
e335d940c1ccec9ac23f176ea080b742743deb621aa5265824bcbf13ee0bb7f3  apps/core/src/tuntun_core/services/providers/route_authorization.py
0bcbe6df44bfe95b9f2cecbb393f30c9f61dd27f438e54a294bfff6dca45a17c  apps/core/src/tuntun_core/services/providers/gateway.py
0457d789d2ad3048f11d67a1b8733cb8bb83efc6eeb7655d6f543e732236f36d  tests/integration/providers/test_native_privacy_routes.py
a3a88c7294a2b6ee497412fc5b1e8d69dd7521c167b25088fe3212226fcfc107  tests/unit/providers/test_native_privacy_gateway.py
```

All prior integration limitations remain; this correction does not complete full
Phase 1, Privacy Shield or home readiness.
