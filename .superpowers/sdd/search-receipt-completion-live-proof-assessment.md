# Receipt completion: live proof boundary assessment

2026-09-24. SOURCE-ONLY assessment for ROOT. No implementation authority, runtime
acceptance, or full persisted receipt authentication is granted by this report.
Only this file was written. No imports, tests, collection, lint/format, Git,
installation, network, native/installed-system, robot, VPN, or deletion action.

## Conclusion for ROOT

The actual acknowledged live receipt lineage proves that the real receipt writer
committed an exact producer-built receipt and its terminal status transition in
one original transaction, and that its original fully exited before the cursor
advanced. It also supplies the accepted ownership foundation for actual successful
finish. It does **not** prove that a later well-formed receipt with the same IDs
still equals the receipt that producer built.

Unchanged current candidate/cursor/finish fields are therefore insufficient for
an exact retained-receipt integrity claim at close, completion, or replacement.
The missing equality witness is a concrete narrow gap, not a reason to reopen
audit-source or persistent key/version/legacy policy. Recommend a private,
bounded, same-process receipt witness retained from genuine receipt production,
promoted only on original commit/full-exit acknowledgment, and checked against
the actual receipt reread in every later writing transaction. For same-household
A -> B, it must survive completion acknowledgment as exact completed-predecessor
evidence and be explicitly bound into B's admission; a retired boolean is not
that evidence. This recommendation needs ROOT's source-design adjudication and
implementation release. It is not an instruction to edit production now.

Without that seam, ROOT can accurately call the proposed writes owner-authorized
status progression with structural/accounting source revalidation. ROOT cannot
call them detection of every changed persisted receipt, or proof that all
retained receipt bytes are still the acknowledged producer receipt. The accepted
receipt-preserving/no-repair contract favors adding the narrow seam, rather than
quietly weakening that claim.

## Sources and accepted boundary

Base directory for all relative paths below:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
Abbreviations: `search/` = `apps/core/src/tuntun_core/services/search/`;
`sql/` = `apps/core/src/tuntun_core/adapters/sqlcipher/`;
`contracts/` = `packages/contracts/src/tuntun_contracts/`.

Read the complete current diagnostic map, whose SHA-256 matched ROOT's supplied
`bc00b2bef3e3cec6e7a089383e32232fc4ff3263b703fd654b2d9f8e87096e91`.
Read the directly relevant normative blueprint sections at
`.superpowers/sdd/search-status-task3-repository-blueprint.md:344–401,549–588,962–1051`,
the execution contract at
`.superpowers/sdd/search-status-private-bridge-execution-contract.md:355–481`,
and both named adjudication/acceptance documents in full. These require actual
owner proof, exact source reopening in the caller's original transaction,
receipt-preserving terminal close, completion after real finish, commit/exit/ack
before replacement, and A's retained sources plus sequence continuity. They do
not supply a persisted whole-receipt signature format or authorize restart/audit
adoption. Accepted source-contract mechanics are not runtime acceptance.

## What the actual live producer proves

1. `search/two_pass.py:402–433` prepares the real draft through the receipt store,
   rechecks the living handoff owner, obtains the receipt permit, and checks its
   exact validation operation/revision before recording. This is stronger than
   handing the repository a receipt ID or public status DTO.
2. `search/receipts.py:959–994` reopens the canonical route, requires equality to
   the draft route, rejects an existing receipt, validates the controlled result,
   verifies actual terminal settlement and the exact acknowledged validation
   source tuple, and builds the expected receipt. Preparation is a separate read
   original, required to roll back and fully exit at `996–1035`; its contents are
   not themselves a receipt commit.
3. The sealed primitive envelope contains the full route, excerpts, answer,
   decision, first-pass response commitment, captured time, provider-call ID and
   expected receipt (`receipts.py:748–881`). `operation_handoff.py:294–323` binds
   that envelope to actual ANSWERING owner, household, turn, session and exact
   reservation/route/receipt/call/ledger IDs. `status_writes.py:1431–1444` retains
   the envelope in the opaque permit, under the current slot/attempt.
