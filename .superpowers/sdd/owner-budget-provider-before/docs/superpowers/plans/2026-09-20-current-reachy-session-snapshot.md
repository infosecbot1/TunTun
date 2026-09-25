# Current Reachy Session Snapshot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give the approved active-face coordinator an immutable, channel-owned authenticated-session observation that cannot revive after readiness withdrawal, without disrupting final Stop during drain.

**Architecture:** Reuse the channel's existing frozen current-session record as an identity-based capability. Capture and revalidate it under the existing lock; mint a new object when the same session is republished after readiness withdrawal. Keep the signed-exchange generation and all existing exchange behavior unchanged.

**Tech Stack:** Python 3.12, asyncio, frozen dataclasses, existing pytest/pytest-asyncio and Ruff/mypy from `.venv`.

## Global Constraints

- Work only in the existing `feat/live-cloud-production-composition` linked worktree.
- No staging, commits, reset, clean, installs, network, activation, deployment, real database, secrets, Keychain, model assets, provider, camera, or hardware access.
- Preserve every existing dirty change, including the pre-existing changes in `tests/integration/reachy/test_production_composition.py`.
- This is a process-internal Core authority API, not a public contract, route, wire field, camera header, or recognition activation.
- Snapshot authority is exact identity with the channel-owned current object and current ready/not-draining state. It is not a lease or a caller-supplied generation.
- Existing signed-exchange generation semantics are unchanged, including successful completion of an in-flight `reachy.stop_all.v1` after drain begins.
- Production face recognition remains `blocked_owner_acceptance`; no identity result is action authorization.

## Accepted-design reconciliation

This is the authenticated-session prerequisite of accepted identity Task4 in `2026-08-27-tuntun-phase1-identity-memory-execution.md:3333`, not a new product design. The channel/source investigation is `.superpowers/sdd/active-session-snapshot-design.md`. The alternative separate token/epoch would duplicate mutable authority state. Object identity reuses the existing owner and meets the requirement without a physical protocol choice. The camera wire/header/challenge and model backend contracts remain separate unfinished work.

## Task 1: Channel-owned current-session snapshot

**Files:**
- Modify: `apps/core/src/tuntun_core/adapters/reachy/current_session.py`
- Modify: `tests/integration/reachy/test_production_composition.py`, only the channel-focused tests near lines673–868 and immediately adjacent new cases.
- Report: `.superpowers/sdd/current-session-snapshot-report.md`

**Interfaces:**
- Consumes: existing `publish(device_id, session)`, synchronous readiness withdrawal, drain, clear, publication-generation open and authority withdrawal.
- Produces: `CurrentReachySessionSnapshot(device_id: UUID, session: object)`, a frozen slotted `eq=False` dataclass; `async snapshot() -> CurrentReachySessionSnapshot`; `async revalidate(snapshot: CurrentReachySessionSnapshot) -> CurrentReachySessionSnapshot`.
- `snapshot()` rejects unavailable state with `RuntimeError("reachy_authenticated_session_unavailable")`.
- `revalidate()` rejects non-exact types with `TypeError("current Reachy session snapshot required")`; current-state or identity mismatch raises the same unavailable RuntimeError; success returns the original object.

- [x] **Step 1: Write and run failing identity-authority tests before production edits.**

Add the test below using existing channel safety helpers/import style. It must fail on missing snapshot API, not a fixture error:

```python
@pytest.mark.asyncio
async def test_current_session_snapshot_withdrawal_is_irreversible_across_same_object_republish():
    safety = CoreDisconnectSafetyFacade(active_turn_id=lambda: None, cancel_turn=_no_active_turn)
    channel = CurrentReachySessionChannel(safety=safety)
    session = _StopAllSession([])
    await channel.publish(DEVICE_ID, session)
    before = await channel.snapshot()
    assert before.device_id == DEVICE_ID
    assert before.session is session
    assert await channel.revalidate(before) is before
    channel.withdraw_readiness()
    with pytest.raises(RuntimeError, match="reachy_authenticated_session_unavailable"):
        await channel.snapshot()
    with pytest.raises(RuntimeError, match="reachy_authenticated_session_unavailable"):
        await channel.revalidate(before)
    await channel.publish(DEVICE_ID, session)
    after = await channel.snapshot()
    assert after is not before
    with pytest.raises(RuntimeError, match="reachy_authenticated_session_unavailable"):
        await channel.revalidate(before)
    assert await channel.revalidate(after) is after
    await channel.publish(DEVICE_ID, session)
    assert await channel.snapshot() is after
```

