# Canonical persona prompt control-character repair

Full installed rehearsal now reaches3 real consents, credential/client and STT.
Reasoning fails in real Redactor with PROHIBITED_CONTROL: PersonaBuilder.build
adds two LF separators itself; the canonical guest prompt has exactly2 LF.
Redactor intentionally rejects all Cc/Cf/Cs/Zl/Zp and must remain unchanged.

Owned files (clean at turn baseline):
- apps/core/src/tuntun_core/services/persona_builder.py
- tests/unit/persona/test_persona_builder.py
- .superpowers/sdd/installed-ptt-prompt-control-report.md

Use systematic debugging/TDD. Write real canonical PersonaBuilder->Redactor
regression and observe RED before editing source. Minimal fix should replace only
the builder's own inserted LF separators with ordinary spaces, retaining words,
source/rules/version bundle fingerprint and prompt bounds. Never blanket-strip or
normalize untrusted content, alter canonical assets, relax Redactor, bypass receipt
validation or broaden permissible controls. Any controls present in source/user/
memory still fail closed. Cover supported projection/language assembly as useful,
but avoid a generic sanitization framework. Existing tests and redaction negatives
must pass. No unrelated files/154 baseline edits, installs/git mutations/network/
listeners/process/real system operations. Existing .venv only.

Notify root and installed_ptt_rehearsal_impl immediately on minimal focused GREEN
so full test can resume. Then run persona/redaction/production_live_attempts and
relevant personalized context tests, Ruff/format/scoped strict mypy. Freeze files
for independent review. Report RED/GREEN, commands/hashes/limits. This is formatting
compatibility repair under small design authority, not change to safety policy.
