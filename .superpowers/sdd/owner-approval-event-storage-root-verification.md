# Transactional event storage — fresh root verification

Exact three-file storage increment is independently reviewed Approved (full report
1b8c22), and its prescribed real SQL gate passes both author and fresh root runs.
Root read all990packet lines, filling the combined-output truncation with3c9c2f,
and the complete final author reportc246bb. No source finding in this storage-only
boundary; actual semantic transitions/replay hooks remain separate unfinished work.

## Root command evidence

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_event_storage.py tests/integration/storage/test_owner_approval_evidence_producers.py -q --tb=short
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py apps/core/src/tuntun_core/services/actions/approval_evidence_port.py tests/integration/storage/test_owner_approval_event_storage.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py apps/core/src/tuntun_core/services/actions/approval_evidence_port.py tests/integration/storage/test_owner_approval_event_storage.py
.venv/bin/mypy --strict --cache-dir /private/tmp/tuntun-approval-event-storage-root-mypy apps/core/src/tuntun_core/adapters/sqlcipher/approval_evidence.py apps/core/src/tuntun_core/services/actions/approval_evidence_port.py
git diff --check
```

- SQL75043->c4d07b exit0:158passed,1inherited LangGraph allowed_objects warning,
  269.97s. Original handle was retained through every poll, never restarted.
- Ruff050609/formatbbbff3 exit0, all3files; strict76893->ee2436 exit0,2sources.
  Existing unused LocalAuthentication mypy-section note remains.
- Whitespaceabc195 exit0. HEAD23fd67 remainsf779ee813929fdcf142d4adc681d2704c83f3a09;
  indexfab153 remains empty. No Git mutation/install/live-system action.
- Exact3hashes9a61e7 match author850bff/reviewed frozen packet:
  repositoryd49645da..., port5717a2a1..., test50055acc....
- Author fullgate47602->9eb659 was158passed566.91s with the same warning; genuine
  callable RED and31focused GREEN are recorded in its main-read report.

The additional C2 compatibility gate root68599->786a18 passed469cases45.74s on
the reviewed v1 history bytes. Subsequent independent C2 review found missing
consistency checks; that pure module/test correction is in progress. Shared
evidence domain7e37c810 and all three storage paths stay immutable. Do not claim
the old469 run verifies changed C2 bytes. Final current-byte compatibility and
accepted-manifest handoff remain pending that correction's freeze/gate.

All root storage gate handles are terminal. Actual writer integration, SQL
selector/current-owner reader, approval GET, installed readiness and fullPhase1
are not proved by this component. No placeholder storage methods remain.
