# Adult reader — independent applied-source review

**Spec: ACCEPT. Quality: no actionable finding in the applied amended slice.** Scope is the two reader definitions, the explicitly amended legacy wrapper, the new shared row helper and canonical wrapper, plus the module import/plugin. No Python edits/imports, runtime/native tests or Git operations were performed by this reviewer.

## Independent preservation results

Read the full preserved baseline, current module, complete applied diff, amended shared-seed definitions and both planned test replacements. Read-only JavaScript text comparison establishes:

- Baseline is **36,391 characters**, current source **38,175**.
- All three applied helper definitions exactly match the amendment's complete code blocks; both complete decorated test definitions exactly match the reviewed plan blocks.
- Of the original 20 top-level definitions/classes, exactly three change: `_seed_adult_enrolled_templates` and the two selected reader tests. **All 17 other original definition/class spans are byte-identical.** Exactly two helpers are added: `_seed_adult_enrolled_template_rows` and `_seed_adult_enrolled_templates_owned`; none is removed.
- The original engine-context row body is byte-identical to the applied shared row body after removing exactly one indentation level. Every SQL statement, signer/encryption argument, seed value and ordering is therefore retained. This reviewer did not run an AST parser; ROOT's AST verification is separate.
- Reconstructing the entire current module from the baseline with only those three replacements, the two helper additions, `lockout_support` import and support-plugin declaration yields **exact full-source equality**. Constants, other imports, every child/constructor-registration test and unrelated helpers remain unchanged. The contextual diff's adjacent closing parentheses are not an unintended preceding-helper edit.

## Applied behavior and ownership

The shared row body has the original five INSERT operations once, not duplicated between wrappers. The legacy wrapper retains the full original signature, signer/deadline construction before its same `engine.begin()` context and transaction behavior, delegating identical arguments. The canonical wrapper creates the same signer/deadline and delegates those same values inside the actual `_canonical_sql(..., commit=True)` callback. Neither wrapper calls the other or changes transaction ownership. The unchanged child-revalidation consumer still calls the original wrapper interface; its native execution is not claimed by these selected tests.

Both selected tests use local `guest_identity_base` parametrization and one module-qualified canonical exercise. They assert zero originals/open registration, then construct the real reader using the exact observed factory, actual consent service and same clock before any seed/read allocation. No new factory, engine, scope, owner or authentication result appears. Seed/expiry callbacks return `None`; real reader SQL materializes primitive tuples; snapshots remain inside the exercise. Fixture teardown remains the sole factory closer.

The limit case preserves original real codec root/key ID, real signed current FACE receipts, committed 64-chain setup, exact 64-template assertion, one separately committed added chain in the same household and exact 65-limit denial type/message. The expiry case preserves its original codec root/key ID, single approved adult chain, separate exact `now - 1 second` ceremony-expiry UPDATE and both original assertions: one template with no template expiry. No clock advancement, template expiry substitution, decryption claim or artificial denial replaces those predicates.

All HMAC/encryption and receipt/current-pointer/enrollment/template linkage inputs remain real original reader data. Random auth-receipt IDs and inserted approved enrollment rows remain explicitly synthetic test inputs, not genuine issuance or family qualification. The previous duplicate-helper quality miss is superseded by the applied shared-body amendment and corrected review provenance.

## Runtime evidence boundary and pins

Read ROOT artifact `adult-reader-expiry.json`: terminal `6eab92`, exit 0, **1 passed in 1.65s**, for the exact original expiry singleton. This is attributed ROOT execution evidence, not a test independently run here. No limit-case or final88 result was consumed for this applied-source verdict; final selector/static/pin verification remains ROOT's responsibility. Source compatibility is not itself evidence of runtime cleanup or latency.

Current target SHA-256: `b86f4b4dc13c96be0e32213e9be7154488530c32a3d78d639a3d5dd1b15ea239`. Accepted support remains `ce255d68bbab394bfef1325172627efd0d00bdab41c75bc9d2e5705632676c10`. Any subsequent formatter-only changes need their preservation/pin successor recorded. No whole-module, child writer, installed/home or full-goal completion follows from this review.

## Earlier Markdown tool side-effect record

For accurate provenance, the earlier malformed Markdown patch attempted an unintended `*** Add File: /Users/sishra9/placeholder` with body `placeholder`, after the intended review-provenance edit. The tool exited 1 with `Failed to create parent directories for /Users/sishra9/placeholder`; the intended Markdown update had already applied. Read-only existence check `b8f5e3` confirms both `/Users/sishra9/placeholder` and `/Users/sishra9` are absent. No out-of-scope file/directory was created, and no cleanup or further write outside the designated Markdown artifacts was attempted. This incident did not modify the Python source under review.
