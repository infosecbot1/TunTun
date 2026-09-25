# Owner consent reader — final integrated review

Review the complete owner-consent increment against:

- `docs/superpowers/specs/2026-09-21-owner-consent-reader-design.md` (normative).
- `docs/superpowers/plans/2026-09-21-owner-consent-reader.md` (four tasks and root gates).
- All four task reports, their latest independent reviews, and
  `owner-consent-reader-root-verification.md` in this directory.
- The unique frozen final diff/hash package named in the dispatch.

This is a baseline-aware increment over pre-existing accepted dirty work, not a
commit range. Base and HEAD are f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Judge cross-component correctness rather than repeating completed task reviews.
Read the package once and use focused surrounding-source inspection only for a
concrete named integration risk. Do not rerun the reported suites.

## Binding constraints

No Git writes, installs/downloads, listeners/browser sessions, SSH/VPN, robot,
provider, recording, installed DB/Keychain/credentials or commissioning operations.
Use existing offline dependencies and private synthetic SQLCipher/transport/DOM
fixtures. Preserve all prior dirty work and accepted increments.

Existing admission APIs and grant/revoke paths remain unchanged. No unrelated
unavailable port or capability/SSE/transport is enabled. Maximum list size stays
eight; no private actor, guardian, receipt/key IDs, signatures, policy/disclosure
bodies, labels or biometric/memory bodies are added.

## Integrated requirements

1. Canonical latest-receipt authentication is additive, preserves legacy admission,
   uses the exact six-state precedence and seven/eight-purpose applicability, and
   never resurrects an older grant. Missing and negative states retain truthful
   dates and authority meaning.
2. Server DTO, generated artifacts and browser guard agree on the closed read-only
   projection. Mutation receipt wire schema is unchanged. The documented atomic
   pre-availability correction does not claim mixed-version deployment support.
3. Real runtime passes the existing canonical ConsentService into one rollback-only
   reader. Current-owner checks, scoped active profile, receipt assessments and
   fresh terminal checks share the actual UoW; no write/body/decryption or alternate
   authentication path is introduced. Fixed observation time and earliest future
   transition remain coherent across asynchronous work, including terminal authority
   await. Corruption and malformed trusted DTOs fail uniformly without partial data.
4. The real authenticated route reconstructs exact nested models, guards equality
   and preserves post-await owner validation. Actual P256/ASGI composition tests
   must prove supported reads, malformed/corrupt denial and unrelated-port behavior.
5. The real facade and App preserve profile/session/capability ownership and reject
   stale publication. English/Hindi read-only disclosure accurately distinguishes
   all states/dates and does not depend on mutation/SSE authority or invent consent.
6. Tests exercise genuine authorities and negative boundaries, not substituted
   successful readers. Consider combined root evidence, retained diagnostics,
   generated scope and dirty-file preservation; do not infer installed readiness.

## Review roll-up

Task1 assessment review was Approved with inherited LangGraph/mypy diagnostics.
Task2-v1 had one Minor fixture-discrimination issue; its v2 review confirms the
nine-distinct-purpose correction. Production/schema remained unchanged. Task4
review was Approved without findings. Task3 review was Approved, retaining a Minor
SQL column-name assertion limitation: canonical SELECT-star can fetch ciphertext;
the decryption trap proves no label decryption, not no ciphertext fetch. Root
517backend/390admin tests passed; combined pytest also reported an already-imported
provider_routes plugin rewrite warning. Root typing/build diagnostics are recorded
in root-verification. Check these claims against their actual files and triage the
retained findings independently.

Actual browser/320px/VoiceOver, installed console transport, provider/robot and
home acceptance remain unqualified. Do not report those as passed. Full Phase1
goal remains active even if this complete increment is accepted offline.

## Output

Source/Git read-only. Only write the review report path named in the dispatch with
apply_patch. Use the requesting-code-review final reviewer template: strengths,
Critical/Important/Minor findings with file:line evidence, plan alignment and a
clear readiness verdict. Interpret readiness as offline acceptance of this whole
increment, not authorization to commit, merge, deploy or complete Phase1. Identify
any missing or indirect evidence explicitly. Return a short verdict and report path.
