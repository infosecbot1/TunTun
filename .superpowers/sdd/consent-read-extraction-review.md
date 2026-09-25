# Consent-read extraction: independent spec and quality review

2026-09-25. Verdict: **PASS at source level; no blocking findings.** Scope is the standalone consent-read extraction and its two new unit tests, not action-evidence composition, release-script integration, or completion of the full family-delivery goal.

This reviewer performed only shell source reads/comparisons and this Markdown edit. No Python, imports, type checker, test runner, native engine, Git, or installed-state operation was run. ROOT reports 204 passing new/current/latest/full-consent unit cases; that is ROOT's execution evidence, not an independently executed result here. Strict typing and the planned accepted-native direct-reader checks remain ROOT's verification responsibilities.

## Reviewed source and exact comparison

Read the complete `docs/superpowers/plans/2026-09-25-consent-read-extraction.md`, its referenced capability-composition specification, complete `.superpowers/sdd/consent-read-extraction-delta.md`, actual `tests/unit/identity/test_consent_read_service.py`, the applied consent implementation, real `HmacReceiptSigner`, and relevant in-memory fixture construction/transaction/receipt methods.

The implementation was already applied when the source review began. ROOT subsequently supplied the captured original at `.superpowers/sdd/consent-read-before.txt`; independent `diff -u` comparisons against it all returned exit 0 with no output:

| Preserved part | Captured original lines | Applied `consent.py` lines |
| --- | --- | --- |
| Complete read-method block | 517–786 | 296–565 |
| Mutation helpers and grant/revoke methods | 304–515 | 589–800 |
| Existing constructor signature | 284–294 | 569–579 |
| `_require_subject_authority` through the remaining file | 788–1225 | 802–1239 |

The 270-line read block also exactly matches both the added and removed blocks of the proposal. The full original/applied diff contains only the proposed comment/protocol/class/constructor changes and relocation, plus removal of an extra terminal blank line in the captured baseline. The actual 124-line test file matches the plan's dynamic-discovery test code byte-for-byte.

Review pins (SHA-256):

- Applied `consent.py`: `4f70cc7d34031d2df6ee6c0574a2da971961a42e4a4749b3000b31eef28e8786`.
- New test file: `e384b556ef7c6228d87fcfcc48061d50599fd1f842b1036e3696416c25159e2f`.
- Complete production proposal: `46840067c3616828ec34c5d37d423dec44d3c149a89d956a645745bbb422c02a`.

## Spec compliance

**One implementation, genuine inheritance.** `ConsentReadService` owns all nine original read methods, including `_require_current_subject` and `_require_receipt_authority`. `ConsentService(ConsentReadService)` does not redeclare or wrap them. Normal descriptor lookup therefore exposes the same functions on both classes; the static validator remains a static method. Dynamic `self.require_current_in_uow`, `self.require_current`, and private-validator dispatch are retained. Class-level observers attached specifically to `ConsentService` continue to apply to that subclass; they do not automatically observe a future standalone reader, as the proposal explicitly warns.

**Validation, ordering, and latest state are unchanged.** Exact block equality preserves the existing distinction between current eligibility before HMAC in `require_current_in_uow` and authenticated facts before noncurrent-state reporting in assessments. Subject activity, purpose eligibility, exact model/type/UTC/generation checks, HMAC field ordering and scope, adult self-authority, current guardian lineage, and exact denial strings remain intact. Latest assessment retains guardian-change precedence over decision/time and no fallback to an older receipt. Reads still query `latest` afresh and add no cache or current-pointer dependency. `require_current_hmac_valid` still checks the requested household after rollback/context exit; `is_current` catches only `ConsentDenied`; `verify_receipt` still refuses guardian evidence without current subject state.

**Signer field and protocol contract are preserved.** The verification-only base requires `ReceiptVerifierPort.verify_fields` with the original signature. `ReceiptSignerPort` extends that port and retains `sign_fields`, so full-service and guest-service dependencies still require both operations. `ConsentService` retains its existing constructor signature and accepts the stronger signer, passes the identical object to the base, and reassigns the same `_signer` field with the stronger annotation. No second verifier slot, captured method, wrapper, or stale reference is introduced. Rebinding the subclass `_signer` therefore affects both inherited reads and mutation signing. The base performs only two assignments and does not dispatch into partially initialized subclass state. Strict-mypy acceptance of the explicit subtype annotation is a verification gate, not assumed by this source review; no source workaround or weakened port is recommended.

**Mutation API and policy are untouched.** The original eight constructor dependencies, their positional order, mutation fields, all grant/revoke bodies and signatures, scope identity checks, action binding, passkey freshness, signing, pointer updates, revocation cascade, and audit/commit behavior remain unchanged. Guest challenge/consent code, mutation coordinator, receipt serialization and timestamp helper are byte-identical to the captured original.

**No new resource ownership or policy.** The new constructor retains an injected factory and verifier only. It creates no engine, factory, original, mutation scope, facade registration, clock, or owner, and exposes no close, grant, or revoke method. Original top-level read wrappers still enter their injected UOW and roll back; in-UOW reads continue using the caller's original. This is a narrower service capability, not a claim that the broad injected UOW protocol or arbitrary injected verifier is a security sandbox. Existing caller authorization remains necessary; authenticated receipt reads do not confer an owner session, recovery qualification, or attended setup provenance.

## Test quality

The first test directly checks same factory/signer identity, all nine inherited method identities and their absence from the subclass dictionary, absence of mutation/cleanup methods on the reader, and retention of the full service's signer. The deliberate `getattr` assertion is consistent with the plan's expected feature-missing RED instead of an import-time collection failure.

The second test uses the real HMAC implementation and existing in-memory repositories, not an always-true verification stub. It proves direct construction can read a genuinely signed child/guardian receipt, both assessments report the current receipt, and rebinding/restoring the full service's signer preserves shared-field behavior. Inserting a newer corrupt future receipt after the first read checks fresh latest lookup and the intentionally distinct current-versus-assessment error ordering. The fixture's `install_latest` appends to receipt history; rollback restores snapshots, so this is not a fake cached-current reader.

These two tests are appropriately finite extraction checks. They are not claimed as SQL isolation, native lifetime, real owner authentication, or recovery qualification evidence. The existing unchanged current/latest matrices and full consent unit tests supply broader policy regression coverage; the plan separately requires the genuine accepted `identity_base` direct-reader/native rollback checks. No expansion of the test matrix or production policy is needed to accept this source delta.

## Delivery boundary

No changes requested for this extraction. Continue ROOT's planned strict typing, focused formatting/lint, accepted-native direct-reader/re-read/tamper/rollback and existing consumer controls. Action-evidence extraction and release-script dependency replacement remain separate reviewed slices; this review does not authorize a new native lifetime or establish script completion.
