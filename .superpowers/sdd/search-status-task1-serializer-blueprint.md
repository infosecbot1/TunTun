# Task 1B: source-only serializer and schema blueprint

2026-09-22. This is a narrow implementation proposal, not implementation or passing-test evidence. Only this Markdown file was written. No Python process, imports, tests, schema generation, Node, SQL, Git writes, network, browser, listeners, stores or credentials were used.

Controlling compatibility design: `.superpowers/sdd/search-status-canonical-compat-design.md`, verified SHA-256 `53a0fa477756de1cfca01bb88e7a711cd31a0ba172327ddc599a1396c1073afb`. The frozen old-source oracle and root's separate Task 1B release remain prerequisites to editing contracts. Keep the same class, flat union, action names, schema version and canonical algorithm.

## Recommendation

Use a typed always-wrap model serializer plus a narrow public `__get_pydantic_json_schema__` hook. The hook passes a copied projection of this model's core schema to Pydantic, removing only this model's serialization override for JSON-schema generation, and adds the scope conditions. It preserves the normal fields, definitions, field constraints and extra-forbid closure in both modes. It never changes the installed runtime core schema.

There is no supported `model_serializer` argument meaning “keep the default model JSON schema while retaining an ordinary return annotation.” Installed `_generate_schema.py:2505–2528` infers the annotation unless a non-undefined explicit return type is supplied, then generates its schema. `json_schema.py:2130–2134` uses that schema in serialization mode. Thus `-> dict[str, Any]` broadens to an open dictionary; `-> Any` broadens further. Explicit `return_type=PydanticUndefined` still selects inference, and `return_type=None` means a null return schema. Omitting the annotation preserves default inference but violates this repository's strict mypy configuration unless suppressed. Do not use untyped-def suppression, erase `__annotations__`, lie with `-> SearchActionDraft`/`Self`, or duplicate the entire model in a TypedDict solely to defeat inference.

The public hook is supported by `pydantic/main.py:844–865`: it may call the supplied handler with an adjusted CoreSchema. Public `GetJsonSchemaHandler.mode` and `resolve_ref_schema` provide the needed JSON-schema operations. The narrow projection below follows the actual installed structure: `_generate_schema.py:891–893` applies model serialization to the `model` node, then wraps it in outer validators; `apply_model_validators` moves the reference onto those wrappers. Current SearchActionDraft/ActionDraftBase outer validators are all `function-after`. The inherited normalization `function-before` remains inside the model and is left untouched. Fail explicitly if this limited structure changes; do not recursively strip serializers throughout nested contract fields.

## Concrete source patch outline

Only `packages/contracts/src/tuntun_contracts/actions.py` changes for this serializer. Add these imports to the existing imports, letting the later authorized Ruff run order them:

```python
from pydantic import GetJsonSchemaHandler, SerializerFunctionWrapHandler, model_serializer
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import CoreSchema
```

`Any`, `Annotated`, `Field`, `Literal`, `UUID`, and `cast` are already imported. Add these three fields after `expected_profile_version`:

```python
scope: Literal["profile", "conversation_session"] = "profile"
target_context_session_id: UUID | None = None
expected_context_revision: Annotated[int, Field(ge=1)] | None = None
```

Add these methods to the existing SearchActionDraft class. Call `self._require_scope_shape()` as the **first statement** of the existing `exact_search_operation_shape` after-validator, retaining all its other checks unchanged.

