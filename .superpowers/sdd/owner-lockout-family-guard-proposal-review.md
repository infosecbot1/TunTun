# Family guard proposal review

2026-09-25. Independent source-only review of the complete 294-line
`owner-lockout-family-guard-delta.md` against the current concrete custody scope,
closed-enrollment lease, current qualification reader, exact timestamp helper,
qualification record, and adopted provenance/time contracts. No Python/imports,
native/runtime execution, Git, network, or production edits.

No concrete blocker found. The standalone guard and required writer-facing
protocol are suitable for ROOT's next RED/application step. No replacement code
or additional test matrix is requested.

- The constructor validates required callable factory/clock/custody capabilities
  and binds custody to the exact raw factory. The writer-facing
  `IdentityUnitOfWork` parameter is only statically cast to the existing richer
  protocol; runtime custody still checks the exact active original and task.
  No factory call, new lease, late lock acquisition, lifecycle operation, commit,
  or fallback authorization appears in the guard.
- Both concrete lease methods and the repository method exist with the proposed
  signatures. Discovery authenticates signed installation closure and current
  owner generations. The real current qualification reader validates complete
  scope equality, current recovery generation, actual authenticated run/receipt
  linkage and committed effects, then rechecks its selected rows. The guard
  delegates that authentication rather than constructing a partial substitute.
- The exact lease is reborrowed after each awaited phase. Final
  `require_scope_in_uow` rereads the signed external records and current SQL
  authority on the continuously held original, followed by another custody
  check. Reader/scope/custody exceptions propagate unchanged to the existing
  owner scope and its original cleanup handling.
- `utc_storage` requires an exact timezone-aware datetime and normalizes it to
  the existing UTC storage format. The guard passes the original supplied
  `now` unchanged to the current qualification reader, so a caller timestamp
  before genuine qualification continues to deny. It rejects supplied future
  time before discovery and backward trusted-clock movement before return.
  The actual qualification record has no expiry; no historical winning-session
  lifetime is added as a condition for consuming its immutable receipt.
- Provenance remains the trusted authority constructor's decision. Complete
  reconstructed scope equality authenticates it. Using the same real guard
  with a genuine `offline_fixture` authority is explicitly adopted by the frozen
  plan and custody-design clarification; no installed-only literal gate or
  caller-selected trust switch is needed here. Onboarding remains unsupported.

The proposal correctly reserves required injection into both actual writers,
production composition, and final existing passkey/consent freshness rechecks
for the next slice. Those remain necessary work; they are not blockers to this
reusable read-only guard. This review supplies no runtime-pass or full-goal claim.
