# Wake CLI composition report

## Result

Added an explicit `--activation ptt|wake` boundary to `tuntunctl talk`. The default
remains `ptt`; wake runs are available only through the existing supervised SSH path
with an active `reachy_local` deployment.

## Safety properties

- Invalid activation and wake-over-simulated requests fail before runtime construction.
- The hardware opt-in is required before wake runtime construction or SSH effects.
- Wake readiness must report the exact active local-input deployment before a turn runs.
- Live-cloud wake reuses the existing installed-resource gate, exact environment opt-in,
  interactive owner disclosure, and managed provider composition boundary.
- Fake wake never builds the PTT runtime, and existing commands retain PTT behavior.
- CLI failures remain content-free and retain the existing bounded `1..50` turn contract.

## Verification

- `tests/unit/test_cli.py`: 35 passed.
- `tests/unit/poc/test_mode_matrix.py`: 11 passed.
- Focused wake CLI tests: 5 passed.
- Ruff check and format, strict mypy, `py_compile`, Python 3.11 AST grammar, and Git
  diff checks passed.
- Only the repository's existing LangGraph pending-deprecation warning appeared.

## Remaining boundary

This is local software composition only. The commands remain disabled without exact
operator opt-ins and installed gates. No hardware, LAN, Keychain, provider, or model was
accessed, and this result is not physical wake-word or Phase 1 acceptance evidence.
