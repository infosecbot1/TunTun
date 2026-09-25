# Independent Task3 prerequisite: owner factor issuance

Implement item5 of child-memory-passkey-assurance-seam.md and the Task3 owner floor
paragraph in child-memory-approved-path-spec.md. This bounded component owns only
services/auth/owner_passkeys.py and focused existing owner passkey tests.

Replace binding-only prepared lookup with typed binding plus stored
required_assurance. Confirmation/PIN may not create a local challenge or grant
below that stored floor; passkey options may not start an incompatible ceremony.
Use existing assurance_satisfies so recovery and passkey remain non-substitutable.
Preserve current principal/session/prepared lifetime checks, real factor verification
and one grant consumption path. No global registry changes or new auth service.

Private SQL tests isolate factor issuance with existing prepared-row fixtures.
Such seeded fixtures are NOT proof of the future full child mapper/WebAuthn path.
Retain real existing owner passkey tests; Task3 full child ceremony still required.
TDD, apply_patch, no Git writes/install/live systems/installed credentials.