4. The store checks supplied draft equals the sealed draft (`receipts.py:1067–1081`).
   In the bound worker, it claims the genuine permit before insertion, reopens
   route and terminal settlement, rebuilds using the store's configured root and
   key ID, and compares **all canonical receipt bytes** to the expected receipt
   (`1037–1057,1086–1105`). It inserts the receipt and binds status in the same
   original. This is reconstruction from authentic live inputs, not verification
   of a freestanding whole-receipt signature.
5. The source-set commitment covers route/turn, first-pass response commitment
   and excerpts; the result commitment covers route/turn, first-pass commitment,
   source-set commitment, answer and decision (`receipts.py:1265–1321`). Cost,
   settlement, counts and other receipt fields are also checked through complete
   rebuilt-receipt equality and the actual source checks. The stored commitments
   alone do not contain their private preimages or sign every receipt field.
6. Repository bind requires the real claimed permit, exact current/revision,
   validation, route, reservation, actual accounting and receipt outcome/time,
   performs both current/index CAS updates, reopens the bound state, and records
   its candidate (`sql/search_status_repository.py:967–1098`). Original identity,
   transaction ID, once-only claim/candidate and original committed/full-exit
   acknowledgment gate cursor installation
   (`status_writes.py:1585–1744`; `receipts.py:1107–1156`). A lost worker return
   does not itself undo the saved candidate; unknown/incomplete original outcome
   does not advance it.
7. While the exact acknowledged receipt permit is still available to its body,
   committed receipt replay is stronger than the general read verifier:
   `_read_committed_receipt` rebuilds under the store root and compares actual
   persisted receipt bytes before exact revision/source replay verification
   (`receipts.py:1174–1200`; `status_writes.py:1446–1492`). This replay requires
   not closing, not finishing and cleanup=false. It cannot be repurposed as a
   post-finish or cleanup-owner call by weakening those conditions.

## Precisely where stronger receipt evidence is lost

`_Candidate` and `_Cursor` retain key, revision, phase, validation, cleanup,
source IDs and terminal source kind/ID, but no receipt contents or fingerprint
(`status_writes.py:167–192`). A receipt acknowledgment initially retains the
receipt permit and thus sealed input (`1727–1729`). However:

- Cleanup issuance mints from the cursor and explicitly discards acknowledged
  bind-receipt/bind-route permits (`1533–1551`). Its new permit has no receipt
  input, because `_mutation_value` defaults that field to None (`1554–1583`).
- `_prepare_finish` explicitly drops the acknowledged receipt permit before
  deciding readiness (`1855–1882`). Successful actual `finish_body` then seals
  a distinct finish permit from the cursor's sources (`1884–1908`;
  `operation_handoff.py:578–606`). The weak finishing-task witness proves the
  designated task, not persistent receipt bytes (`status_writes.py:1841–1853`).
- Close/completion candidates preserve terminal phase, validation and source
  identity (`906–971`). They cannot compare receipt bytes absent from the cursor.
- Acknowledged completion retires the slot and clears start, cursor, finish
  permit and acknowledged permit (`1719–1738`). New begin checks retirement but
  creates a fresh slot/start with no predecessor facts (`1210–1263`;
  `operation_handoff.py:507–534`). The SQL start currently rejects every existing
  current row (`sql/search_status_repository.py:431–436`); positive A -> B has
  not already solved this problem.

These are deliberate current retention boundaries. Holding the entire old
receipt input indefinitely would also retain excerpts and answer unnecessarily.
A local returned receipt variable is not an owner-bound, acknowledged witness
for cleanup, late completion, or a later admission.

## What actual repository rereads establish—and do not

`verify_persisted_search_receipt_in_uow` (`search/receipts.py:171–241`) reopens
settled/succeeded accounting; parses canonical receipt; checks deterministic
receipt ID, route/turn/reservation/ledger, request commitment, provider/review,
actual cost, settlement time, supported mode/pass and outcome/count constraints.
Accounting really invokes pricing-snapshot and provider-usage evidence checks
(`474–480,651–655`); this is not a merely syntactic accounting reader.

