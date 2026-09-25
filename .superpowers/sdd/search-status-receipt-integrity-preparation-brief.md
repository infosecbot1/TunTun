# Receipt persisted-integrity negatives — parallel source preparation

Prepare only a bounded new test module for an already-adopted C requirement.
This is source preparation, not a runtime release or production implementation.
Work in this existing worktree; preserve all unrelated dirty work.

Read completely:
- search-status-receipt-retry-preparation-report.md, its signing-amendment and
  root-adjudication in this directory;
- tests/integration/search/test_search_status_receipt_signing.py (frozen observed
  ab421f28a09176ea74dc05255a3139f87ac2ed202c55e8e7ea15df160176c584).
Inspect the actual native fixture/helpers and relevant source kernels as needed.
Use the TDD skill and testing-anti-patterns reference. Missing APIs/imports are
not behavioral RED. No test execution or success claims in this preparation.

## Exclusive edit scope

- NEW tests/integration/search/test_search_status_receipt_integrity.py only;
- NEW .superpowers/sdd/search-status-receipt-integrity-preparation-report.md;
- new same-prefix manifest/delta artifacts if useful.

The test path was verified absent at dispatch. Mark it HELD; the main writer
must not import/collect it until explicit root handoff after your freeze.
No production, old tests/helpers, other report or ledger edits. apply_patch only
for authored files. No children. All Python/SQL/test/static/import/collect is
owned by /root/answer_path_implementation. No installs/downloads/sync/uv run,
network/browser/listeners/SSH/VPN/robot/native capture/installed DB/Keychain/
real credentials; no Git writes/new worktrees/cleanup/process discovery/kills.

## Exact bounded tests

Use the existing real _lifetime/_validated/_stores/_draft/_prepare/_record and
lost-native-exit helpers, actual SQLCipher, signed pricing/usage/settlement,
real ANSWERING owner and current/index source proof. Do not create fake permits,
transactions, outcome facts, finance, successful cleanup or service overrides.

For both receipt decisions, first establish a genuinely committed receipt with
lost delivery and authentic committed acknowledgement. Then inject exactly one
persisted-state fault through the real private SQL fixture. Cover:
1. Missing receipt runtime_settings row.
2. Structurally valid canonical receipt with only source-set HMAC changed.
3. Structurally valid canonical receipt with only result HMAC changed.
4. Missing exact route-index row.
5. Changed exact current revision (respect schema constraints).
6. Missing route source row, if its actual SQL constraints allow a precise fault;
   otherwise report the constraint and use a valid changed canonical route source.

The HMAC cases must retain exact IDs/counts/time/key identifiers and pass the
ordinary structural receipt parser before the actual committed store verifier
rejects. This distinguishes full recomputation from shape rejection. Deliberate
SQL corruption is fault injection only, never setup claiming genuine authority.

For every case, actual _resume_receipt rejects without INSERT/UPDATE/DELETE,
claim/bind/ack/new preparation/time recapture/provider/reasoner effects; the
post-fault source snapshot and authentic cursor remain unchanged. Check real
read original exit/rollback when the read is entered. Do not repair sources to
make assertions pass; keep real unresolved cleanup truth. Narrow forwarding
observers are permitted and must call the original producer.

Keep scope to these 12 cases. Main writer owns all remaining C shell/race,
coherent-finance, changed-draft, caller and integration matrices; do not duplicate
them. Pure source tests alone cannot prove current production identity/probe.

## Handoff

Read your full new source, check it against actual helper signatures/SQL schema,
and report exact case count, source hashes, limitations and intended exact pytest
command. Do not run formatting/statics. Stop editing and explicitly return the
new file to root after report. Root reads and transfers it to the sole runtime
writer, who executes and classifies real failures before any production fix.
