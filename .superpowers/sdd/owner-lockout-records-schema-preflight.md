# Owner-lockout records/schema bounded source preflight

Source-only review on 2026-09-24. This reviews an evolving draft, not implemented
code or dispatch readiness. ROOT owns runtime. No imports, tests, linters,
interpreters, network, installed state, credentials or Git writes were used.
Only this report was written. `using-superpowers/SKILL.md` was read; its explicit
subagent exemption applies to this bounded review.

Read window: initial plan SHA-256
`dd1adf9a2731f351831b17aad1eab2b5333f8932646f25685d199121f7a17cfe`
(1847 lines); last full targeted location scan SHA-256
`b9c9f3644d4bf8fde8839cfb1471c5dbc2611f79874504a451993b39f038afc5`
(1859 lines). The author edited during inspection. Ranges below refer to that
window and must be reconciled by heading/symbol before application. No clock read.

Authority read: implementation design, persistence design including its final
fresh-login-key/actual-DPoP addendum, retirement task seams, and current-source
reconciliation. Nothing below changes Tasks 1–3 authority or implements Task 4.

## Concrete corrections before dispatch

1. **Make the new challenge capability branch NULL-safe and name all three
   purpose constraints.** Plan 238–250 adds `capability='owner_admin'` but omits
   `capability IS NOT NULL`. Current 0013 migration makes capability nullable and
   explicitly permits NULL (lines 102–105). A recovery row with otherwise valid
   shape and NULL capability produces UNKNOWN for the new purpose-branch CHECK;
   SQLite CHECK does not reject UNKNOWN. Add the explicit non-NULL test only to
   the new branch and cover this malformed row in its new-schema test. Do not
   tighten legacy branches or rewrite legacy rows. Also replace “both purpose
   checks” with the complete inventory: purpose enum (0013:73), action-snapshot
   purpose group (86–91), and purpose-binding group (110–127). Omitting recovery
   from the snapshot group would reject every valid new recovery challenge.

2. **Make retirement counts immutable and exact.** Plan `StrictRecord` 1071–1075
   is frozen, but `RetirementIntent.counts` (1093–1096) is a mutable nested dict.
   Assignment protection on the containing model does not prevent in-place dict
   changes; the canonical reservation and proof commitment can therefore change
   after initial validation. The current annotation also allows arbitrary kind
   keys and has no aggregate-count or exact-snapshot comparison. Prefer an
   explicitly frozen per-kind record or canonical immutable sorted tuple, with
   the exact retirement-kind inventory and total <=4096. At authenticated load,
   compare its per-kind counts and total to the same referenced snapshot and SQL
   `member_count`; never trust just each individual value's 0..4096 bound.

3. **Finish the admitted provenance-to-record mapping explicitly.** Plan scope
   fields 1078–1085 require `installation_identity_commitment`,
   `qualified_source_identity_commitment`, and `execution_provenance`, but the
   inspected mapping explains only epoch and closure and does not define how
   those remaining values are derived/rechecked. Current `OwnershipIntent`
   (`services/identity/installation_ownership.py:17–33`) contains signed
   target/account/home, install-record, approval/source-policy, consumption,
   preflight and candidate-manifest fields; it has none of those three named
   fields. State the exact canonical projection/domain for each commitment and
   derive it from the authenticated admitted records/context. The lease must
   compare the resulting complete expected scope to the authenticated run, not
   just the SQL epoch/H/S/closure. `execution_provenance` must be assigned by the
   isolated fixture versus installed composition; a run string cannot select
   trusted provenance. For this slice enforce `original_setup_request_id is
   None`, as the reconciliation requires; the draft model currently permits any
   UUID. Do not invent setup evidence or add a new current-release approval
   policy: `require_intent_binding` currently compares target/key/account/home
   only (`deploy/installation_ownership.py:217–238`). Preserve that accepted
   authority and make the new projection derivation explicit.

4. **Treat aggregate run validation as still-to-be-reviewed work.** At the read
   window, the neutral port imports `OwnerLockoutRun`/`OwnerLockoutRunView`, but
   their definitions and concrete strict row loader were not yet present. The
   generic authenticator (1337–1361) proves the supplied projection's MAC, not
   consistency among valid independently parsed phase blobs. Before dispatch,
   the expanded loader must explicitly compare every SQL projection to the
   reservation, candidate's run/reservation/RP/origin/user-handle/challenge and
   deadline to that reservation, final binding to candidate and reservation,
   factors/grant to the same binding, replacement/receipt to exact candidate and
   narrow generation, and snapshot run/scope/counts to retirement intent. It
   must validate state/null groups, revision, close metadata and exact key sets
   independently of SQLite constraints. This is an unfinished draft seam, not a
   claim that unseen repository code fails. The final proof scope must be built
   only after those comparisons; authentication alone does not supply linkage.

## Smaller strictness checks for the author

- `RetirementMember.locator` (1253–1257) accepts any 36..64-character text. Define
  each kind's actual canonical locator and enforce it at parse/load before SQL;
  a length bound is not the canonical UUID/locator guarantee in the plan. Also
  define each kind's projection and version-null policy, so the receipt's hashes
  prove the before/after facts the repository will later check. Preserve the
  explicit monotonic completed-history exceptions already in the draft.
- Candidate and replacement `credential_version: Literal[1]` need an explicit
  exact-int boundary if the promise is “no booleans or coerced numerics.” This
  review did not execute Pydantic and does not claim a reproduced acceptance bug.
  A before-validator `type(value) is int and value == 1` removes dependence on
  literal-equality/coercion behavior; later authorized tests should include true,
  1.0 and "1" for both direct construction and JSON parsing.
- The current JWK canonicalizer validates public-only keys and coordinate byte
  widths, but not curve membership (`auth/dpop.py:106–130`; membership occurs at
  133–142). The finish verifier does construct the curve point, so invalid
  coordinates cannot authenticate finish. If records promise a valid key at
  reservation parsing, validate curve membership there too; this is not a
  demonstrated finish bypass.

## Accepted boundaries retained

The draft uses the current canonical credential constructor's actual fields,
including reservation UUID input; the corrected dedicated neutral UoW avoids
service imports of deploy/SQL adapters. Signed intent/ready plus strict enrolled
fence, original target check, exact SQL scope/closure and active current owner are
the correct admitted ownership chain. No positive publication is added.

The final observed draft preserves separate immediate postconditions and
expiry-safe committed evidence checks, keeps ordinary login's fresh proof key
and first actual DPoP qualification deferred, and leaves unused expired login
evidence eligible for bounded pruning. Permanent snapshot/retirement/qualification
history and truthful completed action receipt reconciliation remain intact.
No new Task 4, public API, local-owner/Edge, or installed runtime requirement was
introduced by this report.
