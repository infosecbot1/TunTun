# Owner-lockout next component: genuine login evidence

2026-09-24. Source-only preparation; no Python edits/imports/execution, runtime checks, Git, installation, network, native authentication, installed database or cleanup. This is an interface/file map, not implemented qualification or a new acceptance matrix. Paths beginning `C/` mean `apps/core/src/tuntun_core/`.

## Governing sources and bounded outcome

- `.superpowers/sdd/owner-lockout-persistence-design.md:590–679` is the superseding fresh-normal-proof-key addendum. Its earlier assertion-time qualification and recovery-key equality are obsolete.
- `.superpowers/sdd/owner-lockout-qualification-source-map.md` inventories all three remaining steps. Some source line numbers and the old repository insert allowlist in that note predate reservation/candidate work; use current source below.
- `.superpowers/sdd/owner-lockout-retirement-task-seams.md:257–262` explicitly places ordinary-session admission and first-DPoP qualification outside replacement commit.
- `.superpowers/sdd/owner-lockout-task4-current-boundary.md` now records the completed reservation/candidate/factor/replacement components and still lists login evidence, first DPoP and both family writers as remaining adopted integrations.

The smallest coherent next component is **one authenticated immutable login-evidence row written by the real ordinary assertion writer with its real new session**. The run stays `replacement_committed`, revision 4, and no qualification receipt, qualification audit or family permission is created. Multiple genuine logins while pending may each record their own session/challenge evidence. No new public request field, route, token, proof dialect or browser behavior is needed.

## Actual insertion seam

`C/services/auth/owner_passkeys.py:225–312`, `_verify_login_passkey_assertion`, already:

1. Decodes/canonicalizes the fresh normal-session public JWK; loads an open ordinary login challenge and active canonical credential in a read original, then rolls that original back.
2. Authenticates the challenge and its login binding; runs genuine WebAuthn assertion verification outside SQL.
3. In its final original, checks current owner, consumes that same challenge, updates the actual credential counter, inserts `admin_sessions`, inserts `webauthn_session_authorities`, then inserts token/nonce/key into `loopback_session_proofs`.
4. Commits at line 304.

The evidence hook belongs **after the proof insert at lines 294–303, before this same commit**. Keep genuine assertion verification, challenge consumption, counter CAS and all three normal session/proof writes. The hook cannot replace them with supplied booleans or create a second session/writer.

Canonical helpers already present:

- `_require_login_binding`: `owner_passkeys.py:1147`; `_require_same_challenge`: `:1248`.
- `_insert_loopback_proof`: `:1587`; `_insert_webauthn_session_authority`: `:1610`; `_load_loopback_proof`: `:1640`; `_require_webauthn_session_authority`: `:1739`.
- `_decode_proof_key`: `:2215`, calling `dpop.py:106` `canonicalize_p256_jwk_json`. Hash these canonical bytes, not supplied base64 text. Do not require equality with the recovery proof key, and do not add a new key-inequality policy: the ordinary browser supplies a fresh key already.

## Narrow proposed interfaces

These are proposed internal signatures, not existing APIs. Use an exact factory-checked recorder/authority in the lockout-enabled internal composition; missing composition must not be interpreted as an authenticated “no matching run.” Ordinary unmatched logins keep their normal behavior. Public/installed composition is not authorized by this component.

```python
# owner_lockout_ports.py: repository methods, operating only in the borrowed original.
async def find_replacement_credential_in_uow(
    self, credential_id: UUID
) -> OwnerLockoutRun | None: ...

async def record_login_in_uow(
    self,
    run: OwnerLockoutRun,
    *,
    credential: WebAuthnCredentialRecord,       # original assertion credential
    challenge: WebAuthnChallengeRecord,         # original authenticated login challenge
    principal: AdminSessionPrincipal,           # principal just inserted here
    token_sha256: bytes,                        # actual generated token, never raw token
    proof_public_key_p256_jwk_json: bytes,      # exact canonical normal-session key
    now: datetime,                             # fresh evidence-writer observation
) -> OwnerLockoutLoginEvidenceV1: ...

# owner_lockout_records.py: reusable pending/qualified evidence reader.
def parse_login_evidence_columns(
    row: Mapping[str, object],
    run: OwnerLockoutRun,
    authenticator: OwnerLockoutRecordAuthenticator,
) -> OwnerLockoutLoginEvidenceV1: ...
```

