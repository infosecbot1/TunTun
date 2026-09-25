# Provider operation drain Task4 — production composition

Implemented shared tracker for every actual production AttemptRunner factory.
ProductionContainer.build constructs one tracker beside native authority selection,
including the default authority=None path. Exact CoreContainer authority validation,
Qwen runner, session coordinator, controlled-search reasoning runner and installed
voice factory/per-turn runner all receive the same object. Installed factory
rejects absent/mismatched coverage. Legacy isolated CoreContainer and voicefactory
fixtures may omit tracking; no production build omission or unknown auto-admission.

Source: container.py, installed_live_cloud_production.py, adapters/openai/poc_voice.py.
Tests: production_container_wiring.py, openai_poc_voice.py, installed_guest_ptt_offline.py,
and guest_bootstrap.py (explicit operations=None on the legacy isolated SearchCore).

## Evidence

Root23168 initial RED exit1: two native/non-native actual production build tests
found core.operations None before implementation. No source tracking existed.
Root11405 first GREEN attempt exit1: two fixture mistakes, not accepted evidence:
default startup-only Reachy receipt did not bind turn_id; native authority booted
closed. Corrected test to existing _ReachyTurnSafety and exact synthetic native
verified-reopen pattern; no production safety logic changed. Added final cleanup
of active coordinator and genuine core lease.

Root23099 terminal exit0:14 connected checks passed including both build variants
and real voice pipeline runner identity (connected-v2.xml).
Root37109 exit1:15 session passes,1 expected isolated legacy search fixture failure
AttributeError(_SearchCore.operations). Added explicit None to that fake core;
actual production remains required nonNone and is tested separately.

Extended actual production build test: native controlled-search factory receives
the exact tracker, real Qwen runner rejects unknown/wrong-household/retired turns
before preauthorization, and genuine manager admission allows entry to the first
preauthorization boundary with self-join protection. The preauthorization is a
synthetic stop gate; this does not claim a live Qwen invocation. Native authority
is synthetic; installed verified-owner reopening remains separate unfinished work.

Actual installed offline Guest PTT rehearsal completes with shared identity across
core/coordinator/installed factory. Existing voice factory test separately proves
the actual per-turn AttemptRunner and OutputPipeline retain that exact object.
All physical transport/HTTP/Keychain boundaries remain offline fixtures; original
installed builders, SQLCipher authorities and full session path remain real.

Root38520 terminal exit0:162 passed,1 inherited LangChainwarning,32.16s:

```sh
.venv/bin/pytest tests/integration/identity/test_production_container_wiring.py tests/integration/test_installed_guest_ptt_offline.py tests/integration/api/test_guest_bootstrap.py tests/unit/poc/test_openai_poc_voice.py tests/unit/poc/test_installed_live_cloud_production.py -q --tb=short --junitxml=.superpowers/sdd/provider-operation-drain-task-4-v1.xml
```

Formatting/import sorting during this preliminary covering run changed only layout;
root final gate must run after freeze. Initial Ruff found E501 in a new test and
I001 in container import placement; both corrected, no suppression. Final statics
pending. No source behavior changes are currently anticipated; independent review
and aggregate acceptance remain. No Git/live operations performed.

Root91730 terminal exit0: final Ruff all15 changed Python files passed; format
all15 already formatted; mypy --strict --follow-imports=silent seven changed
source files passed (existing unused LocalAuthentication config note); git diff
--check passed. All source/tests frozen for v1 review and final combined gate.

## Limits

This covers actual AttemptRunner bodies, including installed live STT invocation
inside live_voice_turn.py:305. Standalone direct STT, PTT quarantine/late transport,
search decide-to-answer parent ownership, routing work before attempts, and global
privacy budget scanning still require the next connected repair. FullPhase1/home
delivery is not proven. No benchmark or elapsed family/release trial was run.
