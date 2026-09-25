# Receipt immutable signing baseline — source amendment proposal

2026-09-23. SOURCE ONLY. No runtime, imports, SQL, collection, static checks,
production/test edits, Git, installs, external access or children. Only this new
report was written. Root adoption and a later explicit release remain required.

The original receipt preparation report remains unchanged at SHA-256
`7a406513392bc0e3679a5d8d2be3b557a7df9a28e52da23eaba212f25fe2feb8`.
This proposal replaces its §2 envelope representation and clarifies preparation/
comparison in §3. All original owner/transaction/caller/lifecycle/test obligations
remain mandatory; no terminal, GateB, retention or public retry changes follow.

## Source diagnosis

`apps/core/src/tuntun_core/services/search/receipts.py:743–767` accepts any exact
32-byte commitment_root and validates commitment_key_id by constructing an empty
commitment. There is no registry binding that key identifier to the root, and no
requirement that the same store object perform continuation. The proposed permit
authenticates the operation attempt, not a particular store instance.

`packages/contracts/src/tuntun_contracts/commitments.py:8–51` derives the purpose
key from root+purpose and places key_id in the returned Commitment metadata.
The source-set and result commitments in `receipts.py:823–874` therefore depend
on the actual root. A different otherwise-valid store with the same key_id and
a different root can build different HMAC values from the exact same draft and
settlement. The original proposed envelope pins only key_id, not those values.

After real rollback there is no persisted receipt for an equality check. Under
the unamended proposal that second store could insert a differently committed
receipt using the original permit, defeating immutable-input continuation. The
problem is also visible on a first write if stores differ between preparation
and record. A committed canonical receipt offers an additional comparison target,
but it does not correct the rollback gap. This is source reasoning, not an
executed failing test or an assertion about actual production key rotation.

## Selected representation

Reject treating key_id as root identity. Reject retaining the secret root,
derived key, root fingerprint as substitute authority, or a store reference in
the permit. Keep the existing single sealed receipt input and add the complete
content-minimized expected SearchReceipt, genuinely built during preparation.
It pins both commitments and every other output field without retaining a key.

Use this exact closed private envelope; no alternate form is accepted:

```text
version: literal "receipt-input-v1"
draft:
  route: complete SearchRouteAuthorization
  excerpts: ordered tuple of complete NormalizedSearchExcerpt, at most 8
  answer: complete SearchAnswer
  decision_code: answered_with_citations | no_accepted_public_sources
  first_pass_response_commitment: complete Commitment
captured_now: original aware UTC datetime
provider_call_id: original verified non-nil UUID
expected_receipt: complete SearchReceipt
```

This is the precise replacement for original envelope items 4/5, not an extra
parallel baseline. Receipt UUID, ledger UUID, charge, settlement time and signing
key identifiers already occur in expected_receipt; do not duplicate independent
top-level fields for them. The original complete draft, captured_now and call ID
remain indispensable because SearchReceipt alone cannot reconstruct them.
`_PreparedReceipt` is a private frozen value containing those fields. The existing
permit `_sources` separately binds the exact reservation/route/call/ledger plus
receipt UUID and no audit; it is still the authoritative validating source tuple.

Represent expected_receipt as a nested strict SearchReceipt contract, not raw
caller JSON, a signature-only subset, a repr, or a result supplied to record.
Canonical encoding of that nested model is exactly `canonical_bytes(receipt)`;
the envelope's canonical round-trip retains every original field/value, so there
is no need to store a second base64/string copy. Use canonical_bytes on the
decoded expected_receipt whenever comparing the actual receipt bytes.

The private envelope uses existing ContractModel/canonical_mapping_bytes/
parse_contract_json machinery. Require exact bytes, nonempty and <=1,048,576
bytes; bounded JSON depth <=32, containers <=4,096 and structure tokens <=16,384;
strict exact version/fields and canonical re-encoding equality. Independently
require expected_receipt's canonical bytes <=32,768 (the existing receipt parser
bound) and all existing nested route/excerpt/answer/commitment bounds. Reject
duplicate keys, malformed UUID/time/base64, unknown fields, noncanonical bytes,
loose coercions and unsupported modes/decisions. Preserve tuple ordering/defaults.
Bridge checks only primitive type/size outside its lock, never parsing or signing.

Pure codec/coherence checks require:

- controlled mode, one parentless route/pass and exact schema versions;
- expected receipt UUID equals existing UUID5(route ID, receipt name), singleton
  route/reservation tuples equal draft.route, and turn/provider/review/request
  commitment equal that same route;
- source_count and citation_count equal complete draft tuple lengths, decision
  equals draft decision, and existing controlled shape/citation/duplicate-source
  rules hold at original captured_now;
- singleton non-nil ledger ID and bounded nonnegative charge; occurred_at is
  the sealed settlement time and does not exceed captured_now;
- both generated commitment key identifiers are equal and structurally valid;
  the writer's configured key_id must match them before accepting its rebuild;
- at the owner/store boundary, expected receipt IDs and provider_call_id match
  every relevant permit._sources ID and original admission fields exactly.

Pure decoding does not verify HMAC authenticity, fabricate settlement proof or
call clock/SQL/signing. It checks deterministic structure/relations only. The
genuine source builder plus full baseline comparison supplies cryptographic
equivalence; real finance verification independently supplies source authenticity.
No receipt model or byte equality alone authorizes mutation.

## Exact preparation, issuance and continuation

