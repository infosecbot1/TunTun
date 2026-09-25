# Search Status Task 1A capture report

Date: 2026-09-22

Status: complete for the bounded pre-extension capture. This report does not grant
Task 1B production-edit authority and does not establish the future serializer as
correct.

## Frozen result

- Oracle: `tests/fixtures/synthetic/search-action-v1-legacy-evidence.json`
- Exact size: 95,192 bytes, including the final newline.
- SHA-256: `750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e`
- Approved digest is pinned in
  `tests/fixtures/search_canonical_compatibility_codec.py`; normal loading rejects
  a missing, symlinked, noncanonical, or digest-mismatched oracle.
- The capture producer is explicitly classified as a synthetic test fixture. It
  makes no claim that an installed historical search mapper existed.
- Root's lossless capture record is
  `.superpowers/sdd/search-status-task1-root-capture.md`, SHA-256
  `6392adfdbf36b996955eca55a223cdd3fa68cd9ebf31d25cdc0bbcbeb51675bf`.
- Root's independently inspected manifest audit is
  `.superpowers/sdd/search-status-task1-capture-manifest-audit.md`, SHA-256
  `023684fd93a1098ad5987b7d5f6c271e5d4734eb1fb8bf38de1a182d8d0da37f`.
- Root's independent pre-final-review verification is
  `.superpowers/sdd/search-status-task1-root-verification.md`, SHA-256
  `320b613dc4688f2776dec76229902a609b0197531b068cc8cd2d9b4251e20e61`.

The four frozen cases are profile no-web, profile controlled with expected consent,
valid experimental evidence-only, and timer control. Normal verification reports
four real crypto opens, four real provenance checks, two explicit consumed-grant
reopens, two idempotent restages, two prepared redisplays, two executed receipt
replays, unchanged provider-dispatch count (2 before and after), unchanged
persistent-write counts, two real null-claim lookups, and two stray-claim denials.

## Producer identity and source gate

The source-only manifest in
`tests/fixtures/search_canonical_compatibility_codec.py` contains 114 exact inputs:
110 production-local Python files reached by the bounded AST import walk, including
executed package initializers, plus `.python-version`, the packaged default policy,
`pyproject.toml`, and `uv.lock`. It is the capture fixture/codec/test production
import closure, not a claim to enumerate third-party or pytest-runner internals.
All 114 hashes were checked before and after capture. In particular, the old
`packages/contracts/src/tuntun_contracts/actions.py` hash was
`192ef0e8cb1a60eda69aab00903c8ba38eee62bf16ad25b706a54f88f39f1e1f`.
Runtime and bootstrap identities are recorded in the root capture record.

Capture-time producer hashes were:

- `tests/fixtures/search_canonical_compatibility.py`:
  `2f11a38ba319c001869487fcec4c22ac11388f5cee6354de529967f185a57dd9`
- `tests/fixtures/search_canonical_compatibility_codec.py`:
  `4be7fb3a9401bbac088dae109300fe73b7f088ccdd3707f65a88c06c562928ce`
- `tests/integration/actions/test_search_canonical_compatibility.py`:
  `71f2d39a6a8b8cb9b2a17c07e848508cadd0db3e93f573ba59f180ac518afc8c`

Post-capture changes did not alter or reseal the oracle. They pinned its approved
digest, clarified manifest scope, made historical SearchActionDraft encoding reject
future or unchecked extra fields, kept provider-call observation outside synthetic
rollback, added focused coverage, and applied formatting/import cleanup. Final
source hashes are:

- helper: `53d564577b76834db16a9925cf638e5d60a7404b8ea6f76095402922ce857995`
- codec: `61f6330ddcec5f374f4eb31579582863ff99ded3f23bc123c66cca57851996e7`
- suite: `b60d386023e9a407f415d5ff602656bffbaa82c531099e1996f1be06bdb30d4a`

## Real and synthetic boundaries

Production services used directly are ActionProposalCrypto,
ActionProposalProvenance, ActionRegistry.default, ActionValidator,
ActionProposalService stage/reload, binding and parameter verifiers,
PreparedMutationDisplayCipher, MutationCoordinator, LocalAuthenticationService,
ActionExecutor, ActionMutationCoordinator, ApprovalEvidenceCommitments,
AcceptedActionApprovalHistory, receipt authentication/validation, and durable
acceptance. The real grant path verifies stored binding JSON, key ID and HMAC,
current subject generation/active state, passkey assurance, expiry and one-use
consumption. Executed verification separately reopens each consumed frozen grant;
durable replay itself is not misreported as doing that. Approval request/decision
records use their real commitments and locator semantics. Local durable acceptance
performs the real absent-claim lookup and rejects a stray claim.

