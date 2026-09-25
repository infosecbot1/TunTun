### Task 4: All production factories and integrated acceptance

**Files:** Modify apps/core/src/tuntun_core/bootstrap/container.py,
bootstrap/installed_live_cloud_production.py, adapters/openai/poc_voice.py;
extend tests/integration/identity/test_production_container_wiring.py,
tests/unit/poc/test_openai_poc_voice.py, tests/integration/test_installed_guest_ptt_offline.py
and tests/integration/api/test_guest_bootstrap.py only where required to prove
production identity and preserve explicit legacy-fixture omissions. Root docs/ledger/handoff.

- [ ] Write production composition RED for one shared nonNone tracker in both
  privacy-enabled and ordinary ProductionContainer. Assert actual detached-Qwen,
  coordinator, search reasoner and installed per-turn factory/runner identity.
- [ ] Construct tracker beside authority selection; pass explicit CoreContainer
  operations field/slot, Qwen builder, coordinator, search runner and installed
  factory dependency. Actual production never omits it. Legacy isolated fixtures
  can omit operations explicitly. Unknown/inactive turns reject before reserve;
  do not auto-admit Qwen or add cancellation owner. Test genuine admitted caller.
- [ ] Run root integrated new suites + five provider suites, native/session,
  SQLlivevoice/installedguest, OpenAI/installed factory, production container and
  controlled-search composition regressions. Persist unique JUnit; run Ruff/format
  on exact changedPython and strict mypy changedsources/full diffcheck. No task
  source changes during final gate. Resolve task and fresh final integrated review.
- [ ] Verify exact reviewed hashes/392baseline with scoped overlaps, close only
  accepted checkboxes, record remaining PTT/search/global/home/fullPhase1 work.
  Leave Git untouched and full goal active.