```python
def _require_scope_shape(self) -> None:
    # Read actual values, including unchecked construction/copy/mutation paths.
    action: object = self.action_name
    scope: object = self.scope
    target: object = self.target_context_session_id
    revision: object = self.expected_context_revision
    if type(action) is not str or action not in (
        "search.profile_mode.change",
        "search.experimental.activate",
    ):
        raise ValueError("search scope requires an exact search action")
    if type(scope) is not str or scope not in ("profile", "conversation_session"):
        raise ValueError("search scope is invalid")
    if scope == "profile":
        if target is not None or revision is not None:
            raise ValueError("profile search scope cannot carry a session target")
        return
    if (
        action != "search.profile_mode.change"
        or type(target) is not UUID
        or type(revision) is not int
        or revision < 1
    ):
        raise ValueError("conversation search scope requires an exact target and revision")

@model_serializer(mode="wrap", when_used="always")
def serialize_scope_compatibly(
    self,
    handler: SerializerFunctionWrapHandler,
) -> dict[str, Any]:
    self._require_scope_shape()
    serialized = cast(dict[str, Any], handler(self))
    if self.scope == "profile":
        serialized.pop("scope", None)
        serialized.pop("target_context_session_id", None)
        serialized.pop("expected_context_revision", None)
    return serialized

@classmethod
def _scope_json_schema_source(cls, schema: CoreSchema) -> CoreSchema:
    if schema["type"] == "function-after":
        wrapper = schema.copy()
        wrapper["schema"] = cls._scope_json_schema_source(schema["schema"])
        return wrapper
    if schema["type"] == "model" and schema["cls"] is cls:
        model_schema = schema.copy()
        model_schema.pop("serialization", None)
        return model_schema
    raise TypeError("unexpected SearchActionDraft JSON-schema source")

@classmethod
def __get_pydantic_json_schema__(
    cls,
    core_schema: CoreSchema,
    handler: GetJsonSchemaHandler,
    /,
) -> JsonSchemaValue:
    schema = handler.resolve_ref_schema(handler(cls._scope_json_schema_source(core_schema)))
    profile: JsonSchemaValue = {
        "properties": {
            "scope": {"const": "profile"},
            "target_context_session_id": {"type": "null"},
            "expected_context_revision": {"type": "null"},
        },
    }
    if handler.mode == "serialization":
        profile = {
            "properties": {
                "scope": False,
                "target_context_session_id": False,
                "expected_context_revision": False,
            },
        }
    session: JsonSchemaValue = {
        "required": ["scope", "target_context_session_id", "expected_context_revision"],
        "properties": {
            "action_name": {"const": "search.profile_mode.change"},
            "scope": {"const": "conversation_session"},
            "target_context_session_id": {"type": "string", "format": "uuid"},
            "expected_context_revision": {"type": "integer", "minimum": 1},
        },
    }
    schema.setdefault("allOf", []).append({"oneOf": [profile, session]})
    return schema
```

The serializer preserves normal handler output for every pre-existing field, including nulls and nested commitments. The `cast` types the documented model handler's dictionary result; it does not change schema inference or runtime behavior. The public schema hook deliberately handles that inferred return schema. The projection copies every edited node along the outer-validator path and the model node; it keeps all other references intact without modifying them. No global schema generator, `ContractModel` configuration, `model_dump` override, `canonical_bytes`, union declaration or cryptographic service changes are proposed.

The guard has one job: prohibit invalid new-scope states before deletion or handler invocation. It does not claim to revalidate every old field on an unchecked dump. Missing attributes fail before serialization as well, although their exception message need not equal the explicit guard errors. Exact `type(revision) is int` excludes bool and int subclasses; exact UUID and string checks make unchecked values fail closed. Normal strict field validation still performs ordinary scalar validation. No session is inferred from a target field.

The schema keeps a closed top-level `properties` map from the actual model and uses conditional intersection with two mutually exclusive branches. In validation mode the profile branch permits omitted/default scope and omitted/null targets. In serialization mode it forbids the three keys in the profile branch because default full profile output omits them. Session always requires all three and the mode-change action. Boolean subschemas are standard JSON Schema 2020-12. Do not place `additionalProperties: false` inside the partial branch schemas: the complete closed property set belongs to the containing model schema.

