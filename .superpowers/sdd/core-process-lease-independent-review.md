# Acquired core process lease — independent task review

Status: final independent source review and worker-verification evidence sign-off
complete. ROOT's fresh verification/acceptance is separate. This reviewer ran no tests, imports, Python,
linters, native lease operations or other runtime and changed no source/test file.
The requesting-code-review skill/template guided this bounded review.

## Scope and evidence

Read the complete 671-line adopted plan (`3f57db56…`) and ROOT preflight, exact
two-path task diff and current production lease block/full focused test module.
Independently compared current files to the saved task beforeimages, not HEAD or
the large dirty branch diff. Production changes are limited to necessary imports,
private lease records/registry and the lease block; subsequent lifecycle code is
unchanged in that comparison. All three ROOT baseline test bodies are unchanged;
the test delta consists of imports and supplementary cases.

Read-only SHA256 checks at this source checkpoint:

```text
60876c1737c1edf352ef1069a46f30af935277467aa0bb0954e55426892e8dfb  before/apps/core/src/tuntun_core/bootstrap/lifecycle.py
29676dd4f1194ec1780caeabd08b24e82f78c5a417076b0a6d64c7d943a3e5e6  before/tests/integration/budget/test_core_process_lease_identity.py
90d6056f0dc81b211fadad3b019da38eddfc10e9268851a3bb5dee6e8f811eb7  apps/core/src/tuntun_core/bootstrap/lifecycle.py
0c78e4b32fcab2a92c051a65270564ddbbf35876b0c269322170b6cc8d60ed3c  tests/integration/budget/test_core_process_lease_identity.py
```

The `before/` prefixes above denote the exact files beneath
`.superpowers/sdd/core-process-lease-before/`.

Refreshed the production read after the initial `f1584ee9…` freeze: only the
reported wrapping/newlines and explanatory `noqa: SIM105` changed; the test hash
is unchanged. Keeping the diagnostic try/except avoids constructing a suppression
context after uncertain native close. The source verdict remains unchanged.
Line references below identify the initial source read; formatting only shifts
nearby lines without changing those blocks.

## Strengths

- Acquisition allocates the original, registration and strong custody before
  `os.open`, records the returned descriptor directly, and makes held authority
  contingent on successful nonblocking flock plus original metadata validation
  (`bootstrap/lifecycle.py:89–131`). An unopened failure owns no descriptor;
  a failed acquisition close retains the unreturned original and preserves its
  primary error (`:132–156`).
- Exact object registration and PID checks precede both reads and release
  (`:158–164`, `:185–214`). Copies/direct constructions cannot unlock or close
  the genuine descriptor. Successful release is idempotent only for its original,
  so a later acquisition is unaffected (`test_core_process_lease_identity.py:71–98`).
- Held validation checks full file/parent metadata and invalidation is sticky.
  Release separately checks dev/inode/type, allowing safe close of the original
  after path or permission drift without opening/unlinking a replacement
  (`lifecycle.py:166–205`, `:215–228`; four drift cases at test `:101–136`).
- Unlock/close uncertainty records an explicit failed stage and keeps strong
  custody; subsequent calls cannot retry native release. Known successful close
  clears a saved failure traceback before dropping strong custody, avoiding a
  weak-registry value retaining its own key (`lifecycle.py:229–244`). Tests cover
  both release failure stages, failed acquisition close and normal/invalidated
  garbage collection (`test_core_process_lease_identity.py:181–305`).
- Fault tests inject before the native call and explicitly clean only the exact
  descriptor whose state the test knows. They do not reset production quarantine
  or manufacture successful release. The approved GC variant restores mode 0600
  and proves held authority remains denied; the separate four drift cases still
  release before restoration.

## Issues

### Critical

None found in the reviewed two-path snapshot.

### Important

None found in the reviewed two-path snapshot.

### Minor

None recorded. The scoped formatting correction and final hash refresh were
reviewed without restarting or broadening the task review.

## Verification evidence

Read the complete initial `core-process-lease-implementation-terminal.json`:
worker focused16 passed (`d059e9`), exact compatibility9 passed (`cbbc99`), and
strict one-path mypy passed (`4aece5`). Sessions 33600, 86775 and 51833 are terminal.
The initial Ruff SIM105 (`299115`) and formatting (`74c0dc`) failures are preserved
in that raw record, not claimed green. The subsequent source correction was read
as described above. Final post-correction raw results show combined focused16 +
compatibility9 **25 passed** (`50e595`), Ruff exact2 passed (`a1ae12`), format exact2
passed (`fd8373`), and strict one-file mypy with no incremental cache passed
(`978e6c`). Both additional sessions, 72943 and 44802, are terminal exit-zero;
all five worker sessions are now terminal. Read the completed implementation
handback returning all runtime ownership to ROOT, with no live or queued worker
jobs. The final hash-manifest check passed for both reviewed files, both exact
beforeimages, final task diff and raw terminal evidence. Final source hashes match
the refreshed freeze above; source scope and baseline preservation are unchanged.
Every recorded process is bounded to 180 seconds with at most ten seconds for
killed-child settlement. These are worker executions, not reviewer executions.
The non-failing
LangChain deprecation, pytest fixture-rewrite warning and unused
`LocalAuthentication` mypy configuration note do not establish new task defects.

## Assessment

**Spec Compliant: Yes. Quality: Approved.** The implementation
matches exact acquired-instance custody and the supported-API boundary, preserves
the three genuine baseline assertions, and keeps lifecycle call signatures and
surrounding behavior unchanged. The final raw worker gates match the reviewed
source; this review does not claim reviewer execution or replace ROOT's separate
fresh verification/acceptance.

This is not merge/commit authorization. Same-inode descriptor ABA, out-of-band
flock unlock, arbitrary private-state mutation, factory/database qualification,
durable process epochs, restart takeover, quiescence and deletion completion are
not established by this task. Callers still own the real worker/native shutdown
barrier before release; this class does not attest that barrier.