The receipt reader accepts no commitment root/key resolver, cannot reconstruct
the omitted excerpts/answer, and does not compare source-set/result commitments
to the original producer values. `VerifiedSearchReceipt` returns only six IDs,
outcome and time (`125–134`). Canonical parsing (`1447–1462`) and `Commitment`
validation (`contracts/base.py:297–317`) check shape, algorithm label, key-ID
syntax and canonical base64, not the HMAC's provenance. The receipt model's
additional consistency validation is pass/lifecycle/count shape
(`contracts/search.py:279–315`).

Repository `_household` validates pointer/current/index agreement and subject
evidence (`1512–1560`); `_prove` reopens route, authenticated subject, financial
sources and receipt, checks source pointers, terminal outcome/validation and
time ordering (`1697–1836`). `_receipt` wraps the above limited verifier
(`1662–1695`). Subject evidence is genuinely MAC-backed and binds operation,
household, sequence, turn, subject/generation/class, process epoch and admission
time (`sql/search_subject_bindings.py:81–126,128–184`). It does not MAC the receipt,
status revision, terminal outcome or cleanup bit.

Owned route preservation is not a hidden producer receipt authenticator. It
captures exact receipt raw bytes plus storage key/version/time and verified
summary (`sql/search_status_repository.py:1993–2020`), following actual current,
subject, source/accounting and acknowledged-cursor checks (`2210–2262`). Its
write rereads the capture (`2365–2371`), protecting that operation against drift
from its own capture. But its baseline is the **later SQL receipt**, not the
receipt writer's sealed expected bytes. Its capture is released on acknowledgment
(`status_writes.py:2469–2479`). It neither detects earlier well-formed corruption
nor retains proof for normal-answer completion or next admission.

## Concrete failure distinctions

| Change/failure | Existing evidence and boundary |
| --- | --- |
| Missing receipt, changed receipt ID/turn/route/ledger/cost/time, unsupported mode, invalid JSON/base64 | Current readers reject through actual source, accounting, canonical model or state checks. Preserve these checks. |
| Replace only result/source-set `value_b64` with another canonical 32-byte value; or change one of their key IDs to another syntactically valid ID | General receipt verification has no comparison/authentication of these fields. Producer record/replay would reject canonical inequality; post-close/finish cursor cannot detect it. No accounting forgery is required for this example. |
| Change an answered receipt's counts to a different pair still satisfying `1 <= citation_count <= source_count <= route.source_cap` | Where the cap permits another pair, structural verification accepts it; it cannot recover original accepted counts. Rejected receipts still require both counts zero. |
| Flip receipt outcome while leaving acknowledged live phase unchanged | Repository phase/outcome checks reject. This is different from claiming that outcome has a freestanding authenticated persisted signature. Coherent edits of multiple unauthenticated fields are not defeated by cross-consistency alone. |
| Receipt transaction rolls back, has unknown outcome, or has incomplete exit | No acknowledged terminal cursor/receipt witness may be promoted. A finish token cannot repair or stand in for that outcome. |
| Real finish fails, resources fail, causes are unacknowledged, or a different/dead task uses finish token | Existing actual owner/readiness/weak task checks remain essential. Receipt equality alone never proves cleanup success. |
| Well-formed receipt changed after completion but before B start | A SQL-only structural replacement check would inherit the receipt reader's blind spots. Retirement no longer contains the receipt/cursor needed to compare A. |

These are source-derived counterexamples, not executed attacks. No claim is made
about bypassing SQLCipher or compromising trusted in-process code. The witness
proposal addresses changed stored evidence relative to a trusted running producer;
it does not defend against an attacker able to rewrite the trusted process state.

## Minimal additional proof seam for ROOT to adjudicate

