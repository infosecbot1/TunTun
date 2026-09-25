# Script composition: next bounded decision input

2026-09-25. Source-only analysis. No Python edits/imports/runtime, native access,
Git writes, network, installed state or cleanup. This note proposes options for
ROOT review; it authorizes no new config, ownership seam or implementation.

## Conclusion

**Removing the whole identity dependency is sound for these scripts only by
composing the exact smaller real services they actually use.** It is not sound
to pass a partial identity bundle, a plain mutation scope, an optional authority,
or a fake guard to the existing general action-memory builder.

There is no currently supplied trusted installation authority in either script.
Adding one would require a deliberate mapping from the script's configured
database to an authenticated installation scope. The existing path/secret inputs
do not establish that mapping, and adopting a new installed-only or config-based
mapping can change supported deployment behavior. Do not infer it.

The smallest policy-preserving route is an **internal composition extraction**:
reuse the real action proposal/provenance/authentication/claim/receipt components
without constructing unused identity enrollment and memory providers. Separately,
the family-consent receipt verifier needs authenticated consent reads, not the
release-action writing runtime. Concrete narrow helpers/components for that
extraction are not present yet; this is viable source design, not an existing
drop-in API or verified patch.

## Actual callers and side effects

| Entry point | Real use | Must remain |
| --- | --- | --- |
| `security_gate.py::_ProductionSuppressionAuthority.__aenter__` (`:1079`, services call `:1110`) | Builds `PersistedSuppressionReceiptVerifier`; it reloads one persisted proposal, signed execution claim/receipt, consumed auth context, and exact candidate/finding/binding chain. `verify` rolls back (`:288` onward). | Actual cryptographic/provenance validation and all current-subject/grant/claim/receipt predicates; no authority-producing writes. |
| `ReleaseCeremonyComposition.latency_receipt_verifier` (`:638`) | Persisted latency receipt read/validation. | Real proposal, consumed auth, signed claim/receipt and exact candidate/action/temporal checks. |
| `family_review_receipt_verifier`, `p1r0_receipt_verifier`, `_release_receipt_verifier` (`:715`, `:799`, `:1067`) | Persisted release-action read/validation via `PersistedReleaseActionReceiptVerifier`. | Its serial worker/Runner ownership, fresh same-original reads, full authority chain and rollback. |
| `family_consent_receipt_verifier` (`:728`) | `_PersistedFamilyConsentReceiptVerifier` calls `require_current` twice, at stage start and current verification time, and checks exact same authentic child/guardian receipt (`:206–328`). | Latest/current SQL reads, HMAC/current guardian checks, receipt identity/purpose/policy/time/expiry, one reusable owner Runner, active-loop denial and exact close behavior. |
| `latency_approval_service`, `_ProductionLatencyActionFlow._execute` (`:665`, `:1296`) | Writes source receipt, stages a proposal, starts/verifies/consumes local authentication, inserts claim/receipt, marks success/execution and commits. | Every existing write, binding/assurance/temporal/current-subject check and owned transaction/close boundary. It is not a read-only verifier. |
| `family_review_approval_service`, `p1r0_approval_service`, `_ProductionReleaseActionFlow` (`:734`, `:771`, `:1470` onward) | Writes the analogous family-review/P1R0 action authority chain. | Exact draft/action/context checks, local authentication, claim and receipt validation, commits, one-use flow and cleanup. |

The release action names here are `release.latency.accept`,
`release.family_stage.review`, and `release.p1r0`. These flows do not call
`ProfileService.create`, enrollment request, `IdentityLocalActionProvider`,
`ActionMutationCoordinator`, a memory provider or an action executor. Their
current use of `LocalAuthenticationService.start/verify` and a configured response
file is not newly equivalent to canonical WebAuthn or lockout qualification;
changing that authentication workflow would be a separate task.

## Exact smaller real-service dependency slice

### Action receipt readers

The two real reader implementations require:

- The exact existing UoW factory and its base identity/auth repositories.
- `ActionProposalService.reload_validated_in_uow`. Its implementation
  (`services/actions/proposals.py:566`) locks the persisted row then calls
  `_open_persisted`: real `ActionProposalCrypto`, `ActionBindingVerifier`,
  `ActionProposalProvenance` and stored projection/attestation validation.
  A direct JSON row loader would lose these checks.
