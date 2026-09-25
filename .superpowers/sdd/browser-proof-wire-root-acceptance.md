# Browser proof wire — ROOT acceptance

2026-09-23: narrow source/offline repair accepted, uncommitted at HEAD
f779ee813929fdcf142d4adc681d2704c83f3a09. Not first-owner, recovery, installed/home,
full Phase 1 or whole-branch acceptance.

## Requirements and scope

ROOT confirmed the actual default client sends incompatible assertion/JWK envelopes
and JWT-like proofs to strict existing server contracts. The adopted minor spec and
complete-code plan were read and self-reviewed before fresh implementation dispatch.
Exact dirty-file beforeimage SHA2566f019de79445be4ca8013bb01d9705bac17c4f3a49664053813349cc3e14737c
is preserved; review uses that beforeimage, not unrelated Git-HEAD differences.

Producer now emits padded standard base64 only for outer assertion/public-JWK API
fields; public JWK includes only crv,kty,x,y. View offsets and nullable handles stay
correct. Native challenge/credential IDs and DPoP segments stay base64url. Tuntun
proof includes ordered ath,body_sha256,htm,htu,iat,jti,nonce,v and signs raw payload
bytes. No server contract, private key extractability, RP, dependency or config change.

Actual createAdminApiClient default signer and browser transport are exercised with
synthetic native credential/fetch boundaries, real ephemeral WebCrypto and unchanged
Python DTO/JWK/DPoP validators. Coverage includes login, shared step-up assertions,
GET and exact nonempty POST bodies, nonce rotation and method/URL/token/body/nonce
tampering. It is not real browser/authenticator or real HTTP server session evidence.

## RED, correction, verification and review

Implementer observed four old-source failures before production edits. Intermediate
11pass/1fail exposed a new test-plan mistake: strict Python-object UUID validation,
not the actual HTTP JSON validation. ROOT matched api/routes/owner_auth.py:347 and
fed captured exact POST bytes to model_validate_json(strict=True). No normalization
or server weakening. Plan/brief corrected; author report retains accurate history.

Fresh ROOT combined command:
`.venv/bin/python -m pytest tests/security/test_owner_browser_wire.py tests/security/test_loopback_dpop.py -q -s`
passed12, exit0,0.52s at5dfb88, after independent COMPLIANT/APPROVED source review.
Earlier fresh12gate9ebba2 agrees. Node --check harness181295 succeeded. Ruff check
and format-check bc541e passed. Source-aware strict no-incremental/no-cache mypy
on the new Python test a244e8 passed, with unused-native-module-override note.
Native-transform ExperimentalWarning and inherited LangChain warning remain visible;
they are retained in the review noise rollup, not hidden or treated as failures.

Independent task review browser-proof-wire-task-review.md: no Critical/Important.
Review's cannot-verify items (Vitest/typecheck, real browser/native, live integration)
remain explicitly unclaimed. Full frontend tooling is unavailable without dependency
installation, which remains held. Whole-branch review remains a full-Phase1 gate.

Scoped before-relative diff check e99885 passed. Final three hashes are recorded in
browser-proof-wire-final.sha256. All20 prior time/shared/timer/release/console hashes
were preserved at e99885. Author and ROOT jobs terminal; ROOT owns runtime again.
No Git writes, installs, network/listeners, native authentication, installed data,
real credentials, provider/robot or VPN operations.

## Remaining work

Approved owner-lockout candidate/factor/retirement/qualification and first-owner
genesis/closure are not implemented by this repair. Connected async presence repair
has its own adopted spec and source-only plan. Installed owner/Edge separation is a
major design question now asked asynchronously; no approval inferred. Other existing
major decisions, real commissioning and timed release gates remain.
