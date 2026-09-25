# Memory closure production hooks — preliminary source review

### Spec Compliance

- ✅ Spec compliant for the frozen five-production-path source packet. The three owners retain their original pending predicates and nonclosure mutation order, capture exact source identities before mutation, perform closure preservation after the corresponding source update inside the same callback/UoW, and use the required fixed cause/actor mappings.
- ⚠️ This is not full component acceptance. The production-only diff cannot establish fixture callability, behavioral RED/GREEN, malformed-format rollback, SQL first-slot retention, cancellation cleanup, all four profile routes at runtime, or the final twelve-path gates. Those remain explicitly pending under `owner-approval-memory-closure-full-release.md`.

### Strengths

- Subject revocation keeps the original household/subject/pending selector and unchanged UPDATE, then authenticates each captured memory key through the mandatory scalar port with `subject_revoked`, null actor, and the original timestamp in the same `run_sync` callback (`subject_revocation.py:435-485`). No generation/expiry filter or action-authority duplication was added.
- Consent revocation correctly separates the underlying-memory set from supporting actions. The memory capture uses only the exact pending household/child and captured receipt/guardian authority predicate (`revocation_handlers.py:49-64`), while the action capture independently reuses the exact guarded UPDATE predicate, including claim/receipt exclusions but no prepared-state filter (`revocation_handlers.py:106-159`). Memory closures are preserved after the original independent memory UPDATE even when no supporting action is eligible (`revocation_handlers.py:160-195`). Both namespaces use the actual revoked receipt actor and the existing `now` (`revocation_handlers.py:153-156`, `revocation_handlers.py:189-192`).
- Profile deletion captures every pending action except the actual deletion proposal, with no consent-style claim/receipt restriction, and captures every pending memory proposal (`data_lifecycle.py:1895-1924`). It retains the original inventory ordering, preserves action closures immediately after the action expiry update and memory closures immediately after the memory expiry update, and maps `profile_deleted` to the supplied deletion actor and the parsed existing `now_text` (`data_lifecycle.py:1926-1946`, `data_lifecycle.py:2014-2026`, `data_lifecycle.py:2042-2048`).
- `SqlProfileDataDestroyer` stores a required closure dependency and forwards it to all four helper routes, covering cascade/noncascade and retry/tombstone flows (`data_lifecycle.py:2784-2796`, `data_lifecycle.py:2864-2873`, `data_lifecycle.py:2905-2914`, `data_lifecycle.py:2978-2987`, `data_lifecycle.py:2998-3007`).
- Composition constructs independent stateless closure writers from the exact installed `keys.action_parameters` material at each lifecycle stage: child-consent identity composition (`container.py:3770-3779`), subject-revocation identity composition (`container.py:3947-3971`), and profile lifecycle-provider composition (`action_memory.py:542-554`). It does not extract private state from the accepted action-closure adapter or depend on the later action runtime.
- Canonical source identity validation is fail-closed in all three owners. No owner filters on evidence format, catches closure errors, reads proposal bodies, backfills format-0 evidence, creates an extra transaction/factory/commit, or changes schema, retention, or public APIs.

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None.

#### Minor (Nice to Have)

- None.

### Focused dependency checks

- Mandatory-constructor inventory: the current production tree has exactly one production construction site for each changed owner—`action_memory.py:547`, `container.py:3773`, and `container.py:3969`; no optional/default production construction path remains.
- Profile-route inventory: `_close_profile_deletion_inventories` has exactly four production call sites and every one passes `closures=self._closures` (`data_lifecycle.py:2864,2905,2978,2998`).
- The accepted pure closure port/service/repository were treated as frozen dependencies; their SQL retention semantics were not re-reviewed or claimed from this diff.

### Unverified acceptance items

- The six direct fixture call sites and all test cleanup corrections are outside this production-five packet.
- No runtime evidence yet proves no-action consent closure, claim/receipt-excluded supporting actions with independently selected memory, profile deletion-proposal exclusion, retained accepted decisions, first-closure chronology, canonical format-0 no-backfill, or selected malformed format-1 whole-transaction rollback.
- No runtime evidence yet proves source-update observation followed by rollback on injected failure, actual task cancellation after closure persistence, preservation of profile search/budget/authority side effects, or all four profile helper routes.
- Ruff, format, strict mypy, imports, collection, SQL, focused gates, companion gates, hash-preservation checks, and final independent acceptance remain pending and must be evaluated on the final twelve frozen paths.

### Assessment

**Spec verdict:** Compliant for the preliminary production-five source scope.

**Quality verdict:** Approved for the preliminary production-five source scope.

**Reasoning:** The diff implements the required hooks with faithful selectors, explicit canonical identity checks, correct actor/cause mapping, same-transaction failure propagation, and exact-key composition without broadening authority or persistence. Approval remains conditional on the separately authored tests and final behavioral/static gates. Reviewed artifact SHA-256: `31fd5729dfe98f59cc1e28d487c232a4bb33c0f793ac49a98d8ca015260f15c7`; its five embedded source hashes were the review identities. No import, collection, pytest, SQL, Ruff, mypy, Git, network, source edit, or test edit was performed.
