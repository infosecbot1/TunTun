# Guest batch — independent applied source review

2026-09-25. Reviewer: `family_custody_review`. Source-only shell and Markdown; no Python/import/test/native/Git execution. **Resolved source verdict: no remaining concrete blocker found.** All ten replacement bodies match the reviewed proposals; the detected out-of-scope helper deletion was restored exactly and both prior test bodies remain intact. The initial defect and correction are retained below.

## Detected preservation blocker — resolved

At test-module SHA-256 `a609ed94f1ce508a5b6b4a6a861ed609258ab22f59f952a113c12ad77cd51aa4`, the top-level `_seed_accepted_guest_consent_context` definition was absent, while the prior accepted roundtrip and decline tests still called it (then lines 988 and 1096). These two unchanged tests would raise `NameError`. This deletion lies outside the ten authorized replacements and is not exposed by selecting only the new ten cases.

ROOT confirmed that its replacement slicing stopped at the next pytest decorator and swallowed the intervening async helper after the wrong-device test. ROOT retained and restored the exact original 1,887-character helper without changing the ten replacement bodies. The correction was exact helper restoration, not a new helper implementation, modified prior tests, extra fixture/lifecycle or changed expectation.

After restoration and formatting, independently compared the helper and both prior migrated test bodies against the previously accepted complete proposal, and all ten new bodies against their reviewed proposal blocks. All thirteen body comparisons match exactly, excluding only trailing inter-definition whitespace. The helper is again defined at line 978. Final reviewed test-module SHA-256: `f2102aa9cd05beff74afafc342720506f5976da03b93c54c1316b2c86f839e00`. The reviewed fixture hash remains `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10`.

Read ROOT's `guest-batch-preservation.json`: its correctly bounded reconstruction replaces only ten decorated functions, ending at the next **any** top-level declaration, and reports exact complete-file equality outside those replacements plus exact helper restoration (95,563 original / 99,019 pre-format resulting characters). That artifact explicitly proves the pre-format file; ROOT reports formatting restored only ten inter-definition blank lines, and final whole-file formatting preservation was still to be rechecked when this review read it. This reviewer independently verified the final thirteen function bodies, not a separate full-file reconstruction of ROOT's in-memory original.

ROOT reported a retained two-case `NameError` reproduction (`9dd2ee`) and corrected two-case pass (`da9cae`, 2.35 seconds). Those results are ROOT evidence; this source review did not execute or separately audit those terminal artifacts. The missing-definition source defect itself is independently confirmed resolved.

## Ten applied bodies match the reviewed source

Read all complete original bodies before application and both complete proposals. Independently compared each applied function body against its corresponding proposal block with read-only text extraction/diff, excluding only trailing inter-definition whitespace. All ten comparisons were identical:

- Three signed-presentation cases and two restored-expiry cases from `guest-signed-expiry-delta.md`, SHA-256 `232fd1d57fc229adbe29ad375bc4082ef1600f9450f9bb097af34d9ba0630984`.
- Five bootstrap cases from `guest-bootstrap-delta.md`, SHA-256 `6b6cac8621d4c87a67660fb84b320b8cf6b83e4dd0018dccaa59ef84a6ef9fb4`.

Exactly ten definitions have one test-local `guest_identity_base` marker each. The two previously migrated roundtrip/decline definitions retain `identity_base` and their corrected tuple-materialized readbacks. No matrix, generic module marker or mixed legacy-factory use is introduced into a replacement body.

## Original predicates and genuine services

The signed positive retains actual generated Ed25519 signing/verification, real sequence acceptance/persistence, exact event dictionary/commitment, actual presented challenge and literal global `subject_count == 0`. The forged case retains real zero-signature rejection, subsequent absent-presentation denial and zero events. The wrong-device case retains actual successful signed persistence from device B before denial for a session on device A. Neither denial is replaced with an earlier fake/missing setup error.

Both expiry cases preserve real issuance followed by actual HMAC re-signing with the same factory key bundle at +29/+31 minutes. Original signer key, accepted/consumed and receipt-linkage assertions survive; the overlong case still denies at the session bound with open challenge and zero receipts. Explicit acceptance time remains `now`.

The bootstrap positive retains every original purpose/responder/result/presentation relation, real HMAC-valid consent evidence, consumed-challenge denial, sequence and HMAC-field check, exact receipt set, literal `subject_count == 0` and bounded persisted-string prompt privacy scan. The decline retains the raw-response value, anchored public error, absent cause/raw-response leak, presenter stopping after STT and exact global `(3, 1, 0)` counts. Live-challenge and replay tests preserve actual first acceptance and replay at +1 second. Mid-sequence failure retains the wrong second device and the exact sole accepted-STT challenge/receipt after prior commit.

No signing, guest service, audit writer, validator, repository, sequence store or exception is patched. The bootstrap/expiry presentation rows remain the original synthetic fixture input; signed tests remain isolated cryptographic evidence, not physical/attended Reachy provenance. The original privacy scan is not expanded into a claim about all database fields.

## Worker, data and fixture boundaries

Each applied replacement runs exactly one canonical tracked exercise. All explicit SQL uses `_canonical_sql`/actual owned originals; setup/restoration commits and read rollback remain separate from real service transactions. No raw engine access, new factory/native owner, local closer, registration, ownership transfer or cleanup override is present in the ten bodies. A single worker does not merge service transactions, so the mid-sequence prior commit remains observable.

All test-authored SQL readbacks return only exact built-in data: plain dictionaries created from row mappings inside the worker, tuples materialized inside the worker, scalar strings/integers, or lists of primitive dictionaries. No SQLAlchemy Row/RowMapping, result, cursor, connection or generator escapes the closed-data boundary. No recurrence of the earlier two-case Row-return defect was found.

Inspected applied `tests/owner_lockout_support.py` (SHA-256 `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10`): the explicit new phase alone skips the synthetic owner seed; it retains the same observed engine, accounting factory and full real identity composition. Its branch asserts shared identities/no originals, checks the bound authority/factory, and returns before canonical credential insertion/reconciliation. It exposes no owner/household/fence. Existing guest setup therefore creates its original SQL household/device/session, preserving zero-subject semantics without deleting authority or fabricating a family allow. The enclosing sole fixture finalizer remains responsible for cleanup. Separate fixture review/runtime acceptance remains ROOT's evidence.

## Unchanged dependency and evidence limits

The shared builder definition and original helpers must remain despite no remaining calls from these ten in-module definitions: 15 external helper consumers are still outside the slice. No helper deletion, broader legacy migration, native CLI or whole-module execution is authorized by this review.

ROOT has reported the signed positive and then the new-ten selection passing; this source review has not audited their terminal artifacts and does not independently claim those results or native cleanup success. The selected-ten result alone did not detect or resolve the sibling helper regression; exact source restoration and the separate prior-two correction address it. No installed-home, broad-suite or full-goal completion claim is made.