The service-level coordinator (suggested private `owner_lockout_login.py`) owns no second factory/commit. It receives the actual writer's bound lease and original, discovers the exact run, validates closed scope, calls the repository recorder, and runs the final fresh guard. The auth service remains transaction owner. Avoid passing a caller-supplied run ID into ordinary login.

### Reverse lookup

Query `owner_lockout_runs.reserved_credential_id` by the actual canonical credential UUID, with `LIMIT 2`, then call `load_in_uow` for the selected ID. The migration already makes `reserved_credential_id` unique. Do **not** filter by proof key, phase, expiry or current owner before authenticating the row: that would turn a corrupt/stale matching run into “ordinary unmatched login.” Zero rows is the only absent result; ambiguity/malformed/authentication failure denies.

- `replacement_committed`: authenticate and validate current scope/effects, then record evidence.
- `replacement_login_verified`: authenticate the existing terminal chain and current scope/effects; ordinary login can proceed without new pending evidence or rewriting the qualification.
- Any other matching phase is inconsistent with login by its committed replacement credential and must not be silently ignored.

### Exact durable facts established by the recorder

1. Reload the exact run and require equality with the caller's authenticated observation. Require phase/revision `replacement_committed`/4, replacement evidence and retirement chain; call `require_current_scope_in_uow(..., committed=True)` and **historical** `require_committed_effects_in_uow`. The latter is `owner_lockout_repositories.py:2131–2210`; immediate postconditions would wrongly reject the legitimate login counter/session changes.
2. Read the actual `webauthn_credentials` row. Match immutable material to the committed candidate/replacement: UUID, bytes/hash, COSE key/hash, user handle, RP/origin, owner/subject/profile scope, owner-admin capability and credential version 1. Require currently unrevoked/nonretired authority, with the genuine assertion writer's actual post-update counter/last-use. The existing historical effects checker alone permits later genuine revocation, so it is **not** the live-login predicate.
3. Read the canonical **login** challenge by exact UUID, including consumed rows; authenticate its snapshot and require all immutable fields equal the original authenticated challenge. The only expected change is `consumed_at == principal.authenticated_at`. Require its actual login purpose/binding/scope/RP/origin and validity at consumption, and no retirement marker. Do not reuse the recovery registration challenge or `find_open_by_id_in_uow`, which correctly rejects a consumed challenge. The normal login challenge has no recovery-epoch column: derive current epoch from the authenticated run/current epoch table, not an invented challenge field.
4. Read the actual newly inserted `admin_sessions`, the exact `webauthn_session_authorities` row and the token-hash-keyed `loopback_session_proofs` row. Check exact session UUID/owner/profile/subject/version/access mode, authentication and expiry times, linked replacement credential/version, authority creation time, canonical proof-key bytes, initial issuance/nonce times and current unrevoked/nonretired state. Check the token identifies this exact session. Read these rows with bounded fixed SQL; do not broaden the retirement-member table allowlist merely to read `webauthn_session_authorities`.
5. Build the existing `OwnerLockoutLoginEvidenceV1` (`owner_lockout_records.py:279`) **from those rows**. Its replacement commitment is `authenticator.commitment("auth.owner-lockout.replacement.v1", run.replacement.canonical())`; its key hash is SHA-256 of the canonical normal-session JWK. Its authentication time is the actual stored session/consumed-challenge time, not a new after-await timestamp. Require `replacement.committed_at <= authenticated_at <= now` and monotonic current observation. The old reservation/candidate/factor deadlines do not expire a committed replacement awaiting login.
6. Seal the exact eight table projections under `auth.owner-lockout.login-evidence.v1`; insert one row, with no upsert/overwrite. Re-read actual SQL, authenticate/parse all projections and links, require equality to the intended evidence, and re-read unchanged run. Any collision or failed readback aborts the whole login writer. A new ordinary login uses a new session/challenge; it does not overwrite lost-response evidence.

The parser should accept authenticated committed/qualified runs and validate the login-to-run replacement/key/generation/time link. Extract the existing login evidence authentication/projection checks from `parse_qualification_columns` (`records.py:1146–1173`) into it; retain the qualification-specific exact session/challenge/key comparisons and upper time bound there. Do not weaken existing qualification validation.

## Custody and clock requirements are part of this component

