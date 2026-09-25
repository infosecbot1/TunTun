# Owner prepared factor floor — implementation report

## Delivered and frozen

Two files only: apps/core/src/tuntun_core/services/auth/owner_passkeys.py and
tests/integration/storage/test_production_owner_passkeys.py.

_authority_for_prepared reads existing required_assurance and returns immutable
_PreparedActionAuthority(binding,required_assurance). Confirmation, PIN and bound
passkey options all check the actual requested factor using assurance_satisfies
before local or WebAuthn challenge creation. Invalid persisted enum values fail
closed. Existing principal/prepared checks, challenge verification and bindings
remain in place; no extra grant consume or new authentication service.

The prepared-row fixture defaults to PASSKEY as before, and now accepts an explicit
required_assurance. Existing intentional PIN/confirmation tests now use matching
PIN/CONFIRMED floors rather than wrongly succeeding against PASSKEY. These remain
factor-boundary fixtures, not encrypted proposal or full child ceremony proof.

## Verification

RED command:
`.venv/bin/python -m pytest -q tests/integration/storage/test_production_owner_passkeys.py
-k 'rejects_factor_below_stored_floor' --tb=short`

4 failed,65 deselected in7.04s: all four cases failed DID NOT RAISE. They reproduced
confirmation→passkey, PIN→passkey, confirmation→PIN and passkey→recovery acceptance.

After the minimal implementation, focused denial/compatibility selection:
9 passed,60 deselected in10.76s. Every denial checks unchanged local grant/challenge
counts and unchanged WebAuthn challenge count, not merely the error.

Frozen covering command:
`.venv/bin/python -m pytest -q tests/integration/storage/test_production_owner_passkeys.py --tb=short`

69 passed in53.59s, including existing actual ephemeral passkey/owner issuance and
expiry/race cases. Ruff check passes both files; formatter changed only the test
formatting. `.venv/bin/mypy apps/core/src/tuntun_core/services/auth/owner_passkeys.py`
passes one production file. Format/diff checks are recorded separately by root.

Retained inherited noise: LangChainPendingDeprecationWarning from
langgraph/checkpoint/base/__init__.py:17, stating the default allowed_objects will
change in a future version. No suppression or dependency change. Mypy notes unused
overrides for LocalAuthentication, Quartz and Security; source typing itself passes.

## Boundaries

No tests or command sessions remain active for this component. It is frozen for
independent review. Full Task3 still requires authenticated opaque issuance, exact
prepared review/mapper/shared owner composition and the actual child WebAuthn
ceremony with no seeded approval grant/prepared action. No installed or home
readiness, browser route, migration or full increment completion is claimed.
