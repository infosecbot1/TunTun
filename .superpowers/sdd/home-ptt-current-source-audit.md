# Current first-home PTT source audit — 2026-09-25

SOURCE ONLY. Only this report was written. No Python, project imports, collection,
tests, statics, native SQL, Git, installed-state, Keychain, provider, network,
hardware or VPN actions occurred. Paths below are relative to
`Project_TunTun/.worktrees/live-cloud-production-composition`.

## Decision

Keep the shortest milestone: one supervised adult guest turn through
`tuntunctl talk --mode live-cloud --transport ssh --activation ptt --turns 1`.
The historical integrated rehearsal is accepted, but its current native fixture
is **not cleared for execution**. There is concrete later composition drift and
unqualified setup lifetime. Repair/qualify that fixture before attempting a fresh
current-composition rehearsal; do not run it merely to produce an expected RED.
No demonstrated new production defect or need for a new transport was established
by this audit. Current event149 + revocation19 + three controls =171 is separate
evidence and supplies no PTT readiness result.

## Exact lineage and source-proven drift

`installed-ptt-rehearsal-checkpoint.md` records the original Sept20 integrated
acceptance. The later `installed-ptt-timer-root-acceptance.md` records Sept23
Guest/PTT timer isolation and root334; it explicitly retains all real-system
gates. Its `installed-ptt-timer-final.sha256` pins:

- `bootstrap/container.py`: historical `84e9b11c…` → current `820dd628…`.
- `bootstrap/installed_live_cloud_production.py`: still `16c3f487…`.
- `tests/integration/test_installed_guest_ptt_offline.py`: still `3cdccb5e…`.
- `tests/integration/test_installed_guest_ptt_timer_isolation.py`: still `97a759a0…`.

Thus the current runner and rehearsal are byte-identical to the timer checkpoint,
but their shared production builder is not. The original Sept20 manifest also
has older `live_voice.py` and physical-boundary fixture bytes; it cannot pin the
current complete graph.

Concrete mismatch: `apps/core/src/tuntun_core/bootstrap/container.py:2781` obtains
`ApplicationPaths.create()`, then at 2790 derives
`ReleaseLayout.for_home(owner_home())`. Root, data and database must match or it
raises `production_owner_lockout_layout_mismatch`, before acquiring the Core
lease. It constructs a real `ClosedEnrollmentAuthority` with
`execution_provenance="installed_intact"` at 2797.

The current rehearsal creates `tmp_path / "installed-tuntun"` at
`tests/integration/test_installed_guest_ptt_offline.py:146`. Its
`installed_test_production_openai_runtime_identity` helper
(`packages/testing/src/tuntun_testing/openai_runtime_identity.py:175–221`)
redirects `ApplicationPaths.create` and Keychain providers, but does not redirect
`owner_home` or construct the matching `ReleaseLayout`. The latter derives
`<account-home>/Library/Application Support/Tuntun`
(`deploy/lifecycle.py:291`, `:1662`). No PTT fixture patch bridges these paths.
This is a stale **test composition**, not proof that a genuine installed layout
fails. Preserve the production equality and installed provenance checks.

## Native fixture lifetime: why a one-line path patch is insufficient

The fixture denies socket/subprocess effects before setup and uses private
synthetic resources/keys and real canonical package bytes. Those boundaries are
valuable and should remain. Its older resource lifetime nevertheless differs
from the currently qualified owned fixtures:

1. `test_installed_guest_ptt_offline.py:537` calls Alembic upgrade before the
   fixture's final `try/yield/finally`. `apps/core/migrations/env.py:65` creates its
   own engine/connection when no connection is supplied. The PTT fixture installs
   no pre-migration native/partial-SQLAlchemy allocation observer.
2. Setup at 541–559 and `_seed_installed_scope` in
   `tests/integration/test_installed_live_cloud_context_sql.py:25` use direct
   `engine.connect()/begin()`; activation then opens a separate installed access
   in its own `asyncio.run`. Access observation at 270 records only a successfully
   returned access. A partially allocated factory/access is not captured there.