`deploy/owner_lockout_scope.py:84–156` binds an **exact original** and retains/quarantines it until terminal release. A short `with authority.acquire()` inside the post-insert hook is incorrect: it would release filesystem custody before the outer login commit/close.

For the enabled login writer, acquire the closed lease **outside** the final original's lifetime, bind that exact original before its first native await, authenticate the matching run's installation scope inside it, and keep the lease until `close_original` proves terminal release/outcome. Reuse the existing bounded closure pattern in `owner_lockout_candidate.py`/`recovery.py`; preserve the primary exception, cancellation, committed-but-reply-lost outcome and quarantine behavior. Do not manually close a borrowed original from inside the recorder. WebAuthn stays outside the writer; the existing rate-limit/admission original is not the login writer.

Sample fresh time after awaited scope/effects/readback work and before commit; reject regression below prior observations/run update/authentication time and recheck live session/credential authority. If implementing an additional final ceremony-expiry guard, preserve the real stored consumption timestamp and keep the change scoped to this adopted lockout evidence path; do not silently rewrite all ordinary authentication timing. Repository `now` is an observation, not a reason to restamp normal session/challenge rows. The next DPoP component will need its own actual-proof freshness checks.

## File changes and boundaries

| File | Smallest change |
| --- | --- |
| `C/services/auth/owner_lockout_records.py` | Standalone authenticated login-evidence parser plus shared exact column projection helper; existing V1 schema unchanged. |
| `C/services/auth/owner_lockout_ports.py` | Exact reverse lookup and login recorder ports; needed record/principal type imports without adapter imports. |
| `C/adapters/sqlcipher/owner_lockout_repositories.py` | Fixed reverse lookup; fixed actual login/session/proof reads; exact login-evidence INSERT allowlist, canonical seal/readback and unchanged-run validation. No factory/commit. |
| `C/services/auth/owner_lockout_login.py` (suggested) | Small internal scope/recorder coordinator using only ports/records, fresh observations and the already-held lease. No WebAuthn success substitute or qualification. |
| `C/services/auth/owner_passkeys.py` | Factory-checked collaborator and exact final-writer custody; one post-real-insert evidence call before existing commit. Existing returned session DTO unchanged. |
| `tests/owner_lockout_support.py` and bounded login tests | Compose the real recorder with existing offline closed authority/same factory; call actual ordinary options/assertion, with real replacement private key and distinct normal proof key. No synthetic evidence INSERT. Existing connected candidate test supplies real replacement material. |

Migration `apps/core/migrations/versions/0026_owner_lockout_transaction.py:226–245` already creates the login table/index; no schema change is needed. Existing UPDATE protection is at lines 411–416. The current insert helper allows runs/snapshots/retirement receipts but not login evidence yet; add only `admin_session_id, run_id, login_challenge_id, session_proof_key_sha256, authenticated_at, evidence_json, integrity_key_id, integrity_hmac`.

Composition must register the lockout facade with its existing authenticator/challenge/factor collaborators before the first factory call (`owner_auth_repositories.py:56–88`). The offline fixture does so at `tests/owner_lockout_support.py:1967`. Generic container calls at `bootstrap/container.py:4340,4358` still omit the lockout collaborators; do not describe generic/installed composition as enabled merely because an internal fixture supplies them.

Two concrete implementation hazards:

- **Worker record ownership:** challenge consumption returns a sealed worker data record; direct dataclass equality/type checking against that result can fail despite identical fields. The original preflight challenge/credential are parsed caller-side. For evidence, return packed scalar rows and parse canonically caller-side; authenticate actual SQL, not insert-return objects.
- **Import direction:** `owner_lockout_repositories.py` already imports the quota helper from `owner_passkeys.py`. A new `owner_passkeys → login coordinator → SQL adapter` import creates a cycle. Keep the new coordinator on ports/records and compose adapters externally.

## Handoff after login only

Next, and separately, add first-proof qualification at `owner_passkeys.py:353`, after actual DPoP signature verification, replay/nonce rotation and current principal/WebAuthn session-authority checks, before line 354 commit. It must consume this authenticated session evidence, preserve both original recovery and actual normal proof-key commitments, and atomically append audit/receipt/CAS 4→5 with nonce/replay. Then add independent current-scope qualification guards in both family writers. This document implements or claims none of those steps and opens no public/installed surface.
