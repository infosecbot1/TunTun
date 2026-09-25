# Owner Search Task 1 staged-test report

Date: 2026-09-22

## Status

**DONE means draft authored only.** This is isolated preparation for the future
connected production-composition RED. It is not installed on the current test/import
path, does not release Owner Search implementation work, and does not establish RED,
GREEN, Task 1 acceptance, or owner-approval acceptance.

The only staged test artifact is
`.superpowers/sdd/owner-search-task1-staged-test.py`. Its intended future destination,
after root accepts and freezes the existing owner-approval increment and captures a
fresh Owner Search baseline, is `tests/integration/test_owner_search_http.py`.

## Test and command results

| Item | Result |
| --- | --- |
| `test_authenticated_production_owner_search_is_available` | **NOT RUN** |
| Required future single-node pytest command | **NOT RUN** |
| Pytest collection | **NOT RUN** |
| Python import or compilation | **NOT RUN** |
| Ruff | **NOT RUN** |
| Mypy | **NOT RUN** |
| SQL/runtime execution | **NOT RUN** |

No result is claimed for the expected future connected `503 owner_read_unavailable`
RED. The staged assertion remains the required `200` with the exact Home-route payload
and was not weakened to accept the placeholder response.

## Static source review

The draft was source-read against the complete fixture preflight and the concrete
existing signatures used by `tests/integration/test_owner_overview_http.py`:

- It loads the existing migrated-database and budget-catalog fixture plugins.
- It generates a synthetic P-256 passkey, seeds the actual owner/passkey rows, changes
  the stored RP/origin to the loopback HTTP values, and encrypts the exact owner label
  `Synthetic owner` with the real profile key material.
- It builds one `AsyncUnitOfWorkFactory`, the actual production container, one exact
  loopback `OwnerApiBoundaryConfig`, real production owner auth ports, and
  `build_owner_read_ports` with its complete current keyword dependency set.
- The same factory, key bundle, auth service, boundary object, and production source
  bundles are reused where the composition performs identity checks.
- `create_owner_app` receives only the real boundary/auth/read graph and its existing
  dependency defaults. The draft imports no prospective Owner Search implementation
  module.
- Login completes through the real passkey options and verify routes before the
  fixture yields. The assertion is signed with a separately generated P-256 DPoP key.
- `Runtime.signed_get(path)` uses the identical caller-provided path for both `htu`
  and `client.get`, so `/api/v1/search?query=Home&limit=8` is authenticated with its
  query intact. It updates the stored nonce from every returned signed response.
- The HTTP client exits before the outer cleanup. Cleanup attempts synchronous
  production lease release and then awaits factory close, catches `BaseException`,
  preserves a primary exception or cancellation, and exposes secondary failures as
  notes without detaching work.

## Source assumptions retained from the approved preflight

- `_build_container` continues to return the real `ProductionContainer` and acquire a
  lease that the fixture owns after successful construction; construction itself
  releases that lease on failure before returning an object.
- `metadata_support.Clock()` remains the mutable aware-UTC passkey-compatible clock at
  the catalogue-valid 2026-09-05 instant.
- The passkey seed/helper defaults and HTTP override constants remain those documented
  in the preflight.
- `build_owner_read_ports` still binds the registered public Owner Search route to the
  current unavailable reader until the later authorized production implementation
  increment.
- `OwnerProofNonceMiddleware` continues publishing a replacement DPoP nonce on every
  returned authenticated response, including the expected future route failure.

These are static source assumptions, not executed findings. They must be rechecked
against the fresh accepted baseline when root authorizes installation and execution.

## Artifact integrity

- `.superpowers/sdd/owner-search-task1-staged-test.py`
  - SHA-256: `7d49b84ba6d3cf3cf29f65f6a856ce5c4c1d3689722b1bd431518e604d3e8cfa`
  - Size at staging: 8,726 bytes
  - Lines at staging: 215

The staging report's own exact SHA-256 is necessarily captured in the external
handoff after this file is finalized, avoiding a self-referential hash field.

## Release hold

Do not copy this draft into `tests/`, execute it, or begin Owner Search production
implementation until root has independently accepted and frozen the current
owner-approval increment (including its Task 6/Task 7 shared owner-read binding) and
recorded the next fresh baseline. Once released, the genuine connected `503`-to-`200`
TDD sequence remains mandatory.