- Real `LocalAuthenticationService.require_consumed_context_in_uow`
  (`services/auth/local.py:735`): stored grant validation, current subject,
  consumed state and exact binding. Its existing constructor needs factory,
  clock, binding/parameter verifiers and actual receipt/action-parameter key
  material; it does not need a family writer or installation mutation scope.
- `action_repository_facades()`, signed `action_receipt_repository_facades`
  with `ActionReceiptAuthenticator`, and signed `action_claim_repository_facades`
  with `ActionExecutionClaimAuthenticator`.
- The actual claim facade still requires `ActionExecutionClaimAuthorityService`;
  instantiate the real one with proposal/auth services, binding verifier and
  receipt validator. Although `get_by_proposal` only authenticates the persisted
  claim (`action_claim_repositories.py:185`), its constructor is not an invitation
  to substitute a null/allow authority.
- `ActionParameterBindingVerifier`, `ActionReceiptValidator`, actual key IDs,
  action policy version and existing current-candidate inputs.

These are the real dependencies already composed in
`bootstrap/action_memory.py:602–672`. A shared internal composition helper can
extract them and be reused by both the general runtime and the scripts. Preserve
the real `ActionProposalService` constructor collaborators, including the audit,
validator, approval-evidence/commitment and source-evidence services; do not fill
unused constructor slots with `None` or read-only test stubs. Reusing its real
source-evidence composition may retain the existing provider-response receipt and
budget-evidence objects even where a particular reader does not call them.

All facade installation still occurs before the exact factory's first original.
The helper would accept an existing factory/clock/keys and return components; it
must not allocate an engine/factory, open a transaction, choose an installation,
or acquire a separate resource owner.

### Release-action writers

They need the preceding authenticated action-evidence slice **plus the real
writing behavior already supplied by those same components**:

- `AuditActionSourceReceiptService.issue_in_uow`, followed by commit.
- `ActionProposalProvenance.attach_local` and `ActionProposalService.stage`,
  including actual source evidence, current subject generation, encrypted
  proposal, approval-request evidence and audit writes.
- `LocalAuthenticationService.start`, `verify`, and `consume_in_uow` with their
  current validation and grant-consumption semantics.
- Actual claim `claim/mark_sent/mark_succeeded`, receipt `add_or_get_exact`, and
  proposal `mark_executed` methods in the flow's existing mutation originals.

`ActionExecutionClaimAuthorityService` (`services/actions/claims.py:208` onward)
already delegates to real pending/current proposal and consumed authentication
checks, exact binding/assurance, consumed-grant temporal checks and exact receipt
validation. It remains mandatory in this narrower composition.

The flows also use `action_parameter_commitments` when constructing the exact
draft binding. They do **not** use the general runtime's policy executor,
`action_mutations`, identity enrollment provider, memory proposals/queries,
one-time action results or assistant proposal stager. Removing only these unused
objects leaves the actual release flow's current checks/writes intact; calling
the replacement a "read-only runtime" would still be false.

### Family-consent reader

This consumer's existing `_FamilyConsentLookup` port is already only
`require_current(subject_id, purpose, at) -> ConsentReceipt`. The actual
`ConsentService.require_current` (`services/identity/consent.py:516`) opens its
existing factory, delegates to `require_current_in_uow`, then rolls back. The
read chain uses profile and latest-receipt repositories plus `HmacReceiptSigner`
and the existing subject/purpose/guardian/receipt checks. It never uses its
mutation scope, action auth, audit writer or revocation cascade on that path.

There is **no existing concrete smaller current-consent reader** in the inspected
source. The general `ConsentService` constructor still requires real mutation,
audit and revocation collaborators. A clean narrow extraction would share that
authenticated read logic with `ConsentService`, leaving grant/revoke composition
unchanged, and satisfy `_FamilyConsentLookup` without exposing mutation methods.
Do not duplicate/relax the HMAC/guardian checks or feed fake unused ports into the
current constructor merely to obtain its read method.

The alternative is a separate real consent-service composition with every
existing collaborator; that removes the full family writer but duplicates more
production wiring and creates unused mutation surfaces. It is larger and less
focused than extracting the authenticated read component.