Keep all previous private callable signatures. In particular,
TwoPassSearchOrchestrator._record_receipt receives the actual handoff/record and
already-acknowledged validation key/revision/full tuple; store._prepare_input
receives draft and validation_sources, not caller settlement/cost/commitments.
No second capability, owner, public cursor DTO or new service-held state is added.

1. The actual resumed ANSWERING/no-plan body checks its owner before the prepare
   await and retains the acknowledged validation fence unchanged. Both normal
   and limitation paths supply their single complete draft as previously defined.
2. Store preparation captures trusted now once before its read await. In one
   read-only UoW callback, reopen exact route and genuine successful settlement,
   require receipt absence and exact retained validation IDs, validate the full
   draft at captured_now, then call the genuine extracted receipt builder using
   this store's configured root/key_id. The expected receipt is built from that
   actual verified settlement in the same snapshot, not reconstructed later from
   unrelated inputs. Preserve verified provider_call_id alongside it.
3. Exit the read completely before returning canonical prepared envelope bytes.
   On read/exit failure no receipt permit is minted and no source is written.
   The caller checks actual owner after exit, derives only the original receipt
   UUID, issues status_receipt with the exact retained tuple plus that UUID and
   sealed bytes, and compares permit key/revision to the retained validation
   fence before the write UoW. status_receipt independently checks live validating
   tuple/owner. Never select a newer SQL revision, call or ledger as authority.
4. record checks the supplied draft against sealed original draft and validates
   envelope/permit coherence before its write UoW. Its single callback claims,
   requires absence, reopens genuine route/settlement and compares call/ledger/
   charge/settled_at to sealed baseline. It rebuilds the receipt from that live
   verified evidence and original draft using this store's current configured
   root/key_id. Require FULL canonical byte equality to expected_receipt before
   the first INSERT. Comparing only key_id, commitments, IDs, or cost is not
   sufficient. Only then strict INSERT + bind/index/current CAS/candidate occur.
5. Rollback continuation obtains the exact authentic latest attempt and performs
   real status_retry; it decodes only sealed input and reuses record. It never
   repeats preparation or replaces expected_receipt. A root mismatch fails
   before INSERT; the normal original-UoW exit/ack leaves the same durable r.
6. Committed continuation requires the same actual committed-permit lookup before
   and after its fully exited read. In one snapshot reverify canonical route,
   settlement and status/current/index; rebuild using original draft/captured_now
   and genuine settlement. Require three-way FULL canonical equality: rebuilt
   receipt == sealed expected_receipt == persisted canonical receipt. Return the
   verified persisted ordinary result. A mismatched root, corrupted HMAC or
   changed baseline cannot be accepted by returning cached expected bytes.

Signing during initial preparation adds only deterministic HMAC computation in
an existing bounded read, not a stored receipt or side effect. Later HMAC
recomputation is equality verification and creates no new signing-time choice.
captured_now remains original validation time; expected_receipt.occurred_at stays
the genuine original settled_at. Expired current consent/reviews are not replay
policy reevaluations. Original commit/exit/ack, cancellation, close, supersession,
retirement and missing-source/no-repair rules remain exactly as previously required.

The envelope contains minimized expected output plus the already-required private
draft; it contains no root/derived key. Keep its non-repr/non-logged/non-persisted
bounded lifetime in the existing slot. Do not save either the draft or envelope
as a runtime_settings source or use it to restore a removed canonical receipt.

## Required additional genuine RED/GREEN cases

Add to the previously required tests/integration/search/test_search_receipts.py
matrix after explicit runtime release; no tests were created or run here:

- Construct two genuine ControlledSearchReceiptStore instances with distinct
  valid 32-byte receipt roots and the same valid key_id, sharing the real factory,
  actual facet/repository and unchanged authentic budget-evidence provider.
  Prepare with A, issue through the real ANSWERING owner, fail A's real source
  transaction after INSERT/before bind CAS and confirm complete rollback. Resume
  through B under the exact same owner/permit. Genuine HMAC rebuild must reject
  before any INSERT and leave source/index/current absent/unchanged at r; both
  constructors and the financial chain must be valid. No mocked signing failure,
  forged permit, changed key_id or malformed contract may stand in for this case.
- With that rejected B attempt affirmatively rolled back, eligible same-owner
  continuation through A succeeds once at r+1 with the original expected bytes.
  A separate store with the SAME actual root/key_id also succeeds: object identity
  is not authority. No repeated preparation, clock refresh or baseline replacement.
- Prepare with A then attempt the initial record through B: reject before INSERT.
  This proves the preparation/write boundary as well as post-rollback recovery.
- Commit through A then lose delivery with genuine completed original exit/ack.
  B's committed read rejects without writes even though persisted bytes match
  sealed expected bytes; rebuilding with B must not be skipped. A's eligible
  committed read returns exact persisted bytes with no mutation/revision change.
- Cover answered and no-accepted-public-sources drafts. Verify selected-envelope
  round-trip and rejection of the obsolete key-ID-only shape, the 32,768-byte
  nested-receipt bound, expected commitments or
  non-HMAC fields altered under valid contract shapes, exact three-way equality,
  and same-ID settlement/cost drift. Preserve the broader original negative matrix.

This adds no production files beyond the receipt proposal's existing scope:
receipts.py owns the envelope/preparation/build/compare change; two_pass.py and
its port keep the exact preparation/issuance caller; bridge/handoff remain opaque
bytes plus actual owner mechanics. Existing production caller/composition and
genuine verification obligations remain fully required. Root must adjudicate this
proposal before implementation; it is not accepted code or a release decision.
