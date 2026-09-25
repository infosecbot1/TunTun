Spec verdict: Approved for the bounded accounting SOURCE change, with runtime verification pending.
Task-quality verdict: Approved for SOURCE, with runtime verification pending.

Open findings: 0 Critical, 0 Important, 0 Minor. Prior Important I1 and I2 are
resolved in source. This does not accept the accounting runtime, full Phase 1,
profile cleanup, Search Status or home readiness.

## Scope and evidence

Read the complete frozen post-review report and all 3,291 lines of its cumulative
diff, plus both root adjudication records. This supplements the original full
5,103-line review; unchanged original sections were not rederived. The original
independent review remains unchanged at `aa3458859c4189ff018d341a14238d6dbd6016a523b875b21eddd549d9e5b133`.
No implementation or test source was edited by this reviewer.

Independently checked these SHA-256 identities against the supplied artifacts:

- Post-review report: `5ac497f854e9a9895ac301a1d1a9edcabcc57deceeacc7b07be20f66a6fbc0fa`.
- Cumulative delta: `b29526da3da985bccfcb6098017ddc33a602cbb09888bca537c0e2d27a8e9d25`.
- Original diff: `c03051ccf36a2796c6f56747f1b2e350e5a0e35481c75a12acf74e24b7ceb6ea`.
- Original report: `9804ebfe10c794c4c91c3c4efdd2abe209b70475b9df06e27917cf6a7434c784`.
- Review adjudication: `8b2cc5e7ec4572b187fa19910483703483f878f96e7f60e01a5644fda676aa36`.
- Caller-failure adjudication: `143bcdf1865cab72be2c69e2cc327cb65b6f8361d3628887caaae0a53d49efee`.

## Disposition of earlier findings

I1 — Resolved. `apps/core/src/tuntun_core/services/budget/guard.py:484` now
requires the full call/reservation request, attempt, reservation ID, provider,
model and category tuple before entering any started-call mutation. The check
also covers terminal non-success first settlement. This closes the previous
coherent route/call corruption gap in the single authenticated writer, without
depending only on SQL foreign-key enforcement or successful usage receipts.

The regression at
`tests/integration/search/test_search_revocation_accounting.py:640` changes the
retained canonical route and call request together while leaving the authentic
reservation intact. It expects the guard's transport-proof rejection and checks
the complete route, consume marker, call, reservation and ledger snapshot for
equality. This would expose the previous success path rather than failing at
the earlier route-to-call comparison. Its foreign-key bypass is test-local and
restored in `finally`. The author's reported DID NOT RAISE RED and later GREEN
fit the inspected behavior; they are not independent runtime observations.

I2 — Resolved. `apps/core/src/tuntun_core/services/budget/guard.py:652` supplies
the narrow read-only `require_releasable_in_transaction` proof. It requires one
exact claim-begun call, matching reservation identity, no terminal charge/time
or usage evidence, no ledger, and authenticated pricing. It additionally checks
that a started call has no finish timestamp and returns only its primitive ID.
`apps/core/src/tuntun_core/adapters/sqlcipher/identity_repositories.py:2399`
invokes that proof and compares the returned ID with the retained route's call
before the existing release CAS writes. Pricing failure is translated with the
same request and reason into the established owner-controlled quarantine path.
There is no nested UoW, release charge, route deletion or alternate pricing
authority introduced by this correction.

The new direct regression at
`tests/integration/search/test_search_revocation_accounting.py:686` corrupts
claim-begun pricing, expects the precise pricing rejection, verifies the entire
target chain is unchanged and checks a persisted freeze. The bound-owner test
at line 407 now covers claim-begun as well as sent work: the owner rolls back,
exits, then invokes the real guard freeze. The direct adapter's unchanged
rollback/context-exit ordering was established in the first review and is
visible in the cumulative delta. These tests and the source ordering address
the first-attempt/replay inconsistency without weakening proven-unsent release.

## Regression and caller assessment

The new successful-terminal replay module is reviewed at final SHA
`6235c90039ab0929c34297d286b08e732d4f0f0b90a22348cdb5c507b727017a`.
Its five cases build authentic reservations, persisted/consumed routes, signed
usage, actual call completion and actual settlement. Both exact usage and
conservative-full-reservation signed receipts survive two read-only revocation
replays. The tests snapshot every target source/accounting row and observe SQL
only during the actual replay. Valid replay permits reads and transaction
control and rejects unclassified mutation statements.

The tamper case changes the receipt body in both call and ledger while retaining
the old commitment. It therefore exercises authentication rather than merely
detecting disagreement between duplicate JSON columns. It checks unchanged
target evidence, exactly the two permitted quarantine-setting writes, and their
request-specific reason/reservation payloads. `model_validate_json` correctly
parses the persisted strict JSON contract before tampering; it does not re-sign
the altered receipt or weaken production verification. The coherent route/call
binding case verifies read-only rejection and no quarantine writes. Listener
and foreign-key restoration are explicit.