These describe ordinary complete dumps. Display-only `include`/`exclude` dumps are not promised to validate as complete canonical wire objects. Do not use partial dumps to produce commitments. JSON Schema treats a JSON number such as `1.0` as an integer mathematically; it cannot represent Pydantic strict Python int identity or all lexical JSON ingress rules. Assert those with Pydantic tests separately; use `1.5` for the JSON Schema fractional rejection case. Existing resource equality and experimental time-window relations also remain enforced by existing model validation, not newly claimed as expressible by this scope schema.

## Concrete contract-test scaffolding

Extend `tests/contract/search/test_search_contracts.py`; it currently has no SearchActionDraft coverage. Do not add these helpers to the capture helper or couple its producer identity to this patch. Suggested local test imports are `ActionBinding`, `SearchActionDraft`, `ValidatedActionProposal`, `canonical_bytes`, `parse_contract_json`, `ContractParseError`, `TypeAdapter`, `PydanticSerializationError`, `JsonSchemaMode`, and `cast` in addition to existing imports. JSON Schema validation uses the already-locked `jsonschema` library and existing repository import convention:

```python
from jsonschema import Draft202012Validator  # type: ignore[import-untyped]
```

That existing dependency's import typing exception is unrelated to—and does not suppress typing for—the model serializer or schema hook. No new dependency/install is needed.

Use exact frozen IDs and the file's existing `commitment()` helper:

```python
def _search_draft(**updates: Any) -> SearchActionDraft:
    values: dict[str, Any] = {
        "proposal_id": UUID(int=701),
        "schema_version": "1.0",
        "action_name": "search.profile_mode.change",
        "resource_type": "search",
        "resource_id": UUID(int=702),
        "parameters_commitment": commitment(),
        "uncertainty_micros": 0,
        "expires_at": datetime(2026, 9, 22, 12, 5, tzinfo=UTC),
        "idempotency_key": UUID(int=703),
        "subject_id": UUID(int=702),
        "expected_profile_version": 1,
        "mode": "no_web",
    }
    values.update(updates)
    return SearchActionDraft(**values)

def _search_proposal(draft: SearchActionDraft) -> ValidatedActionProposal:
    return ValidatedActionProposal(
        draft=draft,
        binding=ActionBinding(
            household_id=UUID(int=710),
            proposal_id=draft.proposal_id,
            turn_id=UUID(int=711),
            idempotency_key=draft.idempotency_key,
            action_name=draft.action_name,
            resource_type=draft.resource_type,
            resource_id=draft.resource_id,
            parameter_commitment=draft.parameters_commitment,
            policy_version="phase1-v1",
            session_id=UUID(int=712),
            subject_id=draft.subject_id,
        ),
        resource_scope=f"search:{draft.subject_id}",
        required_assurance="passkey_verified",
    )

def _session_draft(**updates: Any) -> SearchActionDraft:
    values: dict[str, Any] = {
        "scope": "conversation_session",
        "target_context_session_id": UUID(int=720),
        "expected_context_revision": 1,
    }
    values.update(updates)
    return _search_draft(**values)

def _experimental_draft(**updates: Any) -> SearchActionDraft:
    issued = datetime(2026, 9, 22, 12, tzinfo=UTC)
    values: dict[str, Any] = {
        "action_name": "search.experimental.activate",
        "mode": None,
        "expected_web_consent_receipt_id": UUID(int=730),
        "provider_review_version": 1,
        "pricing_version": 1,
        "privacy_generation": 1,
        "feature_generation": 1,
        "activation_issued_at": issued,
        "activation_expires_at": issued + timedelta(minutes=30),
        "max_passes": 4,
        "max_sources": 20,
        "max_duration_seconds": 1800,
        "no_memory": True,
        "no_authenticated_sites": True,
        "no_files": True,
        "no_tools": True,
    }
    values.update(updates)
    return _search_draft(**values)
```

This new test scaffolding is synthetic. It is not a replacement historical oracle. Historical equality must additionally use the independently frozen raw draft/proposal bytes through its immutable loader.

## Schema tests that catch annotation broadening

The assertions below fail if either the model or a nested discriminated-union search branch becomes an unconstrained dictionary. Resolve the nested branch using the actual discriminator mapping; do not guess that Pydantic always names it `$defs.SearchActionDraft`.

