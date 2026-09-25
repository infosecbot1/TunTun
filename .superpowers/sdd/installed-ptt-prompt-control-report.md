# Installed PTT prompt-control compatibility repair

Date: 2026-09-20

## Scope and root cause

The real canonical `PersonaBuilder` guest/English prompt was 390 UTF-8 bytes and
contained exactly two prohibited characters: LF (`Cc`) at offsets 96 and 184.
Both were inserted by `PersonaBuilder.build`; `Redactor.sanitize` correctly
rejected the prompt with `ValueError: PROHIBITED_CONTROL`.

The repair changes only those two builder-owned separators from LF to ordinary
spaces. It does not normalize source, rule, user, or memory content; change
canonical prompt assets; change the prompt-bundle fingerprint input; relax
`Redactor`; or bypass receipt validation. Controls supplied by any input remain
subject to the unchanged fail-closed redaction policy.

## RED / GREEN evidence

RED, before the production edit:

```text
.venv/bin/pytest -q tests/unit/persona/test_persona_builder.py::test_canonical_persona_prompt_is_accepted_by_redactor
FAILED ... ValueError: PROHIBITED_CONTROL
1 failed, 1 warning
```

GREEN, after the two-separator edit:

```text
.venv/bin/pytest -q tests/unit/persona/test_persona_builder.py::test_canonical_persona_prompt_is_accepted_by_redactor
1 passed, 1 warning
```

The root coordinator and `installed_ptt_rehearsal_impl` owner were notified
immediately after focused GREEN.

## Covering verification

```text
.venv/bin/pytest -q tests/unit/persona/test_persona_builder.py tests/unit/providers/test_redaction.py tests/unit/poc/test_production_live_attempts.py tests/unit/persona/test_language_tracker.py tests/unit/poc/test_installed_live_cloud_context.py tests/integration/test_personalized_conversation_workflow.py tests/acceptance/test_bilingual_personas.py
147 passed, 1 skipped, 1 warning

.venv/bin/ruff check apps/core/src/tuntun_core/services/persona_builder.py tests/unit/persona/test_persona_builder.py
All checks passed!

.venv/bin/ruff format --check apps/core/src/tuntun_core/services/persona_builder.py tests/unit/persona/test_persona_builder.py
2 files already formatted

.venv/bin/mypy --strict apps/core/src/tuntun_core/services/persona_builder.py
Success: no issues found in 1 source file

git diff --check -- apps/core/src/tuntun_core/services/persona_builder.py tests/unit/persona/test_persona_builder.py
exit 0, no output
```

The only test warning was the existing LangGraph `allowed_objects` pending
deprecation warning. The skipped case was preserved by the covering suite.

An installed-environment diagnostic built all 36 combinations of the nine
supported projection tuples and four supported language modes, then passed each
canonical prompt through the real `Redactor.sanitize`: 36/36 accepted. Prompt
sizes ranged from 390 to 507 UTF-8 bytes against the unchanged 32,768-byte
system-prompt maximum.

## Frozen evidence

- Prompt bundle SHA-256: `762901c04519ca84f92e08e5bb51dbec02aa1d073618b4b2f8cba18e51bb3829`
- `persona_builder.py`: `6476e3687658d3619c56b20cfef295bd809e4cee860e3487ec16c13decca1d11`
- `test_persona_builder.py`: `3787018779ab252461136b7286a88c100143dcf711c0e6f95280c09f7d47828a`
- Prompt file read maximum: 65,536 bytes (unchanged)
- Version file read maximum: 8,192 bytes (unchanged)
- Built system prompt maximum: 32,768 bytes (unchanged)

No installer, network, listener, process, real-system, or Git mutation was
performed.
