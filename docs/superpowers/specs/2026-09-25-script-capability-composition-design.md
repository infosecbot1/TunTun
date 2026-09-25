# Capability-specific script composition repair

2026-09-25. Internal refactor under the user's authorization for small design changes. No external configuration, deployment policy, API, authentication ceremony or runtime-ownership change is approved by this design.

## Cause and chosen approach

Current source bb8f09 proves security_gate and release_ceremony_composition call the now-required identity services builder without its exact closed installation authority. Their input database paths and secrets do not establish such authority. Full action-memory also requires that exact shared installation scope. Supplying a fallback or attaching a fixture authority to a different factory is invalid.

Two approaches were considered:
1. Extract the real components these consumers use, and share those components with the unchanged general builder. This retains current script capabilities/configuration and custody.
2. Keep full family composition and introduce trusted database-to-installation mapping, including decisions about SQLite/configured paths and ownership. This would require a user-approved policy/design change.

Choose option1. General family builders remain strict. Read-only suppression and restricted release-action writers use the actual proposal/source/auth/claim/receipt components, without creating unused family-enrollment or memory providers. Consent-only lookups use a shared authenticated read component. No operation is replaced with an allow stub.

## Component contracts

- Action evidence composition accepts an existing factory, clock, keys, real authentication and budget evidence, registers existing signed action facades before first original, and returns real collaborators. It allocates no engine, factory, original, mutation scope or owner.
- General action-memory verifies exact InstallationOwnedMutationScope and raw-factory identity before calling the extracted helper. All provider, memory, coordinator, audit and privacy behavior stays as before.
- Standalone real local authentication uses the same production constructor and exact existing key/factory checks. General identity authentication object identity is preserved when supplied.
- Consent read composition shares the existing read implementations and exact error/order/HMAC/guardian/purpose/time behavior with ConsentService. It has no grant/revoke/mutation-scope/audit/revocation dependency. Full ConsentService construction and writers keep all their existing dependencies.
- Security and release script constructors keep existing engine/factory/Runner/partial-runtime ownership, input validation, secret source, database kinds and close behavior. Release action source/stage/auth/claim/receipt writes remain real writes; no claim of new WebAuthn issuance.
- Test-only explicit action-evidence phase lives inside the existing issued_install/lockout_case owner, before full identity composition/first original. It introduces no second lifetime or custody transfer. Script-owned native lifecycle integration remains a separate verification obligation unless the existing accepted owner can cover it without replacement or bypass.

## Verification and scope

Test first: no-native construction boundary; real accepted native proposal/claim/receipt path; standalone consent reads with actual signed rows; unchanged full-builder guard and family controls. Run existing current/latest consent assessment and relevant script unit tests only after checking their fixtures. No old native fixture execution just to expose constructor errors.

ROOT alone edits Python or runs any Python/import/pytest/mypy/ruff/native. Runtime supervisor:180 seconds,512MiB disk floor,max2 groups; native groups alone. Existing venv only; no bytecode/cache, no Git writes/install/network/listeners/installed DB/credentials/native authentication/VPN/robot/manual cleanup/quarantine clear. Existing linked worktree7ee600/d7a00e; previous turn PROGRESS; no live prior runtime.

Self-review: no placeholders or new policy; shared implementation prevents divergent authorization; source-only decisions are not runtime acceptance. The project goal remains full delivery, not just these extractions.
