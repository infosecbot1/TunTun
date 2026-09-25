# Task 25 slice: whole-profile encrypted local export

## Objective

Replace the accepted metadata-only `profile.export` payload with the policy-authorized,
human-readable whole-profile projection required by Master Task 25 / C08, while preserving
the existing TTBK1 local-slot encryption, verification-before-publication, and authenticated
one-time `Cache-Control: no-store` result boundary.

This is an offline software slice. Do not touch Reachy hardware, Keychain, provider accounts,
network services, external recipients, private signing keys, `/opt`, or GitHub. Do not commit.

## Authoritative requirements

- Master anchor: `docs/superpowers/plans/2026-08-27-tuntun-phase1-anchor.md`, Task 25.
- Detailed plan: `docs/superpowers/plans/2026-08-27-tuntun-phase1-control-console-execution.md`, Task C08.
- Current accepted baseline: commit `1751c4c`; metadata-only export landed in `a7e6541`.
- Main production paths:
  - `apps/core/src/tuntun_core/services/data_lifecycle/export.py`
  - `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`
  - `apps/core/src/tuntun_core/adapters/sqlcipher/profile_crypto.py`
  - `tests/integration/data_lifecycle/test_export_delete.py`

## In scope

1. Produce a strict, deterministic nested `tuntun.profile-export.v1` JSON document rather
   than `tuntun.profile-export.metadata.v1` / `profile-metadata-only`.
2. Preserve the existing four manifest sections exactly:
   `profile`, `persona`, `consents`, `memories`. Do not broaden the transfer manifest in this
   slice. Put only genuinely human-readable/account-state metadata under those sections.
3. Include the selected profile's authorized data, using explicit DTO/projection fields rather
   than raw row dumps:
   - profile core metadata plus decrypted display label;
   - decrypted persona traits;
   - bounded consent receipt history and current state;
   - enrollment metadata, including biometric metadata but never biometric material;
   - bounded memory record and proposal metadata, with body text only when the canonical
     memory projection policy authorizes the authenticated actor to read it;
   - bounded, content-minimized credential/challenge/session/timer and lifecycle/backup/audit
     summaries where the current schema has profile-linked records and the values are useful to
     the subject. If a category cannot be safely/accurately linked in this slice, represent a
     closed availability/count summary; never infer or dump unrelated rows.
4. Keep current command, action-binding, household, profile-version, result-grant, receipt,
   expiry, and source-binding checks. A substituted command must be rejected before any profile
   projection read/decryption.
5. Add the minimum explicit profile-crypto operation needed to open a display label, bound to
   household, subject, profile version, purpose, and key ID like the existing traits operation.
6. Keep the 1 MiB canonical plaintext cap and 2 MiB action-result archive cap. Every list and
   string in the new document must have an explicit conservative cap, deterministic ordering,
   exact built-in JSON scalar types, and a closed field set. Reject extra keys, bool-as-int,
   non-finite numbers, invalid UUID/time values, duplicate identities, and malformed rows.
7. Preserve local-slot-only TTBK1 output and verify/decrypt the archive against independently
   obtained local identity before returning the result.

## Mandatory exclusions / redactions

The decrypted document and archive plaintext must never contain:

- provider credentials, provider request/response bodies, access/refresh tokens, API keys;
- TLS/private signing/passkey private material or owner recovery codes/private keys;
- password/PIN/recovery verifiers, salts, HMACs, wrapped grants, challenge secrets, signatures,
  binding commitments, cookies, session tokens, or authenticator credential public-key blobs;
- biometric ciphertext, nonce, wrapped DEK, template/vector/embedding values;
- memory embeddings or vector payloads;
- raw audio, video, image/frame/media, transcripts, raw prompts, or conversation bodies;
- audit payload bodies or internal payload commitments/record-chain authentication material.

IDs exposed in the authorized human-readable export must be necessary profile-owned record IDs,
not provider/internal secret identifiers. Prefer counts and states where an ID is not useful.

## Authorization invariant

Do not grant memory-body visibility merely because the actor is an owner/admin. Reuse the
canonical `LocalMemoryQueryService` / `authorize_record_body` policy (or an equally exact
policy port) per selected record. Metadata may be projected when authorized, but an unauthorized
body must be omitted/redacted deterministically. Child-memory consent and current profile/audience
checks must still apply. Preserve current action-binding semantics; do not expand cross-profile
authority in this slice.

## Transaction and race invariants

- Validate exact action binding and parameters before source access.
- The source must revalidate household, active state, expected profile version, and current actor
  authority while selecting rows.
- Do not hold a SQL transaction across awaited decryption or policy calls. Select bounded frozen
  snapshots, roll back the read UOW, then authorize/decrypt; revalidate exact row/version/current
  authority before emitting any body.
- A profile/version/consent/audience drift must fail closed or omit the now-unauthorized body; it
  must never leak stale content.
- Preserve caller cancellation. Convert malformed/corrupt durable data to content-free failures.

## Required TDD evidence

Write failing tests first, then implement minimally. At minimum cover:

1. A real SQLCipher-backed whole-profile export decrypts from TTBK1 and has the exact new schema,
   four sections, display label/persona, consent/enrollment metadata, memory metadata and an
   authorized memory body.
2. Forbidden sentinel values placed in verifier/salt/HMAC/credential/biometric/vector/media/
   transcript/provider/audit-body fields are absent from the canonical decrypted JSON and raw
   encrypted archive bytes.
3. Memory-body authorization matrix: self/public/household/personal cases, another adult/private
   case, child consent present/absent as supported by existing policy. Unauthorized bodies are
   not decrypted (spy/call assertion), not merely removed after decryption.
4. Binding/parameter/profile/household/version substitution is rejected before source reads and
   decryption.
5. Empty categories, cap boundary/overflow, malformed rows, extra fields, bool-as-int, Unicode,
   deterministic ordering/canonical bytes, wrong local key, and archive verification failure.
6. Existing one-record `memory.export`, TTBK1, result-consumption, deletion, and profile-export
   security regressions remain green.

Run focused tests throughout, then the relevant lifecycle/security suite plus Ruff formatting and
check, strict mypy on changed production files, Python compilation, and `git diff --check`.

## Out of scope / later slices

- External/fresh-Mac export recipients and recovery keys.
- `tuntunctl profile export|delete` CLI.
- Admin API/UI routes.
- Physical Keychain/lifecycle drills and target-Mac evidence.
- Profile deletion changes, backup restore changes, or broad schema migrations unless an existing
  profile-linked field is impossible to query safely without a minimal additive index.

## Handoff

Leave all changes unstaged and uncommitted. Write a concise report to
`.superpowers/sdd/task-25-whole-profile-export-report.md` with changed files, red/green evidence,
schema/redaction decisions, tests/static checks, and any residual gaps. End the agent response
with `DONE`, or `BLOCKED` plus exact evidence.
