# Pure approval authentication regression inventory

Recommend this finite four-module core selection for any proposed decoding/resealing/scalar-validation optimization:

```text
tests/unit/actions/test_approval_evidence.py
tests/unit/actions/test_approval_history.py
tests/unit/api/test_owner_approval_history_snapshot.py
tests/unit/api/test_owner_approval_history_verifier.py
```

These contain 40 + 19 + 31 + 46 = **136 source test definitions**. Parameter matrices expand that count; no collected case total or runtime result is claimed. Select the four explicit files, not their directories or the full test tree. Source inspection finds no database fixture, engine construction, SQL connection, migration or native transaction in their execution paths. The API modules import the SQLCipher-named approval-history adapter, but exercise its pure tuple normalization, authenticated selection and verification functions with constructed data; they do not open a database.

## What this protects

- Evidence: all three genuine HMAC envelope roundtrips and deterministic resealing; authenticated malformed/noncanonical JSON including duplicate members and whitespace; key/purpose/payload/type rejection; exact scalar types and subclasses; frozen-model bypass revalidation; canonical UUID/time/generation/version wire grammar; missing signed members; private draft commitment coverage; memory linkage and decision shape. Particularly important are `test_open_rejects_authenticated_noncanonical_or_malformed_payload`, `test_every_kind_is_bound_to_its_own_purpose`, `test_exact_models_and_revalidation_not_frozen_object_trust`, both authenticated noncanonical generation/target-version tests and `test_new_signed_members_have_no_legacy_default`.
- Action history: actual semantic service with an inert `object()` UoW and scripted storage, genuine commitment service, exact staged binding checks, auth/nested-model revalidation, original grant/time replay semantics, request interval boundaries and fail-before-write behavior. Scripted storage is a unit boundary witness, not a substitute authentication/native success claim.
- Snapshot: closed nine-table tuple grammar, exact scalar/date/UUID types, rejection of subclasses/extra/missing fields, evidence payload bounds, independent inclusive 4096 capacities and overflow, duplicate identity rejection and preserved immutable metadata. This protects validation costs that must not be removed merely because upstream data appears trusted.
- Verifier: real signing/authentication over constructed scalar snapshots, immutable source/evidence comparison, request-event commitment binding, no successful subset after missing/orphan evidence, exact sorted support selection, unknown nested memory keys rejected after real outer authentication, and constant-time relationship/event digest comparison. Preserve `test_evidence_is_authenticated_before_payload_or_references_are_used`, `test_event_commitment_must_bind_the_exact_request_envelope`, `test_unknown_nested_memory_draft_key_is_rejected_after_real_outer_authentication` and `test_relationship_and_event_bindings_use_constant_time_digest_comparison` in any narrowed focus.

If a change touches shared decision/request construction or history writer semantics beyond the core decode path, append these two pure scripted-storage modules (26 more source definitions):

```text
tests/unit/memory/test_approval_history.py
tests/unit/memory/test_direct_approval_history.py
```

They protect guardian-versus-child/direct-actor rules, exact identity/scalar rejection, frozen bypass checks, original grant times, replay, request-time bounds and exact legacy-None behavior. No native fixtures are requested. The larger coordinator module is not necessary for the initial bounded authentication/normalization optimization scope and is not part of the verified selector recommendation.

## Actual fixture and plugin impact

Repository conftest discovery shows no conftest under tests/unit, actions, api or memory. The applicable `tests/conftest.py` explicitly registers `tests.identity_support`. Its only two fixtures, audited_database and audit_fixture, are ordinary requested fixtures, not autouse. Their SQLCipher creation bodies therefore do not run for this selection. A source search of both applicable conftest and identity_support finds no autouse declarations, usefixtures marks or pytest hooks injecting a native fixture. None of the six proposed modules requests those database fixtures, registers another plugin or dynamically requests a fixture.

The root conftest and identity plugin do import SQLAlchemy/Alembic/SQLCipher-related Python modules; “pure” here means no native database opening/transaction from these selected tests or implicit repository fixtures, not a dependency-free import environment. Async action-history tests use explicit asyncio marks and need the existing pytest-asyncio plugin; the verifier's monkeypatch parameter is pytest's ordinary in-memory monkeypatch fixture. Repository pytest addopts are only strict markers/config. Uninspected externally autoloaded plugins are not certified by this source inventory; avoid silently treating arbitrary environment/plugin injection as covered.

## Source pins and limits

| Module | SHA-256 |
| --- | --- |
| actions/evidence | `3ad6f1cbbbac718812a01bd4670dc2afa33d6c38bfe1cca44947f22f82626409` |
| actions/history | `c286c1bfc5a51a67841ad98827c8c1dba7b52e44e69cedbd779885b7a4c4be7f` |
| api/snapshot | `3d5cf0143532bd490099633d7a4b0d52ff746dd848d9f076ab167e0caad8757b` |
| api/verifier | `55bba23e295fa3ddb5c99234c2297e418c87228b10e50da80b7563f7b541648e` |
| memory/action-backed history | `1d42a15743d2a4f7f974d62be2ec56ad94e4653c90d15ffea41225e5394ec683` |
| memory/direct history | `25d04479e0361f203a7f33aacb062310cbc31406e4c698676f415eae8ead15d7` |

Source-only inventory: shell reads/searches, read-only JavaScript definition counts/hashes and this Markdown output. No Python/import/static/collection/pytest/native execution, Git write or source edit. This identifies regression coverage; it supplies neither passing-test evidence nor permission to weaken authentication/canonical checks, and proposes no production optimization.