## Why the current general builder cannot be used as a shortcut

`build_sqlcipher_action_memory_runtime` obtains
`identity_services.enrollment_mutations.mutation_scope`, requires its exact type
to be `InstallationOwnedMutationScope`, and checks raw-factory identity before
composing anything (`action_memory.py:595`). It later registers
`IdentityLocalActionProvider(identity_services.enrollments, ...)` (`:733`) and
uses the shared scope in `ActionMutationCoordinator` (`:690`). This is not a
gratuitous script-only check that can be removed globally.

A smaller action-evidence extraction must preserve this unconditional entry
check and shared scope in the **general** builder. Scripts that never construct
family writers can call the new smaller helper directly. Do not add a
`skip_family_guard`, optional authority, fake enrollment service, or plain-scope
fallback to the general builder.

## Available authority inputs: none of the existing script inputs suffice

`security_gate.py` has an overridable `--authority-db` with a default platform
user-data database path (`:72`, `:715`), a secret provider and a candidate binding.
`_ProductionSuppressionAuthority` verifies path/file conditions and resolves the
database before opening it. None of this authenticates a `ReleaseLayout` or
closed installation scope.

`ReleaseCeremonyComposition` receives a config path/raw mapping and loads a
secret provider (`:386`). Its approval sections supply a database path, `sqlite`
or `sqlcipher` kind, secret identifiers and, for writers, owner/session IDs and
a response file. A signer registry, candidate binding or owner UUID is not an
installation ownership receipt. SQLite is explicitly supported by the current
runtime constructor (`:1152`); silently replacing that contract with installed
SQLCipher-only operation would be a behavioral restriction.

By contrast, the main application constructs its authority only after matching
`ReleaseLayout.for_home(owner_home())` to revalidated `ApplicationPaths` root,
data directory and exact database (`bootstrap/container.py:2782–2801`). These
matched inputs are absent from the two script constructors. A matching-looking
default path alone must not be promoted to that trust.

## Minimal viable options and approval boundary

1. **Recommended: internal capability-specific composition.** Extract the real
   action-evidence components from the general builder without weakening it;
   let the script receipt readers and restricted release-action flows compose
   that smaller dependency set. Split the family-consent runtime onto a shared
   real authenticated-consent reader. Keep external arguments/config, supported
   database kinds, candidate/owner checks and existing engine/factory/Runner/
   partial-runtime ownership unchanged. This is a source-supported dependency
   refactor, not inherently a new product or trust-policy choice, but it still
   needs ROOT's complete design/review/tests before application.
2. **Keep full general identity/action-memory composition.** Supply a genuine
   installation authority bound to each exact factory. This cannot be completed
   from the current constructor inputs alone. Decide how configured databases
   map to trusted installations, what happens to SQLite and arbitrary approved
   paths, and how external script owners receive that authority. Any new config,
   installed-only restriction, ownership handoff or deployment assumption should
   be brought to the user as a concrete scope/policy decision before implementing.

Option 1 should be split into finite work, not claimed as a two-line constructor
fix: action-evidence extraction/read-only suppression composition first; reuse by
release action verifiers/writers while preserving their exact write path; then
the independent consent-read extraction and its current two-read/Runner tests.
No script or new lifetime is implemented or authorized by this note.

## Finite verification obligations for a later approved plan

- Keep general action-memory construction rejecting missing/wrong installation
  scope and preserve the actual family writer custody/guard tests.
- Prove narrower receipt verification still authenticates proposals, consumed
  grants, signed claims/receipts and current subject/candidate bindings, performs
  no authority writes, and closes its original/runtime under the existing owner.
- For release writers, retain actual source/stage/auth/claim/receipt writes and
  failures, exact duplicate/retired/expired/current-subject behavior, and commit/
  rollback outcomes; do not replace a real writer with a receipt fixture.
- For consent reads, retain exact HMAC/latest/guardian/policy/expiry checks and
  both fresh reads per verification, Runner reuse, active-loop denial, failed-
  verification recovery, partial construction and explicit close semantics.
- Native execution remains limited to accepted issued-install/custody seams.
  Existing script constructors' separate owners or SQLite test support are not
  new permission to execute an unaccepted native fixture. The production
  composition refactor and the tests' custody migration are distinct obligations.