The unrelated-settlement case changes actual monthly commitments and verifies
unchanged historical target evidence. It does not cross a cap threshold, so it
is not exhaustive behavioral proof against every possible cap-recalculation
bug. The inspected replay verifier independently supports the intended claim:
it reads the stored historical flag and does not query current monthly totals.

The previously omitted ordinary-test supplement is now reviewed:

- `test_search_receipts.py` passes one actual guard to its worker and route
  setup. The accepted receipt assertions are preserved.
- `test_search_revocation.py` replaces synthetic ledgerless happy-path setup
  with authentic reservation and mark-sent operations, injects the guard, and
  strengthens the settled case with a unique ledger assertion. It preserves
  the active-task, outbox, replay and unsent-release assertions. The real amount
  replaces a synthetic hardcoded 100; this is required fixture fidelity, not a
  relaxed expected accounting result.

The three caller corrections are bounded and preserve their tested behavior:
one local-auth revocation case and the five parametrized suppression functions
select the existing full-head SQLCipher fixture; unrelated legacy fixtures and
all rejection assertions remain. The enrolled-face test now verifies exact
before/after schema-revision equality instead of a stale revision literal while
retaining its row-count and no-write controls. A focused read of the selected
storage fixture confirmed it upgrades to `head`. The release-lifetime correction
changes only the monkeypatch target to the services-only builder actually used
by the approved composition; a focused read confirmed the primary failure,
ownership, factory drain and engine-disposal checks remain meaningful.

## Source hashes checked

Current source hashes independently matched the frozen report:

- Guard: `0e7e5e9701a73365f1241e33c285c79fc87f5405a75d63474fe4fed2bcdd48b5`.
- Identity repositories: `e9bc99be0288b532cc5d96931cd2ba6584e60140db9cd1a58c8f8d3195ca3251`.
- Accounting tests: `5afe49473678518d85c69c115d1b9b5ad4810669b4c1c764acd02327144802c3`.
- Receipt tests: `3ae4766f24a28c10115d76a497c608c4e868c490755a48c6482201ca67a2ddc0`.
- Revocation tests: `c90c486e9984c285cfabe88ddb35cf869009dac5649ef39bcdbd8c60564664d2`.
- Local-auth tests: `4e8786b87dcf29ca1c4cd27a3206a8243fdedfff73b5bef584b62e06a4720ae9`.
- Enrolled-face tests: `168ae1b2ab9a62f7c01a4dd09af53180b995f09977ad9f21be294f179d54333a`.
- Suppression tests: `bd59435ee350c8f6f100848cf2592f70a5741103d8f10be8d62ca83cad86f3a8`.
- Release-lifetime tests: `ac471020833c46093ad546a906ed8e069a6bf06b003980ace3b41b14e8b4bc65`.

## Remaining evidence and provenance limits

- Final A/B caller reruns and the final all-owned static gate were pending at the
  supplied report; root reports the author resumed its sole runtime lane. No
  runtime, imports, tests, static checks, Python, SQL, Node, network, devices or
  Git writes were performed by this reviewer. All RED/GREEN counts, the strict
  JSON test-construction failure, and subsequent focused successes remain
  author observations until root's explicit independent verification after
  lane transfer. Known LangChain warnings are retained, not treated as failures
  or silently erased.
- Root verified the reconstructed ordinary baselines against accepted hashes
  `2a503bf2b4a1b99f4b657a57dfd7091a90bd04e0021759b997c67549333af633`
  and `034ef7a66fd1133562c228714da5bb636eab6ee7ff251c3a1d7c68c0dcdd6850`.
  The supplied supplement closes this review's previously missing source scope;
  that baseline reconstruction verification is root evidence, not work repeated
  here.
- No exact immediate pre-accounting `identity_support.py` copy exists. The
  explicitly older owner-approval reference was independently hashed here at
  `d2dc227633bff1697412923869fece1e9fbbae7150009b3b18e65bad7fbc9094`.
  Its source review remains valid, but exact task-change attribution cannot be
  recovered from that reference.
- The release-lifetime baseline has the same attribution limit. Its older
  backup-view reference was independently hashed at
  `f273a80d5145d323acab0e6134e524b589ee46cbdde512a5b3dc6b8f1b7397ae`;
  the supplied comparison shows one builder-name change. Neither that small
  diff nor its honest label proves exact immediate pre-task bytes.
- The historical-cap test limitation above is explicit; source inspection finds
  no cap recomputation defect. No new source finding or additional required
  correction is inferred solely from that limited scenario.

The original review's two Important findings are closed for source acceptance.
Its runtime and broader-task acceptance limits remain in force.
