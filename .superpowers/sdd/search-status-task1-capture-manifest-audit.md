# Search Status Task 1A — pre-runtime capture manifest audit

2026-09-22. Read-only source audit only. No Python/application import, test,
SQL, network, browser, install, Git write, or capture was performed. This is not
Task 1A acceptance and does not authorize runtime.

## Disposition

**No omitted production evidence-path dependency was found.** The selected
packaged policy asset is genuinely read by `ActionRegistry.default()` and is
correctly present in the mapping. The audit initially found an overbroad manifest
description; during the audit the author narrowed it to a "production-local import
closure" and explicitly excluded pytest-runner internals. That wording correction
is sound. Root accepted F1 and recorded the external producer/runner identities,
exact command/output, installed runtime versions, 114-input before/after checks,
and immutable artifact identity in
`.superpowers/sdd/search-status-task1-root-capture.md`.

The latest source also now genuinely reopens each frozen consumed grant with
`LocalAuthenticationService.require_consumed_context_in_uow`, asserts exact
binding/assurance/time and no write, and tests both pending and consumed grant-HMAC
tampering through the real service. An earlier audit checkpoint lacked that direct
reopen; concurrent source movement resolved it before this report was frozen.

## Findings

### F1 — resolved in current source: the mapping is an evidence dependency manifest, not the exact pytest-process import closure

At the first audit checkpoint,
`tests/fixtures/search_canonical_compatibility_codec.py` called the mapping an
"exact concrete transitive manifest" whose package initializers were included.
That was too broad:

- importing `tests.fixtures.search_canonical_compatibility` executes the omitted
  `tests/__init__.py` and `tests/fixtures/__init__.py`;
- the prescribed pytest command loads `tests/conftest.py`, which registers
  `tests.identity_support` and directly imports SQLCipher engine/UoW modules;
- `tests.identity_support` in turn imports a broad production bootstrap surface.
  Its `importlib.import_module` calls are inside migration helpers and are not
  invoked by this selected test, but the module itself and its ordinary imports
  are still loaded by pytest.

These imports do not produce the oracle evidence: the compatibility harness uses
its own bounded in-memory ports. Pulling the entire repository-wide conftest/plugin
closure into `PRE_EXTENSION_SOURCE_SHA256` would obscure the security boundary and
create an unbounded inventory. The current codec took the preferred bounded
correction by limiting the claim to production-local imports and saying producer
hashes are external. The capture report must therefore record helper, codec, suite,
`tests/__init__.py`, `tests/fixtures/__init__.py`, `tests/conftest.py`, and
`tests/identity_support.py` identities separately. Root's capture record now does
so with the same identities independently observed by this audit.

For completeness, the alternatives considered were:

1. Selected: describe `PRE_EXTENSION_SOURCE_SHA256` precisely as the production
   evidence-path dependency set, and record the exact producer/runner identities
   separately: helper, codec, suite, `tests/__init__.py`,
   `tests/fixtures/__init__.py`, `tests/conftest.py`, and
   `tests/identity_support.py`. Do not claim this runner list is a production
   evidence dependency set.
2. If root explicitly revises the prescribed command, isolate collection from the
   repository root conftest (for example with a reviewed `--confcutdir` boundary),
   then separately prove which conftests/plugins loaded. This needs runtime
   verification by the capture owner and cannot be established by this audit.

Adding only `engine.py`/`unit_of_work.py` to the production manifest would not have
fixed the original claim; it would still have been an incomplete pytest bootstrap
closure.

### F2 — planned fields do not block historical decoding, but future encoding needs a fail-closed guard

The explicit `_HISTORICAL_SEARCH_FIELDS` tuple matches the current old
`SearchActionDraft`. After the planned fields are added with defaults
`scope="profile"`, `target_context_session_id=None`, and
`expected_context_revision=None`, strict decoding of the frozen old field set can
construct the new semantic profile model. The real canonical parser/serializer,
not this codec, remains the decisive old-byte compatibility fence. I found no
codec defect that blocks adding only those three fields.

There is a narrower latent weakness: `_declared_model_fields()` always returns the
historical tuple for `SearchActionDraft`, so a later caller of `encode_lossless()`
could pass a new conversation-session draft and silently lose all three new fields.
That would violate the codec's "lossless" name and the brief's no-omission rule,
although the currently designed post-edit reopen path does not encode new drafts.
Before accepting the post-capture helper, make the historical encoder reject any post-extension
search draft unless it is explicitly accepted as the legacy profile shape (or
reject all post-extension `SearchActionDraft` encoding). Keep historical decoding
on the old tuple. Add a focused assertion that a future session-shaped draft can
never be encoded as legacy profile evidence. Root accepted F2 and dispatched this
bounded codec/test correction to the author. It does not change the oracle bytes,
old source manifest, historical canonical preimages, or approved digest. This
audit does not claim the in-flight correction is complete; the independent final
Task 1A review owns that verification.