The smallest useful addition is a private same-process equality witness, not a
new persistent signing scheme. Its required semantics are:

1. **Origin:** derive canonical receipt bytes (or a bounded collision-resistant
   fingerprint of those exact bytes) from the receipt the real store just rebuilt
   and inserted after sealed-input/root/settlement checks. Bind it to the existing
   claimed original transaction and candidate. A later SQL read, caller-supplied
   digest/ID, public DTO, or merely prepared-but-uncommitted expected receipt
   cannot establish this witness. A receipt hash alone is not authority; its
   protected provenance and promotion through the existing acknowledgment are.
2. **Bound facts:** retain exact issuer/process/admission owner binding; household,
   operation, sequence, turn and original admission-session identity; complete
   reservation/route/receipt/call/ledger tuple; terminal outcome/validation; and
   the entire canonical receipt identity, including commitment algorithms/keys/
   values, counts, decision, cost and time. Retain the receipt's original binding
   revision and associate it with the advancing acknowledged current revision.
   Do not replace existing subject/route/accounting source verification with this
   witness. It proves receipt equality, not independent authentication of every
   field in all related durable rows.
3. **Progression:** promote only on known committed, fully exited original ack;
   carry unchanged through receipt-preserving close and successful finish permit
   issuance. Every close/completion worker must reopen the receipt in its own
   original and compare to this producer witness **before mutation**, along with
   exact captured cursor, two-copy state, subject/accounting/time and source checks.
   Do not refresh the witness from changed SQL. Preserve claim-time cause fencing,
   post-claim outcome handling, and same-token rollback retry. Unknown remains
   pending; resource failure cannot mint successful completion evidence.
4. **Completion and A -> B:** only completion's actual commit/full-exit ack may
   promote a bounded completed-predecessor witness containing A's final key,
   revision, terminal/source facts, cleanup=true and receipt identity. Carry that
   into the genuine B start before the old slot is replaced. B's worker must prove
   its observed current really is this A, reread A's receipt and remaining source
   facts, then replace only A's summary with the pointer/watermark CAS. Keep A's
   index/route/receipt/accounting/subject sidecar and sequence monotonicity. B still
   needs its independent genuine subject capture and start owner. Rollback must
   not consume the sole predecessor evidence; unknown start cannot allow another
   admission. This does not keep A's finishing task alive or grant B its permit.
5. **Bounded lifetime:** retain only minimized immutable proof, not draft excerpts,
   answer, root, native UoW, lease, task or old full permit. Clear raw sealed input
   at the accepted boundary. Retain predecessor proof only for the bounded live
   turnover scope; no unbounded household registry is proposed. Missing proof,
   process restart, unsupported historical predecessor or intervening turnover
   outside that bounded witness remains unavailable. Do not add a SQL-only fallback.

Full canonical receipt bytes are already minimized durable data and are a valid
comparison representation; a fixed-size fingerprint reduces retention. Choosing
the concrete private representation and plumbing is ROOT's bounded design choice.
The necessary production surface is not limited to handoff/workflow/repository:
the receipt production/bridge acknowledgment boundary must supply or retain this
evidence intentionally. No new root provider or durable schema is inherently
required for this live-only design. Granting a root to the existing read verifier
alone would not reconstruct the absent commitment preimages or solve the problem.

### Adjacent turnover, interleaving and restart are different guarantees

The bounded positive case is adjacent live `A(household X) -> B(household X)`
through the same composed bridge: A's exact completion acknowledgment supplies
the predecessor witness that B captures before replacing the slot. The witness
is pinned to B's start attempt, so an affirmative B rollback can retry that same
captured predecessor; it cannot replace its expected A key/revision/receipt with
whatever a subsequent SQL read happens to contain. An unresolved B start retains
its original obligation and cannot mint another admission or refresh this proof.