```python
def _search_definition(schema: dict[str, Any]) -> dict[str, Any]:
    draft_schema = schema["properties"]["draft"]
    discriminator = draft_schema["discriminator"]
    assert discriminator["propertyName"] == "action_name"
    mapping = discriminator["mapping"]
    ref = mapping["search.profile_mode.change"]
    assert ref == mapping["search.experimental.activate"]
    assert ref.startswith("#/$defs/")
    assert {"$ref": ref} in draft_schema["oneOf"]
    return cast(dict[str, Any], schema["$defs"][ref.removeprefix("#/$defs/")])

@pytest.mark.parametrize("mode", ("validation", "serialization"))
def test_search_schema_remains_closed_in_both_modes(mode: JsonSchemaMode) -> None:
    standalone = SearchActionDraft.model_json_schema(mode=mode)
    envelope = ValidatedActionProposal.model_json_schema(mode=mode)
    for schema in (standalone, _search_definition(envelope)):
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False
        assert set(schema["properties"]) == set(SearchActionDraft.model_fields)
        required = {
            name for name, field in SearchActionDraft.model_fields.items() if field.is_required()
        }
        assert set(schema["required"]) == required
        properties = schema["properties"]
        assert properties["action_name"]["enum"] == [
            "search.profile_mode.change",
            "search.experimental.activate",
        ]
        assert properties["scope"]["enum"] == ["profile", "conversation_session"]
        assert properties["scope"]["default"] == "profile"
        assert properties["subject_id"]["format"] == "uuid"
        assert properties["expected_profile_version"]["minimum"] == 1
        assert {"type": "string", "format": "uuid"} in properties[
            "target_context_session_id"
        ]["anyOf"]
        assert {"type": "integer", "minimum": 1} in properties[
            "expected_context_revision"
        ]["anyOf"]
        assert properties["parameters_commitment"]["$ref"].startswith("#/$defs/")
        assert len(schema["allOf"][-1]["oneOf"]) == 2
    for schema in (standalone, envelope):
        Draft202012Validator.check_schema(schema)
```

Also assert validation/serialization generation in both call orders and repeat generation; a JSON-schema request must not mutate the runtime serializer:

```python
@pytest.mark.parametrize(
    "modes",
    (("validation", "serialization"), ("serialization", "validation")),
)
def test_search_schema_generation_preserves_runtime_serialization(
    modes: tuple[JsonSchemaMode, JsonSchemaMode],
) -> None:
    draft = _session_draft()
    proposal = _search_proposal(draft)
    draft_before = canonical_bytes(draft)
    proposal_before = canonical_bytes(proposal)
    for mode in modes + modes:
        SearchActionDraft.model_json_schema(mode=mode)
        ValidatedActionProposal.model_json_schema(mode=mode)
        assert canonical_bytes(draft) == draft_before
        assert canonical_bytes(proposal) == proposal_before
    bad = draft.model_copy(update={"scope": "profile"})
    with pytest.raises(PydanticSerializationError):
        canonical_bytes(bad)
```

This is a proposed expected exception, not an observed boundary. If the released run shows a different exception, inspect and pin that exact behavior without weakening rejection.

Add semantic schema validation tests over **both the complete standalone schema and complete proposal schema**, using `Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER).is_valid(payload)`. To test a nested candidate, take the valid full proposal JSON dictionary and replace only `payload["draft"]`; validate against the complete proposal schema so every `$ref` resolves. Run every case in both modes:

