# Approval stateless token codec — independent review v1

## Verdict

- **Spec: Compliant.** The frozen two-file Task4A component implements the exact
  request-handle and list-cursor formats, cryptographic separation, canonical
  scope binding, strict reconstruction and session/time admission required by the
  brief. No Critical, Important or Minor finding was identified.
- **Quality: Approved.** The implementation is compact, fail-closed and
  independently testable. Its public surface does not claim resolver admission,
  mutation authority, storage provenance or issuance-time deadline selection.
- This verdict is for the pure token codec only. It is not Task4B resolver,
  Task6 reader/call-site, connected HTTP, installed composition or whole-increment
  acceptance.

## Findings

### Critical

None.

### Important

None.

### Minor

None.

## Spec evidence

- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py:118-143`
  requires exact constructor material and derives two AES-GCM keys with the fixed
  HKDF-SHA256 salt and distinct request/cursor info strings. Nonces are fresh
  12-byte `os.urandom` values at `:209` and `:251`; no nonce, root or private
  signer material is persisted or exposed.
- `owner_approval_tokens.py:154-177` builds canonical AAD from household, owner,
  admin session, all three generations, loopback mode, exact absent LAN origin,
  normalized authentication/absolute times, source key ID and distinct purpose.
  Cursor AAD additionally includes nullable state/kind/risk, limit and the fixed
  ordering literal, while deliberately excluding `filters.cursor`. Current idle
  expiry is correctly checked at `:180-194` rather than embedded in AAD.
- `owner_approval_tokens.py:196-234` emits and opens the exact 51-byte request
  plaintext and 114-character token. Namespace and flag values are closed;
  absent target requires zero bytes, while the present bit preserves a real zero
  UUID. The reconstructed `ApprovalRequestKey` reruns its immutable version-1
  invariant.
- `owner_approval_tokens.py:236-273` emits and opens the exact 61-byte cursor
  plaintext and 127-character token. The created timestamp retains the canonical
  27-byte UTC storage form, including valid pre-epoch creation dates, while expiry
  remains unsigned epoch microseconds.
- `_decode` at `:95-106` enforces the public pre-decrypt bound, exact format
  length, ASCII base64url alphabet, no padding and canonical trailing bits before
  authenticated decryption. Both open methods collapse malformed, unauthenticated,
  overflow and reconstructed-value failures to the content-free
  `PermissionError("owner_approval_token_invalid")`.
- `_utc`, `_expiry_integer`, `_model` and the target post-init checks at `:37-92`
  enforce exact classes, UTC targets/current time, integer-only microseconds,
  original Pydantic scalar representations and revalidation of copied,
  constructed or frozen-bypassed values. Equivalent-offset principal timestamps
  remain intentionally interoperable through canonical UTC AAD.
- Session bounds at `:180-194` correctly allow opening at authentication time,
  reject exact token expiry, and require current idle and absolute validity. Seal
  admits expiry only after authentication and no later than either current session
  limit. The codec neither samples a clock nor invents an issuance time.

## Test and quality evidence

The supplied tests derive only synthetic keys and independently inspect/decrypt
the fixed layouts. They cover both namespaces; absent, real-zero and nonzero
targets; both pending-at-issuance states; random nonces; every finite nullable
filter vocabulary; cursor-text exclusion; all AAD identity/generation bindings;
wrong root/key/household; nonce/ciphertext/tag and purpose tampering; malformed and
authenticated-invalid payloads; exact time/session boundaries; model corruption;
scalar subclasses; old cursor creation; and public opaque DTO length/character
contracts. In particular, the authenticated-malformation cases exercise invalid
format, namespace, flags, absent-target shape, version, created text, lengths and
unrepresentable expiry rather than relying only on unauthenticated byte changes.

The author reports a behavioral 70-failure RED against an importable seam, then
75 passing isolated real-crypto cases, clean Ruff/format and strict mypy. The
reported final frozen hashes match the review packet supplied by root:

```text
2d6865823722a4331f9d40bd310ac694565a326c3deebd9c6dddeb3736318bcb  apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_tokens.py
43c1a06e0581be4175b8d13fa6d715669f20e3d990d32fdbb624f84cc89d7b7d  tests/unit/api/test_owner_approval_tokens.py
```

Those command results are author evidence, not independently rerun claims. Per
the review brief, I did not duplicate the suite because complete packet inspection
left no concrete unaddressed doubt requiring a focused execution. Root's fresh
isolated gate remains separate acceptance evidence.

## Boundary / cannot verify here

- Task6 must compute each supplied expiry from its captured clock as the minimum
  of five minutes, current idle expiry, absolute expiry and—only for a currently
  pending request—the pending deadline. Historical handles/cursors omit elapsed
  historical request deadlines. The clockless codec intentionally cannot prove
  that call-site clamp or the planned post-exit fence.
- Task4B must resolve the authenticated key/target against current sources and
  retain existing guardian, consent and state admission. A successfully opened
  token is session-scoped metadata, not mutation authorization.
- This review does not establish private-body or SQL behavior, legacy fallback,
  current authority, producer/reader composition, HTTP installation or whole-flow
  provenance; none belongs in this component.

## Assessment

- **Spec compliance:** Approved.
- **Task quality:** Approved.
- **Scope qualification:** Pure Task4A token codec only; no downstream acceptance
  is inferred.
