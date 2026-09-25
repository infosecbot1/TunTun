# Family activation applied review

2026-09-25. Independent source-only review. No Python, imports, tests, native
operations, Git, or network were run. Reviewed the applied writers, composition,
fixture changes, complete 766-line fresh-grant proposal, and its three applied
modules. The three modules matched proposal Python blocks 5–7 byte-for-byte at
initial inspection. Subsequently reread both corrected authorization observers
and the complete 324-line writer-boundaries proposal.

## Resolved oracle issue

The enrollment positive initially had two incorrect `AuthContext` identity
assertions:

- `tests/fixtures/owner_lockout_family.py:319` requires
  `auth is consumed[0][1]`.
- `tests/integration/storage/test_owner_lockout_family_enrollment.py:162`
  requires `auth is observed.consumed[0][1]`.

The actual action coordinator passes the consumed result through
`_require_exact_auth_context` (`services/actions/executor.py:287–308`). That
function validates from a field dictionary and returns the reconstructed
`exact`, not the original authentication service return. Both applied observers
now require `type(auth) is AuthContext` plus equality with the actual consumed
context. Both modules import the exact contract type. The existing exact
grant/binding, assurance/source, and original/lease identity checks remain.
This source blocker is resolved; production normalization and real authorization
delegation were not changed to satisfy the test.

## Bounded verdict

No further concrete blocker found in the reviewed source. The applied writers
retain the reviewed final freshness checks; enrollment rereads authenticated
consent on the same original and resamples time before passkey, consent, and
privacy checks. Both use the one real guard.

The builder requires a concrete authority with exact raw-factory identity;
production pins trusted account-home layout and `installed_intact`, while the
accepted fixture pins its issued layout and `offline_fixture`. One custody
scope is shared by identity writers and action coordination. The complete
lockout integrity facade is registered before the first factory allocation;
the existing synchronous capability inspection does not allocate an original.
Fixture local identity-provider registration and `actions`/`prepared_display`
exposure now satisfy the companion helper's dependencies.

The helper derives its principal from genuine completed phase-5 verification,
stages real action proposals, inserts prepared records through the repository
that checks current session/proposal linkage, and obtains fresh action-bound
grants through real WebAuthn verification and durable grant insertion. Its
credential-ID adjustment preserves the actual signed bytes and is verified
against the installed replacement public key; it does not replace a verifier
result. Consent is produced by the real service with its own fresh grant.
Observation wrappers delegate real lifecycle, authorization, repository,
audit, and commit operations. Durable reads and positive native-release
assertions remain meaningful with the corrected equality assertions.

## Four writer-boundary cases

No concrete blocker found in the complete
`owner-lockout-family-writer-boundaries-delta.md` proposal against the corrected
helper and actual service/repository APIs.

- The two 121-second tests advance the clock only after the delegated real guard
  has returned its actual qualification. Consumption and qualification are
  observed before the writer's final fresh-passkey denial. The FACE receipt is
  genuinely non-expiring, avoiding an unrelated consent-expiry denial.
- The privacy negative delegates the existing privacy check and adds a denial
  only after real qualification; the actual enrollment path calls that check at
  entry and immediately before insertion, matching `[False, True]`. It correctly
  makes no claim to exercise native privacy activation.
- The epoch negative changes only the actual current epoch after issuing a real
  passkey grant. Passkey consumption does not apply the recovery-only epoch check;
  the real current-qualification reader then has no matching epoch-qualified row
  and raises the asserted `owner_lockout_current_qualification_required` error.
- Each case uses the actual shared scope and delegated lifecycle observations,
  requires one pre-entry-bound original and one grant consumption, rejects family
  insert/audit/commit events, and verifies rollback plus positive native release
  before lease exit. The before/after snapshot enumerates all non-SQLite-internal
  tables; genuine setup and intentional epoch mutation occur before that baseline.

These are source-valid proposed negative oracles, not observed runtime outcomes.

This review is not runtime acceptance or an installed production success claim.
Genuine writer/boundary execution and the explicitly tracked legacy
builder/positive fixture migration remain ROOT's verification and completion
responsibilities.