| Candidate based on otherwise valid output | Validation schema | Serialization schema |
| --- | --- | --- |
| Profile with all three keys absent | Accept | Accept |
| Profile with explicit `scope="profile"` and null targets | Accept | Reject |
| Profile with only explicit default scope | Accept | Reject |
| Profile with only null target or only null revision | Accept | Reject |
| Profile or omitted scope with nonnull target or revision | Reject | Reject |
| Complete valid session | Accept | Accept |
| Session missing each of the three keys individually | Reject | Reject |
| Session null target or null revision | Reject | Reject |
| Session target `"not-a-uuid"` | Reject with format checker | Reject with format checker |
| Session revision 0, -1, true, `"1"`, or 1.5 | Reject | Reject |
| Unknown scope/action; extra unknown field | Reject | Reject |
| Valid experimental with absent new keys | Accept | Accept |
| Experimental with explicit profile and null targets | Accept | Reject |
| Otherwise valid experimental plus complete session scope | Reject | Reject |

Use valid profile/experimental JSON from the local helpers, then apply dictionary changes. Keep their action-specific old fields valid so the row isolates scope dependencies. JSON schema need not newly encode every pre-existing after-validator. Add Pydantic truth-table tests for the same intended accepted inputs plus strict `1.0` revision rejection in both Python and JSON validation; JSON schema's acceptance of mathematically integral `1.0` must not become a mistaken expected rejection.

## Exact fallback and adversarial serialization proofs

Every adversarial test must use default serializer warning behavior (and separately `warnings=False`) rather than only `warnings="error"`: warnings promoted by a test can mask a production union fallback that returns bytes. A guard raising `PydanticSerializationUnexpectedValue` would explicitly invite fallback; use ordinary ValueError as proposed and prove the actual behavior. Do not catch any error and label the object rejected if serialization actually returned a mapping/string.

The essential nested test is concrete:

```python
@pytest.mark.parametrize("construction", ("construct", "copy", "mutate"))
@pytest.mark.parametrize("mode", ("python", "json"))
@pytest.mark.parametrize("warnings", (True, False))
@pytest.mark.parametrize(
    "updates",
    (
        {"scope": "profile", "target_context_session_id": UUID(int=720)},
        {"scope": "profile", "expected_context_revision": 1},
        {"scope": "unexpected"},
        {"scope": True},
        {"action_name": "unexpected"},
        {"action_name": "timer.create"},
        {"action_name": None},
    ),
)
def test_invalid_search_cannot_escape_through_nested_union(
    construction: str,
    mode: Literal["python", "json"],
    warnings: bool,
    updates: dict[str, Any],
) -> None:
    valid = _search_draft()
    if construction == "construct":
        values = {name: getattr(valid, name) for name in SearchActionDraft.model_fields}
        forged = SearchActionDraft.model_construct(**(values | updates))
    elif construction == "copy":
        forged = valid.model_copy(update=updates)
    else:
        forged = valid.model_copy()
        for name, value in updates.items():
            object.__setattr__(forged, name, value)
    # Construct a real valid wrapper first, then bypass validation only for the attack.
    unchecked = _search_proposal(valid).model_copy(update={"draft": forged})
    with pytest.raises(PydanticSerializationError):
        forged.model_dump(mode=mode, warnings=warnings)
    with pytest.raises(PydanticSerializationError):
        unchecked.model_dump(mode=mode, warnings=warnings)
    with pytest.raises(PydanticSerializationError):
        unchecked.model_dump_json(warnings=warnings)
    with pytest.raises(PydanticSerializationError):
        canonical_bytes(forged)
    with pytest.raises(PydanticSerializationError):
        canonical_bytes(unchecked)
```

The `timer.create` discriminator attack is deliberate: a different known union member must not accept the wrong SearchActionDraft instance through a lax fallback and silently drop the target fields. A returned result here is a failed compatibility gate, even if warnings were issued or later validation might catch some cases. Do not “fix” the test by setting warnings to error.

Extend that exact construction × Python/JSON × default/suppressed warnings matrix with valid session and experimental seeds. Session attacks: scope changed to profile while retaining both fields; missing/None target; target string/int; revisions None, 0, -1, True, "1", 1.0, 1.5; unknown scope; experimental action while retaining session fields. Experimental attacks: nonnull target or revision with profile scope, or full session fields. Include a string-enum scope/action and an int-subclass revision if testing exact-type rejection beyond common hostile JSON values. A deleted required attribute via `object.__delattr__` should also reject; record its actual boundary separately.

