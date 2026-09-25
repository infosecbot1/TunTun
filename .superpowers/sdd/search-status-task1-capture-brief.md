# Search Status Task 1A — genuine pre-extension evidence capture

2026-09-22. Root test-only release. This is part of Task 1, not acceptance of
Search Status or a substitute for the full Phase 1 goal. Root selected canonical
compatibility approach A under the user's small-design delegation. Production
contract edits remain forbidden until this capture is frozen and independently
reopened. The previous user-status turn was NO PROGRESS; this release resumes the
next available safe engineering action.

## Ownership and boundaries

Work only in `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
HEAD remains `f779ee813929fdcf142d4adc681d2704c83f3a09`; existing dirty changes belong
to the user. Do not stage, commit, reset, merge, push, create worktrees or clean.

Create only:

- `tests/fixtures/search_canonical_compatibility.py`: cohesive test-only synthetic
  mapper, fixed inputs, lossless evidence codec, capture/load helpers and service
  composition. No installed data or real secrets.
- `tests/fixtures/search_canonical_compatibility_codec.py`: root-approved bounded
  support split after the initial helper reached 1,835 lines. Owns the exact source
  manifest/gate, historical field inventories, strict lossless codec, oracle
  path/approved digest/immutable loader and canonical transport JSON. The original
  helper retains composition, bounded ports, capture and real replay verification.
  This split changes no evidence or authority requirement. Include both helper
  producer hashes and this path in every Ruff check/format command below.
- `tests/integration/actions/test_search_canonical_compatibility.py`: capture node
  and real historical-reopening/replay assertions.
- `tests/fixtures/synthetic/search-action-v1-legacy-evidence.json`: immutable oracle,
  ROOT alone adds it with apply_patch from verified captured stdout after an
  absent-target check including symlinks. The implementer must not materialize or
  overwrite it. Report any collision to root.
- `.superpowers/sdd/search-status-task1-capture-report.md`: exact evidence and limits.
- `.superpowers/sdd/search-status-task1-capture-review.diff`: full new-file diff,
  materialized with apply_patch after obtaining diff text; not shell redirection.

You own the sole installed Python/SQL lane until explicitly returned to root. First
prepare the harness and exact capture manifest source-only, then send their paths
and hashes to root for the required manifest review before the first capture run. Use
the existing `.venv/bin/python` only; private synthetic temporary SQLCipher is
allowed if needed. No dependency sync/install, network, browser/listener, provider,
device/Reachy, SSH, VPN, native capture, installed DB, Keychain or credentials. All
other agents and root stay source-only during your runtime. Node remains idle.
Every source/artifact edit or copy uses apply_patch. Test runtime scratch DB/cache
effects are allowed; runtime helpers must not write the oracle/report/source.

Read the complete compatibility design and independent review before implementing:
`.superpowers/sdd/search-status-canonical-compat-design.md` and
`.superpowers/sdd/search-status-canonical-compat-independent-review.md`.
Root correction supersedes the review's proposed file-writing capture: emit JSON
to stdout, then use apply_patch. Do not read the entire twelve-task plan; Task 1's
future contract changes are not released here. The design's Task 6 consumer tests
are future gates, not part of this old-source capture.

## Exact result

Freeze evidence produced by the actual unextended code, not a reconstruction after
the new serializer. The old `packages/contracts/src/tuntun_contracts/actions.py`
must have SHA-256 `192ef0e8cb1a60eda69aab00903c8ba38eee62bf16ad25b706a54f88f39f1e1f`.
Record a manifest of every production source consumed by capture and verify those
hashes before and after capture. Include contracts/base, commitments, provenance,
proposal crypto/record crypto, validator/registry/policy, parameter/binding,
proposal service, mutation coordinator, prepared-display crypto, durable execution
acceptance, claim/grant/receipt authenticators and concrete repository modules
actually used. Trace your imports/calls and expand that exact manifest, not a
guessed claim that actions.py alone identifies the producer.

Cases are profile no-web, profile controlled with valid expected consent, valid
historical experimental evidence-only, and an unaffected timer control. Fixed
synthetic UUIDs/time/keys make all preimages inspectable; fresh real encryption
nonces are fine and must be frozen in the output. Clearly label synthetic keys.
Experimental is never registered in production or passed through an unregistered
production action route; construct its valid contract/evidence directly if its
registry rejection prevents staging.

Each oracle entry preserves canonical draft and complete proposal bytes as base64,
all original encrypted envelope components/commitments, real provenance,
household/subject/session/turn context and exact row projection. Profile cases
also preserve the prepared mutation, encrypted display, parameter/intent preimages,
grant/claim/receipt and durable acceptance evidence needed for generic real replay.
The synthetic historical mapper is explicitly a fixture producer, not an assertion
that an installed search mapper previously existed.

## Real service boundaries

Use real `ActionProposalCrypto`, `ActionProposalProvenance`, `ActionValidator`,
`ActionBindingVerifier`, public `ActionProposalService.stage_in_uow` and
`reload_validated_in_uow`, and actual `api.mutations.MutationCoordinator`.
Use `services.actions.executor.ActionMutationCoordinator` and its actual durable
acceptance chain for executed replay. Compose the actual claim/grant/receipt
authenticators required by that path. Bounded fakes may implement storage, current
synthetic profile/owner authority and physical/provider effects, but must not
replace reopen, canonical validation, provenance verification, intent commitment
calculation or durable acceptance with canned success.

Root source check `a387bc`/`299399` clarifies the grant boundary: use the real
`LocalAuthenticationService` stored-grant reopening/HMAC and consumption checks,
including binding JSON, key ID, HMAC, subject generation and one-use/expiry. A
synthetic `AuthGrant` equality-only authority fake does not prove authenticated
grant evidence. Synthetic storage/current inputs remain allowed; do not copy the
service's verification algorithm. For local execution expose a bounded claims
repository whose real lookup returns None and add a stray-claim rejection case,
so the durable acceptance service actually executes its absence check.

Useful source references, not reusable proof fakes:

- `tests/security/test_action_proposal_crypto.py` and
  `tests/security/test_action_provenance.py`: current timer evidence factories.
- `tests/integration/actions/test_action_repository.py`: real proposal/claim service
  and synthetic SQL composition examples.
- `tests/unit/api/test_owner_mutation_coordinator.py`: interfaces only. Its canned
  mapper commitment and `_Proposals.reload_validated_in_uow` are NOT allowed in
  this compatibility harness.
- `apps/core/src/tuntun_core/api/mutations.py`: prepared redisplay at `_project_existing`
  and executed replay in `_execute_locked`.
- `apps/core/src/tuntun_core/services/actions/proposals.py`: real stage creates a
  candidate seal before `_same_retry`; persisted evidence must remain unchanged,
  but transient candidate encryption is expected.

Use exact lossless declared codecs for bytes/UUID/datetime/frozen contracts and
dataclasses. Never pickle, eval, dynamically import an oracle-provided class, omit
unknown fields, or silently coerce bad input. Loader reads only the committed
fixture path; normal tests never regenerate it. The frozen manifest is historical
evidence, not a requirement that future post-edit normal tests retain old source
hashes. Only the opt-in capture operation requires the old manifest to match.

## Test-first sequence and capture interface

- [ ] Add assertions for immutable loading, real crypto/provenance reopen, genuine
  idempotent restage, prepared redisplay and executed receipt replay. Missing
  fixture/import/setup is a scaffold error, not the behavioral RED of the future
  contract change. No production code is being written in this phase.
- [ ] Compose the synthetic old-source capture through the actual services.
  Independently reopen every generated envelope and attestation before emitting
  anything. Require the old model to lack the three new scope fields.
- [ ] Add opt-in node with the following public behavior (helper implementation is
  owned here; use an async test if the capture coroutine requires it):

```python
@pytest.mark.asyncio
async def test_capture_pre_extension_oracle():
    if os.environ.get("TUNTUN_CAPTURE_LEGACY_SEARCH") != "1":
        pytest.skip("explicit pre-extension capture only")
    assert not ORACLE_PATH.exists() and not ORACLE_PATH.is_symlink()
    require_pre_extension_sources()
    oracle = await capture_pre_extension_oracle()
    await verify_frozen_oracle(oracle)
    require_pre_extension_sources()
    print("BEGIN_TUNTUN_SYNTHETIC_LEGACY_ORACLE")
    print(json.dumps(oracle, ensure_ascii=True, sort_keys=True, indent=2))
    print("END_TUNTUN_SYNTHETIC_LEGACY_ORACLE")
