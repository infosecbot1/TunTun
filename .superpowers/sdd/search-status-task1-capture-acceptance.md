# Search Status Task 1A — source/offline acceptance

2026-09-22. ACCEPTED for the bounded genuine pre-extension evidence fixture.
This does not complete Task 1, Search Status, installed/home readiness or Phase 1.

## Evidence and review

The root captured actual old-source canonical bytes and authenticated/encrypted
proposal, provenance, prepared mutation, grant, approval and receipt records.
Four cases cover profile no-web, profile controlled-with-consent, experimental
evidence only and an unaffected timer control. This is synthetic fixture evidence,
not a claim about any real installed historical data. Original capture procedure,
producer/runner identities and source hashes are preserved in
search-status-task1-root-capture.md SHA6392adfdbf36b996955eca55a223cdd3fa68cd9ebf31d25cdc0bbcbeb51675bf.

Immutable oracle tests/fixtures/synthetic/search-action-v1-legacy-evidence.json
is 95,192 bytes; SHA256
750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e.
It has not been regenerated, resealed or rewritten.

Root fully read the first source review78aa6bbf in31021a and verified its
Important exact synthetic context issue and Minor enum identity issue. Original
author reproduced both in RED before bounded correction. Same-reviewer rereview
df53bf242b5678f5684fd8590903c000c3c02ebecaf64ba8723f0cb9efc61a10,
fully root-read8f62a8, passes specification and quality C0/I0/M0 for corrections;
initial review and rereview together close Task1A's task-scoped review.

Reviewed author report6b58e343096070fd4068dddf1601d78083d6ca4fff18fd3396b007d10df3f040
and five-file difff473035a5d83d2243cf5d449e7841081292f3794e00a92d389e3e1a3e05211c7
are the rereview inputs. Root read the complete amended reporta78838 plus
correction998115. Author then added only the completed rereview reference:
final report709ee387b6c760ef7c531cdb4eae37efc44469899a02fa3db253dfeb4b52fa7c,
final diff142c165d8d8a1deab0fa354761853a71cd2312468b721b57757caa54e9c516f2.
Root read the addition8b7c22 and proved that removing exactly that stanza gives
the reviewed report6b58e343 (279999). Source/oracle hashes stayed identical.
These final handoff artifacts are frozen; this report-only addition needs no
duplicate source review or runtime repetition.
Author RED60972→af06e2 is terminal expected exit1 (2failed/6passed/1skip/1warning).
Author focused14744→09bfaf is terminal exit0 (8passed/1skip/1warning).
Author full69389→7f7299 is terminal exit0 (73passed/1skip/1warning).
Do not poll these or historical handles again.

## Independent final root verification

Exact command:

```text
.venv/bin/python -m pytest tests/integration/actions/test_search_canonical_compatibility.py tests/security/test_action_proposal_crypto.py tests/security/test_action_provenance.py tests/integration/actions/test_action_repository.py -q -m "not live_cloud and not reachy_hardware"
```

Root18138→dfa08b TERMINAL exit0:73passed,1skipped,1warning in12.18s.
The skip is explicit capture opt-in; the warning is the known installed LangGraph
LangChainPendingDeprecationWarning about allowed_objects defaults, not suppressed.
Root Ruff check and format --check on all3 Python files998115 pass/3formatted.

Final hashes verified before and after runtime b8a86d/f27afb:

- helper53d564577b76834db16a9925cf638e5d60a7404b8ea6f76095402922ce857995
- codec61f6330ddcec5f374f4eb31579582863ff99ded3f23bc123c66cca57851996e7
- suiteb60d386023e9a407f415d5ff602656bffbaa82c531099e1996f1be06bdb30d4a
- oracle750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e

All114 old production source hashes still match2393cb; old actions192ef0e8.
HEADf779ee813929fdcf142d4adc681d2704c83f3a09 and empty index unchanged8f62a8/f27afb.
Root owns idle Python/SQL and Node at acceptance; no live root handle.

## Scope and handoff

The fixture exercises real crypto/provenance/reload/restage, real prepared display
and executed durable replay, explicit real consumed-grant reopening, real receipt
and approval authenticity, real absent claim lookup/stray denial, negative
expiry/revocation/intent/tampering and strict codec shape. Synthetic boundaries
are exact-context constrained, and rollback cannot erase provider-call observation.
The known real-vs-fake limits in the capture report remain part of acceptance.

Task1B may now be separately released: helpers/codec/oracle read-only, accepted
suite may gain post-extension assertions without removing existing boundaries.
Beforecopy of accepted suite is in search-status-task1-before. All Git/external,
browser/commissioning and major AuditGateB holds remain. Full Phase1 ACTIVE.