Bounded test-only components are the mapper, deterministic provider effect, fixed
clock/IDs/keys, current synthetic profile and owner authority, exact source-evidence
set, allow policy decision, audit sinks, in-memory repositories, claims repository,
and the exact SQL-shaped storage surface needed by LocalAuthenticationService. The
owner authority pins household, subject, admin session, owner/profile/session
versions, access mode, time window and active owner generation. Source evidence
binds receipt, household, subject, actor, session, turn and origin rather than
trusting caller self-consistency.
The policy fake does not lower the real passkey assurance floor. The synthetic UoW
restores persistent rows and write counters on rollback while deliberately retaining
provider-dispatch observation so a second external call cannot be hidden.

Negative coverage includes unknown/duplicate/noncanonical JSON, unknown tags and
noncanonical base64, a same-name unrelated enum, missing approval decision,
tampered sealed decision, receipt, pending and consumed grant HMACs, provenance,
changed intent, revoked subject, expired prepared work, stray claims, every fixed
owner-context dimension, inactive/changed owner authority, a consistently altered
source attestation plus caller context, and unchecked future session-shaped search
fields. Enum encoding requires exact production class identity. The historical
SearchActionDraft decode inventory is pinned, while encode fails closed if the
current class or instance no longer has exactly that inventory.

The final source-only reviewer report is
`.superpowers/sdd/search-status-task1-capture-final-review.md`, SHA-256
`78aa6bbfe68a5fe952e52463a81faeac644a5e61615e123aa2bd848e3e3d7951`.
Its C0/I1/M1 findings were independently adjudicated by root. The exact-context
fake-boundary issue and exact enum-identity issue were reproduced before the fix:
2 failed, 6 passed, 1 capture skip, 1 known warning in 2.00s. Both are addressed by
the final hashes and tests above; the frozen oracle was neither changed nor resealed.
The bounded rereview is
`.superpowers/sdd/search-status-task1-capture-final-rereview.md`, SHA-256
`df53bf242b5678f5684fd8590903c000c3c02ebecaf64ba8723f0cb9efc61a10`.
It marks both findings resolved and passes specification and code quality with
C0/I0/M0; it ran no runtime and made no frozen-evidence change.

The review-finding RED used the same focused-module command shown below. It exited
nonzero as intended in session `60972`, terminal chunk `af06e2`, with exactly the
two targeted failures. The post-fix focused GREEN exited zero in session `14744`,
terminal chunk `09bfaf`. The final four-module regression exited zero in session
`69389`, terminal chunk `7f7299`.

## Commands and evidence

Capture, run by root after source-manifest approval:

```text
TUNTUN_CAPTURE_LEGACY_SEARCH=1 .venv/bin/python -m pytest tests/integration/actions/test_search_canonical_compatibility.py::test_capture_pre_extension_oracle -q -s -m "not live_cloud and not reachy_hardware"
```

Result: 1 passed, 1 known `LangChainPendingDeprecationWarning`, 2.03s. Root capture
session `31683` / terminal `338672` completed and is not live.

Final focused module:

```text
.venv/bin/python -m pytest tests/integration/actions/test_search_canonical_compatibility.py -q -m "not live_cloud and not reachy_hardware"
```

Result: 8 passed, 1 opt-in capture skipped, 1 known warning, 1.99s.

Required four-module regression:

```text
.venv/bin/python -m pytest tests/integration/actions/test_search_canonical_compatibility.py tests/security/test_action_proposal_crypto.py tests/security/test_action_provenance.py tests/integration/actions/test_action_repository.py -q -m "not live_cloud and not reachy_hardware"
```

Result: 73 passed, 1 opt-in capture skipped, 1 known warning, 11.83s.

Quality gates, with the root-approved codec split included:

```text
.venv/bin/python -m ruff check tests/fixtures/search_canonical_compatibility.py tests/fixtures/search_canonical_compatibility_codec.py tests/integration/actions/test_search_canonical_compatibility.py
.venv/bin/python -m ruff format --check tests/fixtures/search_canonical_compatibility.py tests/fixtures/search_canonical_compatibility_codec.py tests/integration/actions/test_search_canonical_compatibility.py
```

Results: `All checks passed!`; `3 files already formatted`.

The only warning in Python test runs comes from installed LangGraph importing
`JsonPlusSerializer` without an explicit future `allowed_objects` default. It is
unrelated to this fixture. Runtime versions were Python 3.12.14, Pydantic 2.13.5,
pydantic-core 2.46.5, cryptography 49.0.0, rfc8785 0.1.4, pytest 8.4.2,
pytest-asyncio 1.4.0, and SQLAlchemy 2.0.52.

All runtime sessions are terminal. The intentional review-finding RED exited
nonzero; capture, GREEN, final regression and static gates exited zero. There are no
live Python, SQL, terminal, browser, listener, device, credential, or database
handles. The Python/SQL lane is returned to root with this report.
