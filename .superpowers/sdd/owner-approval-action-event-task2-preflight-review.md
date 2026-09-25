# Action-event Task2 — independent release preflight

**Spec: Approved. Quality: Approved as a bounded implementation brief and
ordering-test authoring checkpoint.** No Critical/Important/Minor contradiction
found. This does not approve unwritten wiring or claim runtime GREEN.

Read the complete release brief, controlling global/Task2/internal-result sections,
v2 and initial-state adjudications, actual implicated executor branches and full
new ordering test. Read-only constructor search finds exactly11 callsites: one
production builder, one external integration fixture, seven test_coordinator
calls, one external coordinator helper and the new ordering helper. All are in
the released manifest. No imports, tests, SQL or source/test edits performed.

## Failure cleanup is a real additional boundary

`executor.py:1065–1120` opens a fresh cleanup UoW, locks the retained claim, then
currently returns for succeeded or marks sent→ambiguous/audits/commits. Checking
the original claim-bound/receipt-null history before those branches is necessary;
checking only completion entry/finalizer cannot cover a changed retained history
in this new transaction. The added check must remain inside the existing try so
its denial is a cleanup error, not a replacement for the provider/finalizer error.

Preserve exact prepared/claim/proposal association before calling history, and
do not feed retry/current auth into the history API or use history to replace
current authority. No second record/event or provider retry belongs here.
`executor.py:1114–1120` attaches cleanup failure to primary.add_note; lines1235–1238
rethrow cancellation/KeyboardInterrupt/SystemExit unchanged, but wrap ordinary
primary failures as reconciliation PermissionError with the original as cause.
“Preserve primary” must retain this distinction, not incorrectly assert ordinary
errors escape unchanged. The release's required missing/bad-history cleanup tests
plus existing normal failure tests can prove denial prevents cleanup writes while
preserving that exception chain and notes. These cases are not covered by the
new narrow initial-ordering module alone; the brief correctly assigns existing
external modules to extend them.

## Carrier / authority / typing boundaries

- Existing local provider handling (`executor.py:352–383`) validates receipts;
  normalization to LocalActionExecution must retain that validator and exact
  identity-enrollment shape. The carrier's own post-init checks outer types only,
  so retaining existing receipt validation is essential, as the release requires.
- Coordinator local storage (`executor.py:909–945`) is the correct record position:
  after exact persisted receipt and executed transition, before audit/return.
  Its outward result remains ActionReceipt or PreparedExternalExecution. Rejecting
  plain fake-executor receipts there avoids a hidden alternate carrier path.
- Existing new execution order is consumption→current proposal→transactional
  policy/provider. Initial history preflight adds an earlier integrity gate; it
  must not remove/reorder those current-authority checks. Replay history precedes
  retry consumption without selecting the original grant from the new retry.
- Extending _ActionUnitOfWorkPort with existing AsyncUnitOfWorkProtocol expresses
  the actual worker requirement. It does not require widening history to Any or
  adding optional history discovery. Required constructor injection is feasible
  within the exact11-site inventory.

## Frozen ordering test fidelity

Verified SHA256 `1f5c77eb58347c3268569c2d6c6e60fcb1711a8acf5756146cddb61750f321e6`.
Its strict history fake checks expected operation sequence, exact UoW/proposal,
claim/receipt/enrollment arguments and full exact-type/equal AuthContext. The
corrected equality acknowledges actual `_require_exact_auth_context` reconstruction
without weakening grant/binding/consumption checks. Executor propagation makes
the same assertion. The tests observe zero consumption/provider/storage/audit/
commit after preflight denial, local storage-before-record-before-audit, no audit/
commit on record denial, local receipt replay before retry consume, retained
pending/sent/ambiguous claim require with success/denial, and new claim record
before prepared audit with null receipt/enrollment.

The lightweight UoW and history double prove call ordering, not SQL authenticity,
rollback or cryptographic correctness. Their missing real worker implementation
is not a production fallback: real repository/storage tests own that boundary.
Completion/finalizer/cleanup, carrier malformed shapes and actual provider/SQL
behavior still require the specified later RED/GREEN extensions and full gates.
Constructor keyword errors must not be reported as behavioral RED.

Source remains unreleased at this checkpoint; root SQL96100 is separately owned.
No claim is made for that gate, identity SQL integration, actor closure, endpoint,
installed system or Phase1 completion.
