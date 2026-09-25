# Release-script untyped-Core-import audit

## Result

The three `import-untyped` diagnostics are caused by the *ad-hoc direct mypy
invocation resolving the editable installed `tuntun-core` distribution* instead
of the workspace source tree.  They are not three independent release-script
typing defects, and source inspection does not support suppressing them.

Root's `TERMINAL0` control check, with the repository source roots in
`MYPYPATH`, reported success for `scripts/evidence.py`,
`scripts/run_release_ceremony.py`, and `scripts/collect_target_runtime.py`
(apart from the unchanged unused-override note).  That directly separates the
diagnostics from the annotated Core source.

## Evidence

* The recorded current and shadow-file baseline both report exactly these
  diagnostics: `scripts/evidence.py:26` (`...keychain.provider`),
  `scripts/evidence.py:792` (`...keychain.macos`), and
  `scripts/run_release_ceremony.py:1435` (`...keychain.macos`), each saying the
  module is installed but has no stubs or `py.typed` marker
  (`.superpowers/sdd/release-manifest-root-final-terminal.json`, `statics[2]`
  and `mypyBaseline`).
* Those are ordinary local Core imports, not optional third-party imports:
  `scripts/evidence.py:26-30` and `:792-803`, and
  `scripts/run_release_ceremony.py:1434-1439`.  The imported source exposes
  concrete annotations: `apps/core/src/tuntun_core/services/secrets.py:51-64`
  declares `validate_secret_value(value: bytes) -> bytes` and the `SecretProvider`
  protocol; `apps/core/src/tuntun_core/adapters/keychain/provider.py:3-12`
  re-exports them.  Thus the companion `no-any-return` at `evidence.py:634` is
  the expected downstream consequence of mypy skipping that import, not evidence
  that the function's source return type is `Any`.
* The repository's existing isolated mypy convention deliberately resolves
  workspace sources: `scripts/run_isolated_module.py:16-21` lists Core and its
  sibling source roots, and `:32-46` owns `MYPYPATH` from that list.  This is the
  established local-package resolution pattern.
* In contrast, the normal Makefile `typecheck` command checks the package source
  roots (`Makefile:10-12`), and CI runs `make check`
  (`.github/workflows/ci.yml:102-111`).  Neither gate directly type-checks these
  release scripts via the installed-Core resolution path.

## Package-marker finding (bounded)

Core currently has no source marker: `git ls-files` finds
`packages/contracts/src/tuntun_contracts/py.typed` and
`packages/privacy_atomic/src/tuntun_privacy_atomic/py.typed`, but no
`apps/core/**/py.typed`.  This differs from the sibling packages.  Privacy also
explicitly includes its marker in setuptools package data
(`packages/privacy_atomic/pyproject.toml:11-18`).

This is a real **potential installed-wheel typing metadata gap**, but it is not
shown to be the required fix for the release-script check: the maintained
source-resolution path already makes the three imports type-check, and no
current Core wheel gate asserts marker presence.  Core uses Hatchling
(`apps/core/pyproject.toml:47-49`); its only declared wheel additions are
`force-include` entries (`:54-83`), and the custom hook only appends those
resource files (`apps/core/hatch_build.py:50-64`).  `core-wheel-smoke` does build
and install a wheel (`Makefile:80-99`), but its installed assertions begin at
`:100` and do not check `tuntun_core/py.typed` or run mypy against installed
Core.  Source-only evidence therefore cannot claim that merely adding a marker
would be included in the actual wheel or that this existing release check should
be converted to installed-wheel type checking.

## Recommended bounded next check for ROOT

Treat the direct release-script mypy command as a local-workspace check and use
the existing owned source-resolution convention (explicit `MYPYPATH` containing
the five workspace `src` roots, or a narrowly extended owned wrapper) before
declaring the release scripts clean.  Keep the Core marker question separate.

Only if the project intends to support type-checking consumers against the
*installed* `tuntun-core` wheel, make a small packaging-gate change that checks
both conditions together: a built isolated Core wheel contains
`tuntun_core/py.typed`, and a mypy consumer import sees the Core annotations.
Do not add a marker or suppress these diagnostics until that wheel-level policy
and inclusion check are chosen.
