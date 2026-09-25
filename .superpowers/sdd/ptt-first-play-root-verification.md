# First-play repairs root verification

Scope: three bounded production repairs and one test-only deployment fixture correction. Not full installed end-to-end or hardware readiness.

## Fresh final-code covering runs
- Post guest-v2, eight Python files: Ruff check and format pass; four production modules pass strict mypy with --follow-imports=silent. Only unused LocalAuthentication config note.
- Root combined22-file selection:430 passed,2 warnings in20.46s, exit0.
- Root CLI fixture + bundle CI selection:54 passed,1 warning in4.55s, exit0.
- Ninth file Ruff/format pass; nine-file diff whitespace check passes.
- Final broad matrix:1818 passed,2 skipped,2 warnings in142.20s, exit0. No exclusions.
  Skips: Linux /proc/self/fd descriptor proof on macOS and installed OpenSSH loopback
  proof unavailable in sandbox. Warnings: LangGraph pending deprecation and pytest
  provider_routes assertion-rewrite warning. Neither suppressed.

Covering command:
```sh
.venv/bin/python -m pytest -q -rs tests/unit/poc/test_installed_live_cloud_production.py tests/unit/poc/test_installed_live_cloud_admission.py tests/unit/poc/test_installed_live_cloud_context.py tests/unit/poc/test_installed_live_cloud_composer_state.py tests/unit/poc/test_live_cloud_resource_bundle.py tests/unit/poc/test_reachy_a05_talk_runtime.py tests/unit/poc/test_openai_poc_voice.py tests/unit/poc/test_managed_live_cloud_runtime.py tests/unit/poc/test_live_cloud_poc.py tests/unit/reachy/test_live_ptt_safety_authority.py tests/unit/reachy/test_stop_loop.py tests/integration/test_session_exclusivity.py tests/integration/test_turn_cancellation.py tests/integration/test_turn_lifecycle.py tests/integration/test_live_voice_sql_sessions.py tests/integration/test_installed_live_cloud_context_sql.py tests/integration/test_installed_guest_context_lifecycle.py tests/integration/test_managed_reachy_ptt_cleanup.py tests/integration/identity/test_local_guest_disclosure_presentation.py tests/integration/identity/test_guest_cloud_signed_event_ingress.py tests/unit/identity/test_guest_cloud_consent_bootstrap.py tests/integration/reachy/test_production_composition.py
```

Final broad command:
```sh
.venv/bin/python -m pytest -q tests/unit/poc tests/unit/reachy/test_live_ptt_safety_authority.py tests/integration/test_session_exclusivity.py tests/integration/test_live_voice_sql_sessions.py tests/integration/test_installed_live_cloud_context_sql.py tests/integration/test_installed_guest_context_lifecycle.py tests/integration/test_managed_reachy_ptt_cleanup.py tests/integration/identity/test_local_guest_disclosure_presentation.py tests/integration/identity/test_guest_cloud_signed_event_ingress.py tests/unit/identity/test_guest_cloud_consent_bootstrap.py tests/integration/reachy/test_production_composition.py tests/ci/test_reachy_a05_bundle.py -rs
```

## Initial broad failure and bounded repair
Initial result:14 failed,1775 passed,2 skipped,2 warnings in112.52s.
All14 fail before CLI invocation in a synthetic wheel fixture, not production PTT.
Independent diagnosis confirms builder and fixture were byte-identical to HEAD.
Commit22c1c5e added required wake_playback entrypoint without updating this fixture.
Focused RED:1 failed in0.42s at builder334. Fixture-only temporary hypothesis adding
the missing module accepted the bundle. Root added the matching9-line fixture
pattern already used by test_reachy_a05_bundle; production builder/assertions unchanged.
54 passing CLI/builder tests establish GREEN. Full initial output:
ptt-broad-regression-initial.md. The final whole selection also passes as above.

## Preservation and authority
All138 initial dirty files freshly verified byte-identical.154 current dirty paths
are exactly138 prior +9 Python +7 plan/spec files. All9 Python files were clean or
nonexistent at start. HEAD f779ee813929fdcf142d4adc681d2704c83f3a09 and empty index
unchanged. No installs, network/listeners, real database/credentials/Keychain/provider/
hardware access, staging, commits or publication. Synthetic SQLCipher at head only.

## Final frozen hashes
```
128078696d69205857ba0adee639af07074676fc152c74a023879d3c34bc7805  apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
1481562a4e601aec33e08069f84d46014ca38031ecacbfb122c012e59b29aef0  apps/core/src/tuntun_core/adapters/reachy/production_ptt.py
7d0c30123d7f3e105a2f66cf383a1a6f17ac7749661841e35ab0a1416e0c44e7  apps/core/src/tuntun_core/bootstrap/live_voice.py
0ffd0caeb1e100a8d96f557e15087da0b4c86bbda2f8fc2cffa8c5c579a2cf24  apps/core/src/tuntun_core/bootstrap/installed_live_cloud.py
f2df1991b30731b78ffe2288db32534c916552c8024fbbc134b4380ad4d6688c  tests/unit/poc/test_installed_live_cloud_production.py
a9239e4d62eb43125c406d1c0af31bd0af353840e66ecfb2baa04e125b3177de  tests/integration/test_managed_reachy_ptt_cleanup.py
2fec21c84022be14e4a1008904bd0bd06befa02a2ab8388060127a30c8998fd2  tests/unit/poc/test_installed_live_cloud_admission.py
2a380446f1dadfb69a3efa7887f51ef6b634a35b9fc620b44ff46bf86ffdb760  tests/integration/test_installed_guest_context_lifecycle.py
7dd6dc12bd7ad85f805d5c8c47c2c9ff8511173a49eb69717b96c2bdaf62c0e5  tests/unit/poc/test_reachy_a05_cli.py
```

Final independent integrated review Approved, no Critical/Important/Minor findings;
see ptt-first-play-final-integration-review.md. All9 frozen hashes unchanged after
final broad run. Separate task reviews accepted:
activation v1, cleanup v2, guest context v2. The full installed PTT rehearsal remains
an explicit next task; no fabricated readiness or full Phase1 completion.