## Exact production/path assessment

- Real evidence boundaries in the latest source: packaged `ActionRegistry`,
  `ActionValidator`, binding and parameter verifiers, `ActionProposalService`
  public stage/reload, proposal crypto, provenance, prepared-display crypto,
  `MutationCoordinator`, `LocalAuthenticationService` grant load/HMAC/currentness,
  `ActionMutationCoordinator` durable acceptance, accepted approval history,
  receipt authentication, and local claim-absence/stray-claim rejection.
- Deliberately synthetic boundaries: repositories/UoW storage, current profile and
  owner authority, source-evidence lookup, audit sink/mappers, physical provider,
  search mapper, and the allow-decision producer. `ActionPolicyRequestFactory` and
  executor decision-shape/version/expiry/assurance enforcement are real, but
  `_AllowPolicy` is not the production `PolicyEngine`; reports must not claim a
  real policy-engine decision.
- `apps/core/src/tuntun_core/_policy_assets/default.yaml` is required and listed.
  `ActionRegistry.default()` reads it first. The repository
  `config/policies/default.yaml` fallback is not consumed while that packaged
  asset exists, and the manifest gate rejects a missing packaged asset first.
- The experimental action is present in both the packaged policy registry and
  `PHASE1_ACTION_PROVIDER_ACTIONS`; no unregistered-route defect was demonstrated.
- No dynamic import exists in the helper, codec, or integration module. No target
  file write or network/listener path exists. Capture reads the manifest sources
  and packaged policy, uses OS randomness for fresh crypto nonces, and prints the
  oracle. Normal loading reads only the fixed oracle. Pytest may write its normal
  cache, which the brief permits as runtime scratch.
- Root reported that all 114 paths currently listed in
  `PRE_EXTENSION_SOURCE_SHA256` match their expected hashes. This audit assessed
  completeness and boundary meaning rather than rerunning application imports.

## Source movement observed during audit

The capture author was actively completing source. This is movement, not itself a
finding:

| checkpoint | helper | codec | suite |
| --- | --- | --- | --- |
| initial read | `6a4cdf785f9f060a13251e9cf1d64112d8ea5888d8574edfc9d94f61ed6c2cce` | `54cf1d15c4072f52f68f9d45f6c6b7d425d25dced1b6599459263d0f2ccd10c9` | `fedf140e460302b7373d5b1b70f83bcb3ff21873ab5ad394f66aabbb3637251d` |
| intermediate read | `32ceadb16bd3a754bde6ba50dc00294334c8df3dea3822bedde5098f3df5db95` | `4be7fb3a9401bbac088dae109300fe73b7f088ccdd3707f65a88c06c562928ce` | `7bf1e817d2cb7c2b13420bab6977ed362f6a8d4a6dfa3d84e3141e36aaca3bcd` |
| final reviewed checkpoint | `2f11a38ba319c001869487fcec4c22ac11388f5cee6354de529967f185a57dd9` | `4be7fb3a9401bbac088dae109300fe73b7f088ccdd3707f65a88c06c562928ce` | `71f2d39a6a8b8cb9b2a17c07e848508cadd0db3e93f573ba59f180ac518afc8c` |
| post-capture movement observed while verifying this note | `2f11a38ba319c001869487fcec4c22ac11388f5cee6354de529967f185a57dd9` | `3302691c0d9fc4b151c74c84d56ab07288d901477f2ae1a2f0863af3e4536cc5` | `71f2d39a6a8b8cb9b2a17c07e848508cadd0db3e93f573ba59f180ac518afc8c` |
| later in-flight author formatting/correction, not reviewed here | `584d40531512d319eb857b37b28be3a00b2f07fca7ec142a724d66c120de8ea9` | `bfe88c73b677cf5e86e9d0b79a69aca7c656f17da89d48b6bc1b70f30354ef87` | `71f2d39a6a8b8cb9b2a17c07e848508cadd0db3e93f573ba59f180ac518afc8c` |