```

Use existing pytest async configuration where appropriate. Capture command:

```text
TUNTUN_CAPTURE_LEGACY_SEARCH=1 .venv/bin/python -m pytest tests/integration/actions/test_search_canonical_compatibility.py::test_capture_pre_extension_oracle -q -s -m "not live_cloud and not reachy_hardware"
```

- [ ] Run only after the helper is complete and root has reviewed/released the
  exact source manifest. Preserve full stdout in tool output;
  use sufficient output tokens or print bounded lossless chunks if needed. Never
  hide truncation or fill in missing output. Confirm capture exit zero and old
  source hashes unchanged. If capture fails before emission, repair the test
  setup and report failure honestly; do not call it feature RED.
- [ ] Send root the full emitted JSON, its exact UTF-8/final-newline SHA-256, and
  the successful capture output reference. Root checks the absent target including
  symlinks and current source hashes, then materializes the exact emitted JSON
  with apply_patch and compares its file hash. After root confirms that artifact,
  pin the approved digest in the helper with apply_patch; record that loader-only
  change separately from the capture-producer identity. Never regenerate/reseal
  the fixture to make normal tests pass.
- [ ] Normal-run tests load the fixture, real-open old bytes, verify unchanged
  commitments/provenance/rows, restage and redisplay, then replay executed receipts
  with no second dispatch and unchanged persisted-write counts. Remove/tamper
  durable acceptance evidence and require rejection by the real service. Also
  prove expired/revoked unconsumed work remains denied and changed intent cannot
  reuse the original preparation. Test the loader's closed/lossless behavior.
- [ ] Run the full new integration module plus existing crypto/provenance and
  repository suites exactly once after focused iteration:

```text
.venv/bin/python -m pytest tests/integration/actions/test_search_canonical_compatibility.py tests/security/test_action_proposal_crypto.py tests/security/test_action_provenance.py tests/integration/actions/test_action_repository.py -q -m "not live_cloud and not reachy_hardware"
.venv/bin/python -m ruff check tests/fixtures/search_canonical_compatibility.py tests/integration/actions/test_search_canonical_compatibility.py
.venv/bin/python -m ruff format --check tests/fixtures/search_canonical_compatibility.py tests/integration/actions/test_search_canonical_compatibility.py
```

- [ ] Self-review and write report with exact changed paths, old source manifest,
  capture/oracle hashes, commands/outputs/counts/warnings and fake-boundary map.
  Report every live or terminal tool handle and explicitly return the runtime.
  If the helper grows beyond a cohesive bounded fixture or needs extra files,
  ask root for an exact filemap adjustment rather than bypassing real services.

Root independently checks the captured artifact and reopening tests, then requests
separate spec/quality review. Only after that gate does Task 1B receive production
edit authority. No passing baseline establishes the future serializer as correct.
