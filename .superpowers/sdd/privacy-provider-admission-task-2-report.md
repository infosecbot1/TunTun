# Task 2 — production native privacy wiring

Status: implemented, frozen for independent review; no commits.

## Implementation

`bootstrap/container.py`: the private production authorizer builder accepts an
optional exact native authority and passes it to the route service. The real
ProductionContainer.build call passes the existing privacy_authority created
earlier for its privacy/identity/action-memory runtime. No new store is created;
default disabled mode is unchanged, as are installed entrypoints and worker ports.

`tests/integration/providers/test_gateway_runtime_wiring.py`: enabled composition
fixture with explicitly unused synthetic privacy component/worker ports. A real
native store is opened only through its verified-owner test ceremony; the test
uses actual guest consent, provider-review verification, reservation, signed
privacy and redaction receipt storage, authorizer, gateway and SQL bookkeeping.
The only provider callback is a synthetic recorder. No worker or physical system
is started. Existing disabled-composition test asserts both runtime and authorizer
authority remain None.

## TDD

Full commands and setup corrections are recorded in
`privacy-provider-admission-root-verification.md`.

- Before the three production injection lines: root43474 focused issuance test
  failed DID NOT RAISE with closed native authority and otherwise-valid SQL state.
- Root74224 `.venv/bin/pytest tests/integration/providers/test_gateway_runtime_wiring.py
  -k native_privacy -q --tb=short`:13 intended DID NOT RAISE failures /2 positive
  send+stream passes in10.40s. Task1 interface already existed, factory was unchanged.
- After injection: same native selection root62985 passed15/15 in9.05s.
- Final root60264 `.venv/bin/pytest
  tests/integration/providers/test_gateway_runtime_wiring.py -q --tb=short`:
  **42 passed,2 inherited warnings,15.27s**, exit0, includes the final explicit
  disabled-mode assertions. Warnings are baseline LangGraph deprecation and pytest
  provider_routes assertion-rewrite warning, not suppressed.

Native tests verify exact production store identity, no durable issuance while
closed, allowed open positive send/stream, closure and close/reopen before consume,
after accounting and after network-start await, zero network callbacks/usage
observations when denied, and actual provider-call terminal state (none before
consumption, conservative ambiguous/finished after claim, succeeded when open).

Ruff check and format --check pass on both owned files. Strict mypy root66888
passes container +3Task1 production modules, no issues in4files; existing unused
LocalAuthentication override note remains. No source edits followed the checks;
the only later edit added two disabled-mode test assertions covered by60264.

## Remaining limits

Task1 approval and exact hashes were verified before production edits. This closes
its cross-task binding requirement only after independent Task2 acceptance. Final
integrated source review, combined covering gate and preservation remain pending.
No complete Privacy Shield, active socket cancellation, installed/home/fullPhase1
acceptance follows. Full goal stays active.