Also add real-channel assertions for all required transitions: unavailable before first publication; frozen field mutation; exact type rejection; structurally identical fabricated snapshot rejection; snapshot from a second channel with identical device/session rejection; matching clear; clearing then republishing the same object; publication-generation reopen with same object; authority withdrawal then reopening; different-session replacement; drain blocks capture/revalidation. Extend both existing drain/final-stop tests with snapshot checks while retaining their existing final-stop success assertions. Extend existing withdrawal/replacement tests with snapshot checks while retaining in-flight exchange rejection assertions. Wrong-device/session publication/clear must not invalidate the valid snapshot. No production test hooks or wall-clock sleeps.

Run: `.venv/bin/python -m pytest tests/integration/reachy/test_production_composition.py -k 'current_session or current_authenticated_session' -q --tb=short`.
Expected RED: failures caused by missing snapshot API/type. Record the exact output in the report.

- [x] **Step 2: Implement the minimal current-object capability.**

Replace the private `_CurrentAuthenticatedSession` dataclass and `_current` annotation with:

```python
@dataclass(frozen=True, slots=True, eq=False)
class CurrentReachySessionSnapshot:
    """Process-local observation; authority requires channel revalidation."""

    device_id: UUID
    session: object
```

In `publish`, keep existing type/error checks. In the matching-existing branch, replace `_current` with a new `CurrentReachySessionSnapshot(device_id=device_id, session=session)` only when `_readiness_withdrawn` is true, then restore readiness exactly as before. Initial publication constructs the same new dataclass. Do not change `_generation`, drain, clear, shutdown, or exchange behavior.

Add these methods beside `current_session()` and export the public internal type through `__all__`:

```python
async def snapshot(self) -> CurrentReachySessionSnapshot:
    async with self._lock:
        current = self._current
        if current is None or self._readiness_withdrawn or self._draining:
            raise RuntimeError("reachy_authenticated_session_unavailable")
        return current

async def revalidate(
    self,
    snapshot: CurrentReachySessionSnapshot,
) -> CurrentReachySessionSnapshot:
    if type(snapshot) is not CurrentReachySessionSnapshot:
        raise TypeError("current Reachy session snapshot required")
    async with self._lock:
        if self._current is not snapshot or self._readiness_withdrawn or self._draining:
            raise RuntimeError("reachy_authenticated_session_unavailable")
        return snapshot
```

- [x] **Step 3: Verify focused and adjacent behavior and static checks.**

Run the focused RED command again; expect all selected tests pass. Then run the complete production-composition file and the WSS lifecycle / foundation contract / guest disclosure contract suites once:

```sh
.venv/bin/python -m pytest tests/integration/reachy/test_production_composition.py tests/integration/reachy/test_wss_lifecycle.py tests/contract/reachy/test_foundation_reachy_port.py tests/contract/reachy/test_guest_disclosure_transport.py -q --tb=short
.venv/bin/python -m ruff check apps/core/src/tuntun_core/adapters/reachy/current_session.py tests/integration/reachy/test_production_composition.py
.venv/bin/python -m ruff format --check apps/core/src/tuntun_core/adapters/reachy/current_session.py tests/integration/reachy/test_production_composition.py
.venv/bin/python -m mypy --strict apps/core/src/tuntun_core/adapters/reachy/current_session.py
.venv/bin/python -m compileall -q apps/core/src/tuntun_core/adapters/reachy/current_session.py tests/integration/reachy/test_production_composition.py
git diff --check
```

Expected: exit0. Report all warnings without suppressing them. Existing focused baseline is6 passed/20 deselected, with LangChainPendingDeprecationWarning and pytest fixture AssertRewriteWarning; they are not new snapshot evidence.

- [x] **Step 4: Self-review and report without staging or committing.**

Report RED/GREEN commands/output, files changed, requirement coverage, exact hashes and any concern. Pre-task copies are `/private/tmp/tuntun-session-snapshot-before.YfqEha/{current_session.py,test_production_composition.py}`; do not overwrite them. The main agent will generate a task-only diff, request a fresh independent spec/quality review and run final verification.

- [x] **Step 5: Independent review, root verification and checkpoint.**

Accept only after both review verdicts are clean, root verification matches final source, and unrelated dirty changes and empty index are preserved. Record this prerequisite as complete, not full active-face integration or whole-goal completion.
