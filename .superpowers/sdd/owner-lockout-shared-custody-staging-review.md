# Independent shared-custody helper staging review

2026-09-24. Source-only bounded staging-match review. No Python/imports, runtime, tests, collection, lint, Git, network, native allocation or production edits. Only this review is authored. ROOT retains all application/runtime authority.

## Disposition

**One narrow P2 primary-preservation regression in the style rewrite; otherwise staging matches the accepted plan.** Restore the plan's allocation-free `try/except BaseException` around the cleanup diagnostic, with the same targeted Ruff suppression already used by production native cleanup. No new matrix or custody redesign is required.

## Exact inspected artifacts

- Actual `tests/fixtures/owner_lockout_custody.py` (365 lines): `8c7d57bcc0a10a83f4161a8138d24032c1f098dcba1b7655912441ded35650b5`.
- Accepted plan `.superpowers/sdd/owner-lockout-fixture-custody-plan.md`: `4854c23dd7a330d90b5ecdb72e4d11c29053003828aa7306dbf2dd49063f0e45`.
- Its first complete Python block: `39c79d50ad15e47ab502ea73eb91958c03ae1443636b4bf32a8fee32420aaeb4`.
- Staging package `.superpowers/sdd/owner-lockout-shared-custody-staging-source.json`: `75ea9191721b205d82cbc54f033728d2879be01db49f5a4cd98e1b5cdbcfffc9`.

Read the entire staged helper and complete plan-block/final-source diff. Independently extracted the plan's first block as a text stream and confirmed it exactly matches package `planSource` with `cmp`; package `finalSource` exactly matches the actual file. All differences are formatting plus the `suppress` import and rewrite below. The package records ROOT's Ruff `f007d5` and format `8bdb37` exit-0 outputs. These are ROOT's static results, not checks performed by this reviewer. ROOT separately reports an import-only check with empty custody globals; no native behavior or fixture wireup is inferred from that report.

## P2 — `suppress` adds an unprotected allocation on the primary-preservation path

Staged lines 21–23 replace the plan's:

```python
    try:
        BaseException.add_note(primary, message)
    except BaseException:
        pass
```

with `with suppress(BaseException): ...`. Both suppress exceptions raised **inside** the body, but they are not equivalent when constructing or entering the context manager itself fails. That extra allocation/entry occurs before suppression is active. A resulting `MemoryError`/other `BaseException` can escape `owner_cleanup_note` and replace the pre-existing operation primary during cleanup. This affects the deliberately defensive retention/diagnostic path; it does not imply the ordinary successful helper flow fails.

The existing actual production `native_terminal.py:22–30` already preserves precisely this distinction: it uses `try:  # noqa: SIM105 - do not allocate a context manager on the retention path.` around `BaseException.add_note`, and documents that diagnostics must not interrupt retention or replace the primary. The accepted custody plan also used direct try/except. Static AST equivalence excluding this rewrite cannot establish this exception-path equivalence.

### Exact bounded correction

Remove the unused `suppress` import and restore:

```python
def owner_cleanup_note(primary, message):
    try:  # noqa: SIM105 - do not allocate a context manager on the retention path.
        BaseException.add_note(primary, message)
    except BaseException:
        pass
```

This adds no test case and changes no caller or native custody mechanism. It restores the accepted body and follows the existing repository rationale rather than weakening the preservation claim.

## Preservation checks that otherwise pass

- The root is installed before hook setup/raw allocation; pending-registration fields and exact path matching are intact. Genuine qualified-native/guard capture occurs before forwarding the pre-existing callback, and lexical SQLAlchemy construction retains the real wrapper/engine/pool. No event-only native inventory has reappeared.
- Native handle, saved guard reservation/registry/parent close and exact-path registry checks are unchanged. A wrapper or NullPool disposal return is still insufficient. Successful internal initialization-failure cleanup is recognized by actual guard state, not a test-owned success flag.
- Actual factory construction/returned original identity and allocating task registration are unchanged. All original release and optional outcome-exit checks remain. `owner_original` and `close_owner_original` still execute real enter/exit/aclose on the allocating task and preserve the never-entered `outcome is None` distinction.
- Synchronous connection commit/rollback/close forwarding, primary/secondary logic and incomplete-release holds match the accepted block. Async shutdown tasks remain rooted before bounded waiting; timeout does not cancel/drop the task or permit premature unlink.
- Engine disposal is an additional tracked lifecycle condition after release. Final cleanup still gates exact DB/WAL/SHM unlink behind original/native/guard/wrapper/registry checks and completed factory shutdown where a factory exists. Partial factory setup remains held. No registry/quarantine/terminal flag is assigned to manufacture success.
- Import-time statements define helpers, an empty root and a ContextVar; no new custody root, factory, engine, native connection or hook installation is performed by this module body. The staged helper is not yet evidence that its consuming fixtures were wired correctly.

After the one P2 restoration and exact successor check, this helper is suitable for narrow ROOT adoption under the accepted plan. Actual fixture integration and native release remain separate; this review claims neither seven-case retention results, connected recovery acceptance, production changes nor full-goal readiness.

## Corrected actual-source recheck — P2 closed

**Accept corrected staged helper `32856b6a5bceec4db59adc9c01b7f8cea1ebbfc7f67a53882b4e7dc5bf8f55f8` (367 lines); the P2 is closed.** This supersedes the initial staging hold. No additional finding arises from the narrow correction.

Independently hashed the current file and read its complete diff against the historical package's exact `finalSource`: only removal of the `suppress` import and restoration of the accepted `try`/`except BaseException` body with the existing native-terminal SIM105 rationale changed. Also read the complete current-file diff against package `planSource`: only formatting and the explanatory lint comment remain. No custody registration, native/guard/registry proof, original/task ownership, finalizer, error propagation or unlink logic changed.

ROOT's corrected staging report (`ebba8c02e0edd6d955801bf46d2c98ab560fafdd9d7d883e3bfd029327c485b0`) explicitly supersedes the former exception-path equivalence claim and identifies the initial package/import output as historical. It reports fresh Ruff `a785c5`, formatter `b111d6` and exact plan-AST equality; those are ROOT's checks, not reviewer execution. The old package still has historical `finalSource` at `8c7d57bc` and must not be presented as a current-byte package.

The corrected source is suitable for the bounded planned fixture integration under ROOT authority. That disposition does not substitute for reviewing the consuming fixtures or demonstrating native cleanup behavior, and does not authorize or claim production changes, a new matrix, connected recovery completion or installed operation. This recheck performed only read-only text/hash comparison and the owned Markdown update; no Python/import/runtime/Git operations occurred.
