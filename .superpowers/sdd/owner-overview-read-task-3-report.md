# Owner Overview Task 3 implementation report

2026-09-21. Four assigned files only, plus this report. Production selector and reader were reviewed/frozen before this task; neither was edited. No actively edited Task 1 snapshot tests or dependent Task 2 tests were imported/collected. No Git, installed DB, listener, network, native/Reachy or actual provider/lifecycle operation was used.

## Change and evidence boundaries

- Production builder imports/constructs `SqlOwnerOverviewReader` using its existing exact household/factory/clock/production auth/ConsentService and assigns only the overview slot. All other bindings and builder signatures remain unchanged.
- Unit composition captures all five exact identities and calls the bound overview reader. Only Overview is removed from unavailable inventories (four remaining).
- Root-adjudicated fixture correction: the legacy storage runtime deliberately retains an invalid adult FACE consent. Its Overview must still fail 503, now through the exact concrete reader. Added all exact reader identity assertions and kept the original corrupt-consent, no-store/error-body and other assertions unchanged. No synthetic later receipt was added to conceal the corrupt source. The clean new HTTP fixture independently proves healthy 200/counts.
- New HTTP fixture uses actual ProductionContainer, its source accessors, actual passkey login and signed DPoP requests against an in-process ASGI transport, private head-migrated SQLCipher, canonical synthetic encrypted owner label, and exact source graph. It does not import another HTTP module's private runtime. Cleanup releases its own Core lease and closes its factory on all exits; secondary cleanup failures are attached without replacing a primary exception.
- Twelve connected cases cover healthy exact five-field/no-store response; unauthenticated 401; signed revoked/expired consent; total versus active and foreign exclusion without label decryption; corrupt/overflow/future metadata 503 with no partial counts; actual ordinary post-reader auth revocation 401; nonce rotation and successful sequential proofs while reader UoWs roll back and separate auth UoWs commit; real open/external-pending preparation counts before/after expiry.
- The terminal-route witness first records both actual same-UoW reader authorizations, then revokes only on subsequent ordinary route auth with factory ownership released. It does not confuse initial dependency auth with terminal revalidation.
- Pending-operation fixture uses actual owner mutation **prepare**, real passkey step-up, actual grant consumption, claim writer and prepared transition, then signed GET. It does not dispatch a provider or perform deletion. Task 1's independent I2 test owns the actual coordinator/external-dispatch pause witness; this HTTP test is intentionally a separate persisted-writer→reader proof. The synthetic clock advances beyond preparation expiry while retaining session validity; request proof timestamps advance with it.

## RED, corrections and GREEN

1. Verified new HTTP path absent (`bb45ae`) before creation; existing beforecopies were root-verified in the brief. Initial command `.venv/bin/pytest tests/integration/test_owner_overview_http.py -q --tb=short`, before builder change: session `71660`, terminal `f00350`, exit 1; expected signed 503 instead of 200, one existing LangGraph warning, 1.56s.
2. After wiring, the new fixture initially remained unavailable. A bounded direct diagnostic exposed its legacy passkey helper's 20-byte dummy label failing the real Profile shape, not a production reader defect (`69267/73cf05`). Corrected only the new fixture to seed a canonical ProfileCrypto envelope, matching the existing metadata fixture pattern, then removed the diagnostic wrapper.
3. `.venv/bin/pytest tests/integration/test_owner_overview_http.py tests/unit/api/test_owner_read_composition.py -q --tb=short`: `26033/0013ba`, exit 0, 10 passed/one existing warning, 4.90s.
4. Expanded HTTP run `90789/759210`: 10 passed, two fixture failures. Old shared proof helper used a fixed iat after clock advance; step-up reused the login sign counter. New local signed-request helper uses actual synthetic clock iat and a fresh proof signature, and step-up uses counter 3. Also fixed the preparation's proposal identifier access to its actual binding property. No production change or authentication weakening.
5. Self-review corrected the terminal-auth test to prove the true post-reader stage, rather than revoking during initial dependency auth.
6. `.venv/bin/pytest tests/integration/test_owner_overview_http.py -q -k 'preparation or terminal_route' --tb=short`: `12701/0f38aa`, exit 0, 3 passed/9 deselected/one existing warning, 14.55s.

## Final gates

- Full assigned command completed as session `62562`:
  `.venv/bin/pytest tests/integration/test_owner_overview_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py -q --tb=short`.
  Result `7d24d1`: **199 passed**, one existing LangGraph pending-deprecation warning, 120.83s. Final poll `a4eeef` confirmed terminal exit 0 (the prior result had finished test output but still returned a live session).
- `.venv/bin/ruff check apps/core/src/tuntun_core/bootstrap/owner_read_views.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/test_owner_overview_http.py`: `c6cb4a`, exit 0, all checks passed.
- Same four paths with `.venv/bin/ruff format --check`: `8ca9e2`, exit 0, four files already formatted.
- `.venv/bin/mypy --strict apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py`: `98628/4e82ba`, exit 0, no issues in three production files; existing unused LocalAuthentication configuration-section note. Those production bytes have not changed since.
- Self-review read the complete exact before-relative existing-file diff (`d60dd7`); only the intended import/construction/binding, exact spy and unavailable-inventory/real-corrupt-source assertions changed. New fixture was checked for actual auth/source identities, complete cleanup, stage witnesses and no private-body output. No known production concern found; independent review remains required.

## Final-byte hashes

Captured by `cda24f`; all four files frozen while the covering gate runs:

- Builder: `32df2db92123f3839ad3ca8d368f9b66b6e411f071463a278e8f47b42392a2ca`.
- Unit composition: `a60ea02e987c4d84eb76c6f192655ca62863f748fdf80ff4be7681042b62515a`.
- Storage runtime: `72586f34e83c3bf87c3699ec02c748fc1b240f0fbee3f6d9cf0143c9cd9ffffd`.
- New HTTP: `288b7cb4145b2cb1c2d4a28d117cc5f05ab8fa4b011f4bbb03abf442b1539d23`.

Post-gate hash check `0058d1` confirms all four hashes above unchanged. Every tool/test handle is terminal; no live handles remain. All four paths remain frozen for independent review.

Status: DONE with no known implementation concern; independent Task 3/whole-increment acceptance remains required. Installed owner-app assembly and home commissioning remain unfinished; this task makes no installed/live acceptance claim.
