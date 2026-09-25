# Owner browser proof wire compatibility

Status: adopted minor compatibility repair under the user's delegated small-design authority.
This is a connected prerequisite for approved owner recovery and ordinary passkey login,
not completion of recovery, onboarding, installed commissioning or Phase 1.

## Observed failure

The called default browser client exports WebCrypto JWK metadata and base64url-encodes
the JSON and assertion API binaries. The existing server requires canonical padded
standard base64 and exactly the public P-256 JWK members `crv,kty,x,y`.
The browser also sends a JWT-like proof (`bht`, header.payload signing input); the
server's existing LoopbackDpopVerifier expects the purpose-separated Tuntun format.
Injected `signProof` tests do not cover the actual default signer.

## Scope and invariant

Repair only the browser producer to meet the existing strict server contract.
Do not weaken server parsing, expose private keys, add dependencies, alter ordinary
passkey assurance, change time policy, or modify installed composition.

- Every outer assertion API binary uses canonical padded standard base64, including
  optional non-null userHandle. Preserve ArrayBuffer-view offset and length.
- Export only `crv,kty,x,y` from the generated public P-256 key; encode this public
  JSON using canonical padded standard base64. Private keys remain non-exportable.
- Preserve unpadded base64url for JWK coordinates, native WebAuthn JSON challenge and
  descriptor IDs, and Tuntun DPoP hash/payload/signature segments.
- Emit `tuntun-dpop-v1.<payload>.<signature>` with canonical sorted JSON fields
  `ath,body_sha256,htm,htu,iat,jti,nonce,v`, where `v` is 1. Sign the raw canonical
  UTF-8 payload bytes with ECDSA P-256/SHA-256, not a JWT header or encoded segment.
- Preserve exact request method, absolute canonical URL, token, nonce and body binding.

## Verification

Test first through the actual createAdminApiClient login and default signer, with
synthetic navigator credentials and fetch responses and real ephemeral WebCrypto.
Pass captured wire values to the actual Python request DTO, public-JWK validator and
DPoP verifier. Positive tests must not supply signProof, normalize the producer's
output, or copy the verifier. Negative binding tests retain fail-closed semantics.
Test shared step-up assertion encoding and nonce rotation where the public client
can exercise them without unrelated changes.

Use the existing Python environment and existing Node native TypeScript transform;
scope its extensionless resolver to this repository's API source directory. Missing
runtime capability fails clearly; no silent skip, install or Node-floor change.
Native Node transform warnings remain reported. Full Vitest/typecheck is not claimed
without the unavailable project dependencies.

All tests are in-process/offline using fixed fixture time. No listeners, browser,
native authentication, installed database/Keychain, real credentials, provider,
Reachy, network or VPN operation. No Git writes. Preserve unrelated dirty work.
Independent source review and fresh root verification precede acceptance.
