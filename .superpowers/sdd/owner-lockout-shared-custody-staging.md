# Shared owner-lockout test custody staging

2026-09-24. ROOT fully read accepted plan `4854c23d` (574 lines), retention successor `46b0d638` (436 lines), and independent closure review `0cc934e4`. ROOT accepts the bounded source plan; this does not release connected native tests or production changes.

ROOT added only `tests/fixtures/owner_lockout_custody.py`, SHA-256 `8c7d57bcc0a10a83f4161a8138d24032c1f098dcba1b7655912441ded35650b5`. It is the first complete module block from the accepted plan, formatted, with one equivalent note-helper simplification: try/except BaseException/pass becomes `with suppress(BaseException)` around `BaseException.add_note`. No resource cleanup exception handling is broadened and no native/factory/guard/outcome release condition changes. Ruff requested this style change.

Exact plan/final strings and static outputs are in `owner-lockout-shared-custody-staging-source.json`. AST `3e8c9d` exit0 verifies the complete accepted-module AST with only that explicit note-helper rewrite/import; formatting has no other semantic delta. Ruff `f007d5` exit0 and formatter check `8bdb37` exit0. Import smoke `13de1b`/session28195 -> `eca693` exit0 verifies the module imports and its global custody list is empty; it allocates no test engine/factory/native/task and installs no hooks. That smoke is not native custody behavior qualification.

This helper has not been wired into the main/retention/local-grant test modules yet. Independent actual-source staging review is delegated to `owner_lockout_persistence_design`, source-only. No existing fixture or production source was modified for this step. All ROOT runtime handles are terminal.

## Review correction — preserve the exact no-allocation note path

The reviewer identified that the suppress rewrite could itself allocate/enter a context manager outside the protected body, unlike the accepted try/except. ROOT confirmed actual `native_terminal.py:26` already documents the same no-allocation requirement. ROOT restored the exact plan's try/except with the same targeted SIM105 explanatory comment and removed the suppress import. The preceding semantic-equivalence claim is superseded; the originally staged8c7d version and its package/import results remain historical only.

Corrected module SHA-256: `32856b6a5bceec4db59adc9c01b7f8cea1ebbfc7f67a53882b4e7dc5bf8f55f8`. Ruff `a785c5` exit0 and format `b111d6` exit0. A fresh AST comparison now verifies **exact** equality with the accepted complete plan block, with only whitespace/comments differing; no exception-path rewrite remains. Corrected import smoke is tracked separately. No native/helper behavior qualification is inferred.