The final reviewed checkpoint added explicit consumed-grant reopen accounting and
tamper coverage. After this audit note was first written, the codec comment was
narrowed and `APPROVED_ORACLE_SHA256` was pinned. The oracle had also been
materialized with SHA-256
`750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e`.
That runtime/materialization occurred outside this delegated source-only lane.
Root's authoritative capture record reports exit zero, **1 passed**, 95,192 exact
final-newline bytes, unchanged source/producer identities before and after, and a
terminal capture process. This audit does not duplicate or independently accept
that runtime result. The comment/digest-pin delta resolves F1's wording; F2 was
accepted and dispatched but remains subject to independent final review.

## Principal inspected-file hashes at the accepted capture checkpoint

| path | SHA-256 |
| --- | --- |
| `.superpowers/sdd/search-status-task1-capture-brief.md` | `413634085690571f11be9302d0c012eeef798de07c27098af16f711885561b45` |
| `.superpowers/sdd/search-status-task1-root-capture.md` | `6392adfdbf36b996955eca55a223cdd3fa68cd9ebf31d25cdc0bbcbeb51675bf` |
| `.superpowers/sdd/search-status-task1-serializer-blueprint.md` | `53d53dfae37ec7311a68326380b3ea667e3baf7c16a8e8b2b250ae3ebf17663a` |
| `tests/fixtures/search_canonical_compatibility.py` | `2f11a38ba319c001869487fcec4c22ac11388f5cee6354de529967f185a57dd9` |
| `tests/fixtures/search_canonical_compatibility_codec.py` | `4be7fb3a9401bbac088dae109300fe73b7f088ccdd3707f65a88c06c562928ce` |
| `tests/integration/actions/test_search_canonical_compatibility.py` | `71f2d39a6a8b8cb9b2a17c07e848508cadd0db3e93f573ba59f180ac518afc8c` |
| `tests/fixtures/synthetic/search-action-v1-legacy-evidence.json` | `750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e` |
| `tests/__init__.py` | `e28b56aad05d4400a12ace8e926ca8bcf1dfa586bd4e51088c026ecdb0be93cb` |
| `tests/fixtures/__init__.py` | `9335a16264475b112d777a5225e730ec4aae0a84f1d52b397f0dc3fa18a375ee` |
| `tests/conftest.py` | `edf94c447b18dd43ea45e9c646fc14eef727309dcaad5732f37fd92141bf3be2` |
| `tests/identity_support.py` | `1c03fb08c3b540fa34c7fc8d7131601ef63a310a552fabc9b162f304fbf29053` |
| `packages/contracts/src/tuntun_contracts/actions.py` | `192ef0e8cb1a60eda69aab00903c8ba38eee62bf16ad25b706a54f88f39f1e1f` |
| `packages/contracts/src/tuntun_contracts/base.py` | `312f687974cf11f13fd0cd2e7a225a300fb37b2207141961f5a4e21f8efeba1b` |
| `packages/contracts/src/tuntun_contracts/commitments.py` | `812bc39bffbad7a0a18cad04fb5b3de29ccc9c93f2025ac05af9fff2ee7f19e6` |
| `apps/core/src/tuntun_core/_policy_assets/default.yaml` | `34936a4c00f0a67624dcfdf8f0c496f60b052b9596f548d6b65c844b19103207` |
| `apps/core/src/tuntun_core/services/policy/action_registry.py` | `fedb0d7b63e070df80f7c54c54459949f0a62f5a854acad93c69f5bf6e804d14` |
| `apps/core/src/tuntun_core/services/actions/proposals.py` | `8dcc5079e2b53fa053ca3bf905bce77e8aa885aa16e9c6ffff682118a77a9f8c` |
| `apps/core/src/tuntun_core/services/actions/validator.py` | `d22941b17b80649ddc0d73ec5c627e4daca76e66c7e602f516ce20b464c1969c` |
| `apps/core/src/tuntun_core/services/actions/executor.py` | `5bab7a72fe5b39bde9bc06e5b630cfad8757780fe7fe89ebfe81f75a5cd7c36b` |
| `apps/core/src/tuntun_core/services/actions/approval_history.py` | `1e131023159abe6c30dd9287b161418b24b1b41632ad88b9f14ecfddaf9c1475` |
| `apps/core/src/tuntun_core/services/auth/local.py` | `3824d724b6e515b90769018d41d580faf015903f54c5d9f88adb9f7bf10bac04` |
| `apps/core/src/tuntun_core/api/mutations.py` | `d9d9d4dbb9aefd7a2232d372b3a783c9e2f4c35dc1acdfba406fd8044f596144` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/engine.py` | `57b8e37817621e6234162b7bc99c49fc56a4530b08dfd1f7b2b62a50458b1f46` |
| `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py` | `3fce834e8c7bc59244868482c0dac1d6ace38a5fa512dd1db02d7b5cc0e72f2b` |