For `A(X) completes -> B(Y) completes -> C(X)`, the current bridge has one slot,
and a bounded adjacent-predecessor witness for B(Y) cannot attest the retained
current A(X). If B(Y) genuinely had no predecessor, its fresh admission need not
be denied merely because A was in another household. But after turnover discards
A's adjacent witness, C(X) must reject replacement of A even if A's SQL rows still
say cleanup=true and pass structural/accounting checks. If Y also already has a
persisted current row without its own exact live witness, B's replacement is
likewise unavailable. No inference that a database contains only one household,
no unbounded per-household history, and no reread-to-recreate-witness fallback is
authorized here. A bounded cache would still need an explicit lifecycle/eviction
and unavailable-on-miss contract; it is not necessary for the adjacent slice.

After process restart there is no trusted live predecessor witness at all. The
durable subject MAC establishes its listed admission facts, not A's successful
finish or complete receipt equality; it cannot reconstruct the lost witness.
Existing completed or pending rows therefore do not gain general replacement
authority from this proposed seam. Actual restart ownership and persisted proof
remain separate held work. Consequently the recommendation can enable a bounded
live receipt close/completion and adjacent same-household slice; it cannot alone
satisfy a claim of unrestricted production replacement across household
interleaving, process restart, or historical current rows.

## Decisions outside this assessment

Persisted authentication across restart; whole-receipt signature/envelope schema;
root/key rotation or retention; version compatibility; historical/legacy adoption;
new audit sources; and broad multi-household retained proof policy are major or
separate decisions. None is selected or required merely to close the bounded
same-process producer-equality gap. If ROOT requires those broader guarantees,
this live witness is explicitly insufficient and that separate design stays held.

Even with the witness, tests and source review are needed after explicit release
to prove both receipt outcomes, close generations, actual finish/rollback/unknown
paths, retained-evidence clearing, both CAS failures and genuine same-household
turnover. This report supplies no passing test claim or approval to run them.

## Observed SHA-256 identities

```text
bc00b2bef3e3cec6e7a089383e32232fc4ff3263b703fd654b2d9f8e87096e91  .superpowers/sdd/search-receipt-completion-current-source-map.md
b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10  .superpowers/sdd/search-status-task3-repository-blueprint.md
ae4caf2b74c78d1baea2657fee4daedba2202651b0f0905ace6ebac91677952f  .superpowers/sdd/search-status-private-bridge-execution-contract.md
c6deab2ec244f33bfae14fd047eea94d38b8873f262fe45363c193d0ce57abf4  .superpowers/sdd/search-status-private-bridge-contract-adjudication.md
f495da8ab8ea81843b37aad827ad9cd67141d2ba886b49c3f96e8ac7da2a437c  .superpowers/sdd/search-status-private-bridge-contract-acceptance.md
18890729624111d7fbf574ec10cd2760a098b210136d5919e3e361a04f77534c  apps/core/src/tuntun_core/services/search/receipts.py
b20942e10acda979dbeb2190eeeb7285f1ad3c5696757c707366f45e87879242  apps/core/src/tuntun_core/services/search/status_writes.py
14bc25e723e5e322ac0d8f804359b5f5f6c4351eaa02b9e1ddbf0a396dfb39fc  apps/core/src/tuntun_core/services/search/operation_handoff.py
7103be636da227086f05171251fa655b2ad4fea7940192e65212f630e64a75de  apps/core/src/tuntun_core/services/search/workflow.py
b285e3387f1546b437c87ddf1b7cb90e5205ec60e823944140d86f9ed3572aa2  apps/core/src/tuntun_core/services/search/two_pass.py
bea4b00823d68edf04bdd1160d5a0d59842b8de4b693da0153b1dfa22f7cc2b2  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
c7014a60fa27ab58140985b9f58b7a85971c647176da07e61d7a04205606da05  apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_bindings.py
9ede8a9a785d6b736bd18dcc53f657fb70c7d8876071192face52ef0bae8bd07  packages/contracts/src/tuntun_contracts/search.py
312f687974cf11f13fd0cd2e7a225a300fb37b2207141961f5a4e21f8efeba1b  packages/contracts/src/tuntun_contracts/base.py
```