3. Consent observations (357), timer seeds/snapshots (837/984) and final ledger
   readback (1300) open more direct connections. Timer seeding introduces another
   temporary factory/loop. These must all be included in a future custody map;
   repairing only the principal turn is insufficient.
4. The fixture finalizer at 636 only disposes recorded engines. The main
   rehearsal at 1092 observes genuine shutdown before loop exit and has useful
   failure-only cleanup, but its final fallback cancels/gathers tasks before
   `asyncio.run` ends. It does not establish same-owner native release for every
   partial allocation or retained cleanup failure. Existing timer persistent
   cleanup tests depend on this same setup fixture.

`tests/fixtures/owner_lockout_custody.py:32` is the current reference pattern:
allocation observation begins before migration/open, originals/native guards and
partial wrappers are retained, release is verified, and unresolved ownership is
retained. Its single-factory rule at 85 is explicit. It is **not** a drop-in PTT
fixture: PTT intentionally has separate gate/activation/managed access lifetimes.
Do not silently create extra owners, reuse a closed factory, or suppress a
production installed-scope check to make it fit.

The smallest useful engineering slice is a source-reviewed PTT harness lifetime
proposal covering matching private account layout, genuine installed-access
construction, every setup/readback allocation, owning tasks/loops, partial build,
and finalization. Keep the actual Guest/PTT builder, leased timer guard, SQL
consent/activation, SDK/adapters, budget/receipts and real Core/Edge protocol.
Adapt fixture ownership first; make a production repair only if qualified
current evidence identifies a defect. This report releases no source/runtime.

## Source-qualified offline selectors

These selectors avoid the legacy installed native fixture in their inspected
bodies. They are proposed controls for ROOT, **not fresh pass claims**, and do
not replace the full rehearsal:

```text
tests/integration/test_offline_reachy_ptt_boundary.py::test_offline_pipe_retains_eof_after_draining_queued_bytes
tests/integration/test_offline_reachy_ptt_boundary.py::test_real_core_edge_protocol_crosses_offline_physical_boundary
tests/integration/test_offline_reachy_ptt_boundary.py::test_caller_cancellation_closes_all_offline_boundary_owners
tests/unit/poc/test_installed_live_cloud_composer_state.py::test_composer_is_one_shot_and_rechecks_resources_at_each_boundary
tests/unit/poc/test_installed_live_cloud_composer_state.py::test_resource_withdrawal_blocks_next_boundary_and_terminalizes_composer
tests/unit/poc/test_installed_live_cloud_production.py::test_dependency_builder_defers_installed_access_until_managed_start
tests/unit/poc/test_installed_live_cloud_production.py::test_installed_access_build_closes_partial_storage_on_late_failure
tests/unit/poc/test_installed_live_cloud_production.py::test_failed_managed_start_closes_lazily_opened_installed_access
tests/unit/poc/test_installed_live_cloud_production.py::test_installed_ptt_composer_uses_closed_profile_without_placeholder_player
```

The boundary fixture substitutes SSH process/media/input and retains a real
`ReachyPttSession`, `SshPttBridge`, framing, receipt/ACK and joined Edge task
(`tests/fixtures/offline_reachy_ptt.py:259`). It is fake-provider protocol evidence.
The selected production unit cases replace SQL/installed access before calls;
they do not test native cleanup. The composer cases use local stub ports.

Hold all selectors using `installed_offline_ptt`, including the four
`test_installed_guest_ptt_completes_one_turn_with_real_sql_authorities[...]`
parameters, startup-timeout/EOF cases and the entire timer-isolation module.
After harness qualification, begin with the existing `[empty]` complete turn,
then preserve all four histories, both cleanup regressions and the timer guard's
original conflict/fault/cancellation/retention oracles. Do not convert these to
expected failures, skip setup, fabricate success or widen deadlines. Do not
blindly rerun the historical334 command; it contains other legacy native fixtures.

## Real-system gates and scope

The direct CLI still reaches `_InstalledProviderFreeRuntime.start:639`,
`ProductionContainer.build_guest_ptt:2724`, the all-household pending-timer guard,
actual guest disclosure/admission and shared PTT safety authority. The timer
profile intentionally has no timer player/runtime. A scheduled/announcing timer,
including a future one, remains an explicit admission conflict; never mutate
installed timers just to admit PTT. The audit finds no reason to require all owner
read ports, owner HTTP, face matching, wake/spoken Stop or household trials first.

