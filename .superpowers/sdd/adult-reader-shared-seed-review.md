# Adult reader shared-seed amendment — independent review

**Spec: ACCEPT. Quality: ACCEPT; the prior duplication finding is resolved.** This verdict applies to all three complete definitions in `adult-reader-shared-seed-amendment.md` together with the unchanged two test replacements/import/plugin in `adult-reader-plan.md`. Source-only inspection and Markdown edits; no Python/import/runtime/native/Git/network execution.

## Direct preservation checks

- Independently extracted the original `_seed_adult_enrolled_templates` context-manager body and removed exactly one indentation level. The proposed `_seed_adult_enrolled_template_rows` body is **byte-identical after that dedent: 4,433 characters**. All five INSERT statements, ordering, parameters, UUID generation, signer calls, consent field arguments, codec input/context and time arithmetic are unchanged. This is a text equality check; ROOT's proposed AST check remains separate and was not run by this reviewer.
- The legacy wrapper's complete original signature is byte-identical. It still constructs `HmacReceiptSigner(keys.receipt.root_key, key_id=keys.receipt.key_id)` and `now + timedelta(days=1)` before entering the same `with database.engine.begin() as connection`. It passes the actual connection, that signer and codec, then the unchanged household, now, deadline, count and create-household flag to the shared function. Successful context exit commits as before; exceptions retain the engine context's original rollback path. No async helper or accepted owner is invoked by this wrapper.
- The accepted wrapper has the same interface used by both proposed test replacements. It constructs the same signer/deadline before calling canonical SQL; its synchronous callback passes exactly the same positional/keyword argument mapping to the shared function. It calls only `lockout_support._canonical_sql(factory, seed, commit=True)`. The callback and wrapper implicitly return `None`, not the connection, signer, codec, row or result handle.
- The complete decorated test blocks in the amended plan are byte-identical to those previously reviewed. Registration still precedes the first original, exactly one canonical exercise remains per case, and the original expiry and 64→65 assertions and codec roots are unchanged.

## Design and custody

There is now one source of row/signing/encryption logic: exactly five INSERT occurrences across all three definitions. The wrappers contain delegation only, preventing drift between the accepted cases and the retained child-revalidation caller. The shared helper is resource-ownership-free, not mathematically pure: it deliberately performs the original writes, UUID generation and real cryptography through supplied collaborators, but opens/closes no connection, factory, engine or transaction and does not commit. That is the appropriate narrow extraction boundary.

Legacy and accepted transaction ownership remain separate. Neither wrapper calls the other or supplies an engine-shaped adapter. The accepted tests still use the same genuine observed factory and canonical committed originals; fixture teardown remains sole factory closer. This extraction does not execute the unselected legacy caller, claim its native lifetime is accepted, or extend the selected matrix.

The only original helper now allowed to change is the named legacy wrapper, whose behavior/signature are preserved by delegation. The plan's top superseding section makes that amendment explicit; lower copied “byte-identical wrapper” and duplicated-helper text is historical, not current application text. Other original helpers/tests remain preservation targets. This limited shared-body refactor resolves the maintenance issue without changing production, fixture composition, authentication/qualification or resource lifetime.

## Provenance and remaining verification

`adult-reader-proposal-review.md` now explicitly withdraws its original no-finding quality verdict for the duplicated architecture and directs current acceptance here. Its original predicate/API analysis remains relevant because both test replacements and the row operations are unchanged.

No runtime success is claimed. ROOT must still apply this amendment rather than historical Task 2, verify wrapper/body/neighbor preservation and run both complete original selectors with accepted custody. Any actual failure must be retained and diagnosed. This review grants no broader legacy runtime execution or readiness claim.

Reviewed amendment SHA-256: `5e4b9d5673ffafb61b88bf02b9b087cfdc372e1660556d2efac168ea800ca905`. Original target remains `168ae1b2ab9a62f7c01a4dd09af53180b995f09977ad9f21be294f179d54333a` at review.
