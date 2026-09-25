# Canonical persona default compatibility accepted offline

ROOT, 2026-09-24. Exact small dependency repair only. User's standing minor-design
approval applied; canonical defaults/consent/identity and guest/child restrictions
unchanged. No external/Git/installed/provider/robot/VPN operations.

Root true behavioral RED2: 09191f/session24379, actual ProfileService owner/adult
defaults rejected by actual ContextBuilder/PersonaBuilder. Added only the two
owner/adult general/neutral/standard/none matrix entries. Final formatted-code
21 passed a4ee8d/session62124 (new2 + existing persona18 + actual default1).
Exact2 Ruff and format checks passed in the same final output. Strict production
mypy f7c6f2/session67607 passed. Existing LangChain deprecation and unused mypy
configuration notes remain non-failing observations. All runtime handles terminal.

Independent source task review Approved/no C/I/M, fully ROOT-read7c6e00; reviewer
did not claim independent test execution. ROOT final hashes9adc4e:

```
8e57ecc24417b579810f8aa02523f661751c60ab3e23525ff02a0595e80e4155  apps/core/src/tuntun_core/services/persona_builder.py
1e1bd1a542aa6e82d82d7a43385c492747d292adb633783c6f8bc23e3d4044f6  tests/unit/persona/test_profile_default_context.py
```

Filtering only the exact added two lines reproduces original production hash
6476e3687658d3619c56b20cfef295bd809e4cee860e3487ec16c13decca1d11
independently and ROOTf1a99c. No unrelated source changes. Verbatim ROOT commands/
results retained in persona-default-compatibility-root-terminal.json, including
initial formatting correction and both pre/post-format GREEN runs.

This unblocked the separate identity-race baseline: b59f55/session79905 verifies
real persona preparation followed by a second identity read (2 != 1). That test
remains intentionally failing until shared binding is implemented. Prior baseline
attempt0e572f was fixture capacity setup failure;237963 exposed this persona bug.
Neither is misreported as the identity-race RED. No shared binding/deletion/full
Phase 1 completion or home-ready claim is made.
