# Receipt continuation — adopted next-group contract

2026-09-23. SOURCE DESIGN ONLY under delegated minor internal-design authority.
No receipt implementation/test runtime is released. Budget writer owns runtime;
route implementation still precedes receipts. No public retry, GateB, retention,
terminal policy, schema or external authority change.

Root fully read original report7a406513392bc0e3679a5d8d2be3b557a7df9a28e52da23eaba212f25fe2feb8
in885a3e/87f8ef and signing amendment
be5d7f3f97f9ae6e00e16c6f87cb905bf8d75bdbc407d0f6ee5e3118dfe8e379 ine83683.
Actual store constructor/build/record, draft/settlement types, authentic verifier
and all two-pass branches independently readc186a2/fec95f/f345e7. The deterministic
receipt UUID does not pin full draft, original validation time or settlement terms.
Key ID alone also does not identify signing root; the root requested the signing
amendment to close that concrete rollback/preparation gap without retaining secrets.

## Decision

Adopt the original report's actual ANSWERING/no-plan body and bounded store
continuation interfaces, WITH the signing amendment's exact replacement envelope:
version, complete ordered draft, captured_now, verified provider_call_id and
complete content-minimized expected_receipt. The expected receipt supplies its
original UUID, route/reservation/ledger IDs, charge, settlement time and generated
commitments/key IDs; no independently duplicated settlement/key fields. It is
not a cached result shortcut or source/mutation authority.

Existing permit gains only opaque _receipt_input bytes for bind_receipt, bounded
to1,048,576; all other events require None and generic bind_receipt issuance rejects.
Reuse strict canonical parsing and the existing32,768 nested receipt limit with
the amendment's exact depth/container/token/field/coherence checks. No parsing,
clock, signing, financial or user code under the slot lock. No public cursor DTO,
second owner/service map, replay archive or root/key bytes in retained input.
All raw draft/envelope/prepared fields must be non-repr/non-logged/non-persisted;
explicitly use non-repr fields/types, not only documentation. Resolved references
retire with the existing slot lifecycle; uncertain originals remain fenced.

Two-pass retains the acknowledged validation key/r+1/full tuple before its new
store._prepare_input read. The actual answer body checks before await; preparation
captures now once, reopens genuine route/successful finance/receipt absence in one
read snapshot, matches retained IDs, validates draft and builds expected receipt
using the composed signer. It exits completely before returning pure bytes.
The actual caller rechecks owner, issues status_receipt with unchanged tuple plus
UUID5, compares new permit key/revision to the retained validation fence BEFORE
opening write UoW, then calls mandatory record. Both normal and both limitation
paths use the report's exact _record_receipt helper and port signatures.

First actual worker callback claims before mutations, requires source absence,
reverifies complete draft/route/accounting/call/ledger/charge/settled_at against
sealed baseline and rebuilds with the writer's configured signer. Full canonical
rebuilt receipt MUST equal sealed expected_receipt before INSERT. Then strict
rowcount1 insertion and repository require_claim/bind/index/current CAS/candidate
share that original. No INSERT OR IGNORE, equality adoption or link repair.

Same-current ANSWERING owner lookup distinguishes rolled-back validating r from
committed answered/rejected r+1, retains original admission despite terminal-null
SQL session, and rejects closure/plan/task/retirement/supersession/pending/unknown.
_resume_receipt accepts no replacement data: same authentic rollback token retries
without prepare/time/provider/reasoner calls; known commit selects pure read.
Committed read requires three-way full equality of genuine rebuilt, sealed expected
and canonical stored receipt, exact source/current/index/key/r+1 in one snapshot,
and identical committed lookup before AND after complete exit. Wrong root even
under same key ID rejects. Never return cached expected bytes as verification.

All original transaction/cancellation/unknown/incomplete/source/no-repair/abandonment
rules and the report's actual caller/composition/validation/lifecycle gates remain.
Escaped answer/run failure still closes; no public re-entry or automatic retry.
Existing successful settlement preflight and validation tuple propagation remain
mandatory, not replaced by the receipt preparation read.

## Required next proof

Before implementation, independently review this combined contract and prepare a
focused brief against accepted final route/budget sources. Genuine tests must
cover two valid stores with same key ID/different roots, full draft/ordered-field
and same-ID settlement substitution, actual rollback/committed continuation,
clock separation, same-root/different-instance success, all receipt branches,
source/index/current atomicity, claim/close races, actual original failures and
complete required production/predecessor/caller migration. No mocked HMAC failure
or fabricated settlement/current/cleanup proof. All presently unexecuted.

This is preparation toward full Task3/Phase1, not completed receipt/lifecycle/
workflow/owner/API/UI or installed/home/soak/trial/release work. All existing
Git/install/external/credential/robot/cleanup/major-policy holds persist.