Add the flat union itself as a third target with `TypeAdapter(ActionProposalDraft).dump_python(forged, mode=mode, warnings=warnings)` and `.dump_json(forged, warnings=warnings)`. Keep the actual containing ValidatedActionProposal test even if direct union tests pass. Partial display exclusions of all three fields must still hit the guard first; add one standalone and nested dump excluding those fields to prove deletion cannot conceal a malformed object. No evidence producer uses those partial options.

Successful direct and nested profile/no-web, profile/controlled, experimental and session cases must cover Python dumps, JSON dumps, dump_json, canonical bytes, ordinary strict JSON parse, and canonical strict parse. For profile compare omitted defaults against explicit defaults and model construction from the same valid values; all canonical bytes must agree. Assert every old nullable field remains present in the full profile output. Session target/revision changes must each change both draft and proposal canonical bytes. The frozen old-source fixture separately proves historical byte equality; a new helper-generated dictionary is not that evidence.

For noncanonical profile input, start from the frozen old canonical mapping, insert explicit profile scope/null targets, encode with the existing canonical mapping function, and assert `parse_contract_json(..., require_canonical=True)` raises `ContractParseError` for both draft and proposal. The same semantic input without `require_canonical` must validate and dump back to the original frozen bytes.

## Runtime gates and bounded risks

1. **Nested serializer fallback is not proved by these source reads.** Installed Rust core implementation was not executed. All attacks above must reject under ordinary production dump options. If another union branch serializes a forged SearchActionDraft anyway, stop acceptance and return the exact counterexample to root. Do not silently expand to a generic proposal serializer, change union members, or weaken the design's rejection requirement.
2. **The hook's reference/cache behavior needs standalone and nested execution.** It preserves the outer reference and metadata on copied wrapper nodes. The public handler is the inner handler, so calling it does not intentionally recurse into this same hook. Nevertheless require schema generation in both modes/orders, full nested reference validation and no runtime-core mutation. A failure of the explicit shape check is a surfaced Pydantic-version assumption, not grounds to strip serializers indiscriminately.
3. **Type/lint results are pending.** The source uses typed public interfaces, discriminated CoreSchema narrowing, normal dictionaries and one local result cast. There is no no-untyped-def or serializer-return suppression. Later run repository Ruff and strict mypy selections; do not claim source inspection proves they pass. The conditional `revision < 1` relies on normal short-circuit narrowing after `type(revision) is not int`; if the installed mypy fails that idiom, split the exact-type check from the positivity check while preserving the same runtime predicate.
4. **Serialization exception boundaries are pending.** Pydantic documents PydanticSerializationError, but the exact nested/direct/service behavior must be observed and asserted. Required security tests must exercise provenance attachment, ActionValidator, crypto seal, and the actual synthetic transaction/provider path with no accepted attestation/proposal, persisted write or dispatch. Existing catches differ by service; do not normalize everything to PermissionError in tests or production to make this patch pass.
5. **Historical evidence remains a separate hard gate.** Root's captured, reviewed, immutable oracle must reopen and preserve old whole-proposal/draft bytes, provenance and replay with unchanged stored evidence. This serializer blueprint neither captures nor resigns history. Fresh parameter/prepared-intent commitment integration remains Task 6.
6. **Schema output consumers remain a later coherence check.** Task 1 proves the in-memory closed scopes now. Task 11 must still check generated schema/OpenAPI/client handling of `allOf` + `oneOf` and boolean subschemas, without deleting these constraints for tooling convenience. The independent unavailable citation literal remains separately scoped to `search.py`/existing API contract coverage.

Smallest recommended production footprint: three fields, one shared guard call in the existing validator, the guard, one wrap serializer, and two classmethods for a bounded JSON-schema projection and conditional schema hook, all on SearchActionDraft. No source implementation or runtime validation has been performed by this blueprint task.