Actual installed keys/database/runtime identity/activation and reviewed current
package resources are still unassessed. The test fixes time to Sept20; it cannot
attest today's currentness. Repository FX expires **2026-09-26 00:00 UTC (08:00
Singapore)**; prices expire 2026-11-20 00:00 UTC. Installed copies are unknown.
Preserve resource expiration; a fresh reviewed FX record is needed for use beyond
its expiry, not an extended test clock or bypass.

The owner reports Reachy on the home LAN; VPN remains their action. The pending
fresh read-only installed/Reachy request belongs to ROOT and has no answer in
this audit. It grants no credential access, cloud call, installation, recording,
commissioning write or attended turn by implication. Later attended authority
must cover actual current ACTIVE deployment/capability/native runtime/bundle,
microphone/speaker, selected antenna or accepted conditional terminal controls,
physical/control Stop/cancel and complete cleanup. Spoken Stop is separate.
No reliable home-play or Phase1 ETA follows from this source audit.

## Current byte pins

Read with `shasum -a 256`; no project code was executed. These are current-source
identities, not a runtime acceptance manifest.

```text
820dd62834bb628d76ebec809a959cc70f97622a7a79c9ab26e0cfcf302d0752  apps/core/src/tuntun_core/bootstrap/container.py
16c3f487830e53847588dbe22369cd21335d7724f2b841ee91bfee579097eb4c  apps/core/src/tuntun_core/bootstrap/installed_live_cloud_production.py
7c1bd1ca6f88a2bcc0c6da87151b2e2466d6b7f6694fead56d0ed7a0e3849426  apps/core/src/tuntun_core/bootstrap/live_voice.py
ba51c715a81ef9621dddc784ede954ea3d577b634844d2a127d43993de315af1  apps/core/src/tuntun_core/cli/commands/talk.py
d53af3a2a6130804e4008e093052cd7bc25e9feda5c1a26ea49657d529380bb6  apps/core/src/tuntun_core/adapters/sqlcipher/connection.py
6a0fb07c17dc1297c222b8e721dae92d2bb173c622d546642bab6e29bc6e8963  apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
6906bff57a94dd0056c68586894bc78fcc96c833c5df37eba530770fc7a803e5  apps/core/src/tuntun_core/deploy/owner_lockout_scope.py
3cdccb5e8ab851c8a92b08af1f12390ac3d8f2994a1e73a66eefa04bc1a85ee0  tests/integration/test_installed_guest_ptt_offline.py
97a759a0efb31500761145254d2749c6c61dde025f018c209ab032e527845cf3  tests/integration/test_installed_guest_ptt_timer_isolation.py
3079bbc2cabf02a2e321294894f382958e3a30d77db41488d1c6a2eb7079de58  tests/fixtures/offline_reachy_ptt.py
b8d8285b175846c2d1e53c8bcf793adfa6a1437b33ec262163ea3c735bab5b45  tests/integration/test_offline_reachy_ptt_boundary.py
8dc96e54d1034b5d78699cebaa13b3d1f3e1ff6a98aa3b29adba1fbf2671424e  tests/unit/poc/test_installed_live_cloud_composer_state.py
4f1729f1cd7e70382a26c24405d4b3eeb3476c9a57ed1db0925670af22a6e939  tests/unit/poc/test_installed_live_cloud_production.py
329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97  tests/fixtures/owner_lockout_custody.py
b176be55f1b771d8af7fe10de2a8ab0362dc98125db148b47989c3f0e8c6ce1f  packages/testing/src/tuntun_testing/openai_runtime_identity.py
96c9223051009c5b5052deb1a10f4990728549093a954d5007abe98b2c61fdbd  config/providers/fx/bootstrap-safety-factor-2026-08-27.yaml
3440cd4bef19ee101d02ac248c0a8988a1854071db7abbd961d85b3be4989e2b  config/providers/prices/openai-2026-08-27.yaml
```
