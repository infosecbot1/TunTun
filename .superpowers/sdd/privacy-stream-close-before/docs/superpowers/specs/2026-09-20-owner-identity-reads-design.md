# Concrete owner identity reads — design

2026-09-20. The previous goal turn made progress: async and active-persona coherence repairs are accepted. The full project remains incomplete. This change connects existing owner routes to real read sources without starting a listener.

## Chosen architecture and alternatives

Use the existing owner mutation runtime's exact auth instance, factory, key bundle and clock. Add a focused SQL metadata reader, separately derived opaque profile cursor codec, and a bootstrap read bundle retained as runtime.reads. Four callables become concrete: passkeys, profile detail/list, enrollment detail. Fifteen others raise explicit unavailable errors, never fabricated success DTOs. Existing route sanitization and final authority revalidation remain.

A second auth runtime was rejected because credentials/session state could drift. A new public API or empty DTO placeholders were rejected because the existing contracts suffice and unknown sources must stay unavailable. A generic record-cipher purpose extension is unnecessary for ephemeral cursor encoding; use a distinctly HKDF-derived AEAD key instead.

Small internal composition/API/encoding choices are covered by the user's authority. No routine approval pause. The existing question about inactive profile visibility remains unanswered: profile detail/enrollment for such a subject, any returned or lookahead inactive row in a page, and active=False list requests remain explicitly unavailable. Query filters are never silently rewritten to active=True and no row is silently dropped. Default unfiltered lists work only when the bounded selected page contains no policy-dependent row. This temporary limit stays a delivery gap, not accepted final semantics.

## Source and authority contracts

Metadata queries use a single authorized factory UoW. Check exact context and validated principal, installed household, UUID/filter types and aware UTC clock. Sample time after UoW entry, call the same production auth service's require_current_in_uow, require unchanged exact context and half-open session validity, then query. Detach and validate minimal private immutable snapshots inside run_sync. SELECT only metadata/label fields needed; do not load persona/consent/template payloads. Roll back reads, including exceptions.

Profile SQL uses household predicate plus exact ID or supplied class/active filter, ORDER BY created_at ASC,id ASC, LIMIT limit+1. Timestamps/UUIDs/integers/booleans/blob bounds must be canonical and valid. Validate all bounded rows and scope before any label decode; decode only returned limit rows at exact current version. Return exact ProfileView/ProfileSummaryView with consent_health='unavailable' and stored timestamps. Never substitute observation time. Guest list filter can truthfully return no stored profiles. Corrupt/missing/wrong-household rows raise bounded unavailable.

Real max-page testing exposed the existing async UoW's64 retained record-object limit. The at-most101 validated list rows therefore cross run_sync as fixed primitive tuples, then reconstruct private typed snapshots on the async side. Validation remains inside the worker; no ORM/cursor/record capabilities cross that boundary, query/count/label bounds stay unchanged, and shared async retention limits are not modified. This is a small internal data-transfer correction, not a pagination-policy change.

Cursor payload is version byte1 +27-byte canonical UTC creation time +16-byte UUID; AESGCM with random12-byte nonce and key derived from32-byte profile root using HKDF-SHA256, salt TunTun/owner-profile-cursor/key-split/v1, info TunTun/owner-profile-cursor-aead. Encode nonce+ciphertext as canonical unpadded base64url (96 chars for this fixed layout), within existing DTO cap. AAD binds purpose/order version, source key identity, installed household, admin session/owner ID and owner/profile/session epochs, access mode, authenticated_at and absolute expiry, lan_origin_generation, exact class/active/limit. Exclude mutable idle expiry but always validate current authority/expiry on use. No labels/filter data in clear cursor. Invalid/tampered/noncanonical/cross-scope cursors reject before profile SQL/decryption. Keyset traversal is not a cross-request snapshot guarantee.

Enrollment projection follows owner-enrollment-read-design-input.md exact minimal SQL and eight-step mapping. It reports persisted workflow and the historical approval-specific schedule for its unrevoked exact template, not current recognition eligibility. Never use subject current reminder. Nonapproved/adult/revoked-template schedules are paired nulls; unrevoked child uses its own closed_at+days and exact persisted closed_at+365-day template expiry, with strict binding/time checks. Missing or corrupt approved linkage rejects. The existing accepted365-day request conflicts with DTO strict schedule ordering; keep that edge explicitly unavailable without silently changing days/deadline or public contract. It remains a separate compatibility decision, not a new success claim.

Passkey reads retain the existing service projection. Strengthen its existing passkeys method to use require_current_in_uow (not merely admin-session row validation) before credentials lookup, retaining the same transaction and return DTO. Bootstrap household wrapper rejects another installed household before delegation. This small internal guard ensures concrete read composition cannot expose passkey metadata after the login credential binding drifts.

## Exact Unicode profile read labels (small authorized correction)

Real-source testing exposed that inherited recursive NFC normalization changes a valid stored decomposed label (Cafe\u0301) to a different string. Exact-label export/delete confirmation already preserves raw Unicode; read responses must preserve the same stored value. Add a narrowly scoped exemption in ProfileSummaryView (inherited by ProfileView) and preserve nested raw profile inputs through ProfileListView so both Python and JSON validation retain exact labels. Follow the existing ExactLabelMutationRequest pattern and retain strict types, bounds, control-character/UTF-8 validation, unknown-field rejection, all field schemas, and normalization of other values. Do not use unchecked model construction, serializer injection, or reject otherwise valid decomposed labels. This is a small behavior repair covered by user authorization, not a schema/privacy-policy change. Task4 owns only profile_consent_dtos.py and its new focused contract tests; source and HTTP tests prove end-to-end fidelity.

## Verification and boundaries

TDD expected failures before production. Real synthetic SQLCipher and production owner-session/credential authority for source tests; pure real AEAD unit tests for cursors. In-process ASGI tests, no socket. Cover mixed scope, stale authority, invalid rows/cursors, exact-version updated labels, stable ordering, no lookahead decrypt, no read mutation, schedule history and unavailable routes. Independent scoped task and final integrated reviews, root broad regressions, static gates and hash preservation. Existing inherited warning remains disclosed, no suppression or installs.

## Global Constraints

- Existing .venv only; no installs/network/new venv.
- No production data/secrets/Keychain/providers/hardware/listener/activation/release.
- No staging/commits/reset/clean/reclone/push/merge. Preserve all prior dirty work.
- Keep existing public OwnerReadPorts, DTO field schemas, routes, nonce/no-store behavior and post-await authority revalidation unchanged. Task4 narrowly preserves exact stored display-label Unicode through profile read DTO validation, matching existing exact-label mutation semantics; do not disable normalization globally.
- Use one exact existing ProductionOwnerPasskeyAuthService across owner auth, mutation and read composition. Never accept synthetic AuthContext as owner-read authority.
- Require current owner/session/credential authority before scoped metadata SQL or label decryption in the same UoW; roll back metadata-only reads.
- No persona, memory, consent-body or biometric payload decoding. Never try historical ciphertext versions or alter encryption formats.
- Inactive/revoked profile metadata policy is unanswered. Those encountered records remain explicitly unavailable, not silently omitted or reported as a successful empty result. This is temporary incompleteness, not the final visibility policy.
- Preserve all unfinished Phase1 scope. This slice does not complete Group1 policy coverage, installed owner transport, all19 sources, or project delivery.
- Work only in the existing linked worktree at unchanged HEAD f779ee813929fdcf142d4adc681d2704c83f3a09.
