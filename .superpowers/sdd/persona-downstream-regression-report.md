# Persona downstream lifecycle regression report

Date: 2026-09-20

## Scope

Added one test-only downstream contract module:

- `tests/unit/identity/test_persona_profile_lifecycle_compatibility.py`

No production source, shared test helper, existing test, dependency, key, database,
hardware, or Git state was changed by this contribution.

The regression uses the repository's actual `ProfileService`, actual
`ProfileCrypto`, and actual `ProfileLifecycleActionMapper`. It intentionally uses
the existing in-memory identity fake UoW/repository/auth fixtures and the small
mapper-test authority/source/clock/ID collaborators. It is therefore a bounded
downstream compatibility proof, not real SQLCipher persistence or real owner
authentication proof.

## Contract covered

The two parameterized cases prove:

1. An adult persona replacement followed by owner profile-export preparation.
2. A consent-independent adult persona clear followed by owner profile-delete
   preparation. The clear fixture begins with encrypted traits and has no
   personalization consent installed.
3. Both mutations advance the profile version exactly once and reseal the display
   label ciphertext rather than retaining the old envelope.
4. The exact decomposed/Unicode label `Cafe\u0301 · अनन्या 🪷` opens unchanged at
   the new profile version and is included in the prepared lifecycle display.
5. The prepared lifecycle draft binds the new profile version.
6. A changed label still fails with exact
   `profile_confirmation_label_mismatch`.

## TDD evidence

### RED 1: direct coherence observation

Before the primary production repair was present:

```text
.venv/bin/python -m pytest -q tests/unit/identity/test_persona_profile_lifecycle_compatibility.py
FF
2 failed, 1 warning in 0.41s
```

Both cases first failed at the explicit ciphertext transition assertion:

```text
assert updated.encrypted_display_label != profile.encrypted_display_label
AssertionError: ... == ...
```

This recorded that persona replacement and clear advanced profile version 1 to 2
while preserving the version-1 label envelope byte-for-byte.

### RED 2: actual downstream mapper boundary

The assertion order was then refined, without changing production source, so the
actual mapper was the primary downstream boundary:

```text
.venv/bin/python -m pytest -q tests/unit/identity/test_persona_profile_lifecycle_compatibility.py
FF
2 failed, 1 warning in 0.36s
```

Both `replace-then-export` and `clear-then-delete` failed in
`ProfileLifecycleActionMapper.map_in_uow` when it opened the old display-label
envelope using the new profile version. The mapper fail-closed result was:

```text
PermissionError: profile_mutation_target_unavailable
```

### GREEN after the primary repair

After the independently owned production repair added atomic label resealing:

```text
.venv/bin/python -m pytest -q tests/unit/identity/test_persona_profile_lifecycle_compatibility.py
..
2 passed, 1 warning in 0.25s
```

The sole warning is the existing LangGraph pending-deprecation warning from the
installed environment; there were no test warnings introduced by this module.

## Static checks

```text
.venv/bin/ruff format --check tests/unit/identity/test_persona_profile_lifecycle_compatibility.py
1 file already formatted

.venv/bin/ruff check tests/unit/identity/test_persona_profile_lifecycle_compatibility.py
All checks passed!
```

No file-level type-check suppression was retained. The parent task's strict mypy
gate applies to the changed production modules; this fixture-heavy unit module was
not claimed as an independent strict-mypy target.

## Frozen artifact

```text
57479d4b946797e2e6cce1519eb9e588f9b1a203f69557d6da78253ee7202638  tests/unit/identity/test_persona_profile_lifecycle_compatibility.py
```

The test file was frozen after the final format, Ruff, and targeted pytest run.
Root owns integrated reruns, review, and source/report aggregation.
