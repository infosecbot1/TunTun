# Owner approval reader — narrow HTTP fixture rereview

Date: 2026-09-22

Reviewed inputs:

- `owner-approval-reader-http-fixture-fix.diff`, SHA-256
  `3de17c78fc1c6b7a4fb4c940ef5de530f22768d28521b3a327e72fbb3d901272`;
- appended `owner-approval-reader-report.md`, SHA-256
  `55a27deef78062d2601c2b65a86cbb054bf27576c5b6b755bceed1dbce3f9639`;
- prior v3 review, SHA-256
  `6f4e1983309351cdb01f66261b8787fcdb0a5fcd7f914299c4b43ea12da5e9b9`;
- final HTTP test, SHA-256
  `931f77a6351826a49f869fec869d9f191f4d7a9f3a8f79b00d1d716a96984227`;
- unchanged storage test, SHA-256
  `bcc6f4286ce4e6cf3a3bd550aad0694811f4a591a0bb4886c4e449269006c3b6`.

This rereview was read-only. I did not import, collect, run tests, execute SQL, use
Git/network, or edit source/tests.

## Verdicts

- **Spec compliance: Approved for the bounded fixture repair.** The sole Important
  v3 finding is resolved without weakening token, proof, nonce, or session binding.
- **Test-source quality: Approved.** The helper is shared by both affected fixtures,
  delegates to the real verifier, and carries the verifier-issued nonce forward.
- **Task 6 acceptance: Not yet established.** This approves only the authoring
  fixture repair. Reader production and the full RED/GREEN/acceptance gates remain
  outside this review.

## Finding reconciliation

The previous defect is resolved. `_verify_login` builds a real
`LoopbackProofRequest` with the issued token and nonce, the login-created P-256
private key, a unique JTI, exact `GET`, canonical approval URL, and empty body, then
calls the production session verifier and returns its actual principal and rotated
nonce (`tests/integration/test_owner_approval_http.py:161-185`). This matches
`verify_once`, which verifies those bindings, atomically rotates the nonce, reloads
the current session principal and WebAuthn session authority, commits, and returns
`LoopbackProofVerification` (`apps/core/src/tuntun_core/services/auth/owner_passkeys.py:302-343`).

Both `_runtime` and `_child_runtime` now construct `OwnerRequestContext` from the
returned principal and store `next_nonce` in `_Runtime`
(`test_owner_approval_http.py:247-272`, `:335-365`). The next signed HTTP request
therefore uses the rotated nonce, and `_Runtime.signed` continues replacing it with
the response's next `dpop-nonce` (`:90-99`, `:369-392`). No harness principal is
substituted for the HTTP-authenticated principal, and every later request still
passes through the normal HTTP proof middleware.

## Findings

### Critical

None.

### Important

None.

### Minor

None.

## Evidence and qualifications

- Root's supplied exact-node evidence distinguishes the earlier fixture failure
  (`088ebb`) from the post-repair genuine connected behavioral RED (`287366`): the
  repaired fixture reaches the endpoint and receives the expected current
  `503 owner_read_unavailable`. I did not rerun either node.
- Supplied Ruff check and format handles `85447e` and `e5b394` passed on the final
  hashes. Those results establish static cleanliness only.
- No production reader exists in this authoring phase, so future `200` behavior,
  the remaining HTTP matrix, SQL semantics, and full Task 6 acceptance are still
  unverified.
