# Independent identity/action mutation-scope repair review

**Spec verdict: PASS for the four-file scope-repair component.**

**Quality verdict: PASS for that component.** No Critical or Important defect was
identified in the repair. A separate Important test-evidence gap remains for
broader Task3 acceptance, described below. This review does not accept the whole
Phase1, Task3, or approval GET work.

## Review basis and verification boundary

Read the complete repair plan, author report, and 689-line beforecopy-relative
review packet. Reviewed the current authority implementation, identity context
lifecycle, changed tests, probe fixtures, unchanged service guards and production
composition, and the real identity-history witnesses. An independent read-only
sub-review checked the production enrollment and history-test evidence.

HEAD is `f779ee813929fdcf142d4adc681d2704c83f3a09`. The dirty checkout's HEAD diff
was not used as the repair increment. All five preserved beforecopies passed
`shasum -a 256 -c .superpowers/sdd/owner-approval-identity-scope-before.sha256`.
The following current hashes matched the author report and review packet:

```text
48384cb2ceda21f626edd479bb97353b1a66eef024c5eecd37f82acc04a3b838  apps/core/src/tuntun_core/services/transactions/mutation_scope.py
6f25300bcbc40aa83e9fab84151aa5287c967d2a37437524880a2e83c75cc296  apps/core/src/tuntun_core/services/identity/runtime.py
6744695cbe87ebbb9ef5eb55e0b9d5c88cb736ab53ec9df6197e2820ad4b1f40  tests/unit/transactions/test_mutation_scope.py
5ec3292c01ea147ee7f77f03b28967cb8354a9bc1b699ae37568be0035c612eb  tests/integration/identity/test_subject_revocation_handlers.py
c164639d06e2ba19d32e3195940ac397990a982561adf2d233756de9a140da98  tests/integration/actions/test_owner_approval_identity_history.py
```

The last file was unchanged at this review checkpoint. No tests, test collection,
imports, SQL, installs, network operations, Git writes, or source/test edits were
performed for this review. The author's terminal results of 46, 47, 29, and 56
passing tests plus Ruff/format/strict mypy were reviewed as reported evidence;
root owns the independent execution gates. This report is the sole reviewer edit.

## Strengths and plan compliance

- `apps/core/src/tuntun_core/services/transactions/mutation_scope.py:25` stores the
  exact UoW, owning task, and factory in one immutable authority record.
  `:75` rejects absent/copied ownership before comparing factories with `is` and
  returns the original UoW. Both scope facades therefore recognize authority in
  both directions only for the same task and exact configured factory.
- `mutation_scope.py:60` rejects both same-task nesting and inherited child-task
  authority. `:95` applies that check before invoking the factory, and `:97`
  rechecks after its awaited entry. Identity uses the same operations through
  `apps/core/src/tuntun_core/services/identity/runtime.py:196` and `:216`. Pre-entry
  rejection prevents acquisition; post-entry rejection cannot overwrite active
  authority and unwinds the context that was just entered.
- `mutation_scope.py:83` emits a distinct factory-mismatch error. The unchanged
  enrollment fallback at `services/identity/enrollment.py:272` and consent fallback
  at `services/identity/consent.py:334` accept only absence messages, so this error
  propagates. A copied task's absence result still leads to an open that rejects
  inherited authority before calling its factory.
- Atomic cleanup clears its token synchronously at `mutation_scope.py:100` before
  the underlying awaited exit. Identity retains its post-open activation-failure
  unwind, primary error with cleanup-error notes, and clear-before-exit order at
  `identity/runtime.py:224` and `:247`. No commit behavior was added.
- The exact-UoW checks remain in enrollment (`enrollment.py:122`, `:134`, `:161`,
  `:171`, `:184`), consent, and profiles. The production identity cast at
  `bootstrap/container.py:3739` retains the actual factory object also supplied to
  Atomic scopes at `bootstrap/action_memory.py:674` and
  `bootstrap/owner_mutations.py:180`; no runtime factory wrapper or composition
  change is needed.
- The unit matrix at `tests/unit/transactions/test_mutation_scope.py:62` checks
  all four owner/reader combinations, separate same-factory instances, a distinct
  factory whose equality always succeeds, and zero nested factory acquisition.
  Child-task rejection, exact primary-exception preservation, cancellation cleanup
  checked inside the owning task, and post-enter reentrancy are covered at `:90`,
  `:121`, `:140`, and `:180`. Assertions inspect acquisition, active transactions,
  persistence, and rollback counts rather than merely exception text.
- `tests/integration/identity/test_subject_revocation_handlers.py:379` preserves
  identity activation failure through both ordinary and cancellation cleanup
  errors and verifies one inner exit plus the intact outer UoW. The real SQL test
  at `:418` uses the actual factory for both positive scope types, checks copied
  task lookup/open and wrong factories, joins owned tasks, and closes the factory
  in `finally`.
- The unchanged identity-history success path calls the production provider and
  guarded enrollment service. Its repository observer at
  `tests/integration/actions/test_owner_approval_identity_history.py:206` invokes
  the original repository method. The test at `:220` verifies the generated UUID,
  persisted enrollment, signed decision, receipt, actor, and consumed passkey.
  No fixture ContextVar injection or service-guard bypass was found.
- The failed-insert witness at `test_owner_approval_identity_history.py:278`
  observes real enrollment, grant, receipt, proposal, and audit changes inside the
  supplied UoW, then verifies restoration after rollback. Its rollback is explicit
  at `:311`; it is same-UoW atomicity evidence, not an independent end-to-end test
  of automatic rollback through `MutationCoordinator.execute`. Scope exception
  and cancellation exit behavior is separately covered by the changed unit tests.

## Findings

### Critical

None.

### Important within the four-file repair

None.

### Important outside the repair: Task3 signed-ID selection witness

`tests/integration/actions/test_owner_approval_identity_history.py:386` changes the
first enrollment's `auth_receipt_id` to the second accepted decision's grant.
Both accepted decisions remain in the snapshot, so that grant remains in
`create_grants` (`apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_history.py:436`).
Consequently the grant-based query at
`apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_snapshots.py:345`
still selects the first enrollment even if the signed-ID query at `:344` is
removed. Assertions at test lines 398-402 can still pass through that alternate
selection route and the verifier's grant-linkage check at
`owner_approval_history.py:887`.

The test proves detection of the constructed linkage corruption, but does not
uniquely prove retrieval of an enrollment detached from every selected decision
grant. Before claiming that broader Task3 acceptance criterion, use a legitimate
third grant outside `selection[8]` (`create_grants`), rebind the first enrollment
to that grant, and retain the exact signed-ID selection and verification-failure
assertions plus the second accepted enrollment as a substitution foil. Root has
acknowledged this follow-up and will handle it after the active verification gate
terminates; this reviewer made no test change.

This is an unchanged-test evidence gap outside the frozen four-file increment,
not a defect in the scope-repair implementation.

### Minor

None in the repair.

## Component acceptance assessment

The source and test changes implement the adopted shared authority design without
weakening task, factory, or UoW identity checks, changing public policy/authentication,
or adding transaction ownership. Source review supports accepting this bounded
repair once root's independent gates are terminal GREEN. Broader Task3 acceptance
must also resolve the signed-ID witness gap above.
