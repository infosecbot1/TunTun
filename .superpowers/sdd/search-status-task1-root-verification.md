# Search Status Task 1A — independent root verification

2026-09-22. Baseline independent runtime checks passed; final review returned
one Important and one Minor finding, with bounded fixes in progress.
This is not production Search Status, home or full Phase 1 acceptance.

Review `search-status-task1-capture-final-review.md` SHA
`78aa6bbfe68a5fe952e52463a81faeac644a5e61615e123aa2bd848e3e3d7951`
was fully root-read in 31021a. Root verified and accepted I1 (exact fixed
synthetic authority/source context) and M1 (enum class identity), and released
only helper/codec/suite/report/diff changes to the original author with the
Python/SQL lane. Oracle and original capture record remain immutable. The results
below are the pre-fix baseline, not verification of an amended candidate.
Task 1A acceptance and Task 1B release require amended test evidence and same
reviewer rereview. Root remains source-only during author runtime ownership.

The author returned the runtime lane with report
`search-status-task1-capture-report.md` SHA
`0ae53a0c7188bac651fc7f09e26304ef6d355a448896e3468fd310709c61abe9`,
fully root-read in `255b18`. Review package SHA is
`1df668463bca6f5294eb8afbbe58ac7ce1dbee1abb113ee9ba4beb4393a7d703`.
The agent-reported final 72-case run is terminal `26940 -> e4cd27`; final
focused run is terminal `86670 -> fbb2f5`. Neither should be polled again.

Root ran the complete required regression independently:

```text
.venv/bin/python -m pytest tests/integration/actions/test_search_canonical_compatibility.py tests/security/test_action_proposal_crypto.py tests/security/test_action_provenance.py tests/integration/actions/test_action_repository.py -q -m "not live_cloud and not reachy_hardware"
```

Root session `8361` started in `a1dd07` and completed in `f803b6`, exit 0:
**72 passed, 1 skipped, 1 warning in 11.98s**. The skipped node is the explicit
pre-extension capture, not a missing acceptance test. The warning is the disclosed
installed LangChain pending `allowed_objects` default change.
This session is TERMINAL; root has no live runtime handle.

Root also ran Ruff check and Ruff format --check on all three new Python files
(`4f0f18`): All checks passed; 3 files already formatted. Fresh hashes matched:

| Artifact | SHA-256 |
|---|---|
| helper | d97fb2e86d1b04273447ad085d58982438ba3531b9a2b8f01a295346f3488077 |
| codec | 4ebf1290fab30f234fc1bc75089a6af3bfb077eba705589ba7bcf5fa2240646d |
| suite | 8d490fbb9f73c0958e4ede39a0c4c8e66f2aa538b430c93de9cbbb89df28cca9 |
| immutable oracle | 750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e |

The tests exercised immutable SHA-pinned loading and real old-envelope/provenance
reopen; consumed-grant authenticated reopen; idempotent restage; actual prepared
redisplay and executed receipt replay with unchanged persistent writes and two
total provider invocations; real claim absence and stray-claim denial. Negative
tests cover approval, receipt, grant HMAC, provenance, intent, revocation, expiry
and closed transport/codec behavior. Historical encoder guard and synthetic UoW
observation tests passed: future attributes cannot be silently stripped, and a
rollback restores rows but cannot erase an observed provider invocation.

The capture-time producer identities differ from final test helper formatting,
digest pin and bounded hardening changes; the immutable oracle was not regenerated.
See `search-status-task1-root-capture.md` for original producer and runner identity.
The real services use explicitly synthetic storage/current authorities/provider
effects. These tests are not installed database, real passkey issuance, physical
provider, production policy-engine, network or robot acceptance.

The independent source-only reviewer is
`/root/search_status_legacy_capture/task1a_final_review`; it must supply both
spec-compliance and task-quality verdicts. No separate duplicate review was
dispatched. Task 1B remains prepared, not released, until this review closes.
All Git and external-system holds remain; full Phase 1 goal remains active.
