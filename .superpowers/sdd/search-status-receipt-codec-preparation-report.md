# Receipt codec — HELD source preparation

2026-09-23. New independent source-only draft: **79 parameter cases HELD and
unexecuted**. No Python, SQL, imports, collection, statics or tests were run. No
children were spawned. No production/existing-test/frozen-signing files were
edited. No Git writes, install, external/network/credential/device/cleanup actions
were performed. Root must read final source/report and explicitly transfer this
new module to the runtime writer before any collection. Source presence and its
docstring do not grant permission or establish RED/GREEN.

## Owned artifacts

- `tests/integration/search/test_search_status_receipt_codec.py` (target verified absent).
- This report.
- `search-status-receipt-codec-preparation.new-file.patch`, full test source against `/dev/null`.
- `search-status-receipt-codec-preparation-manifest.sha256`, test/patch/report identities.

All authored files use apply_patch. The frozen signing draft and its artifacts
remain unchanged. The sibling manifest identifies this exact new source handback.

## Contract and genuine baseline

The adopted complete receipt preparation, signing amendment, root adjudication and
contract review remain the controlling contract, read completely during the
preceding signing preparation. The amendment replaces obsolete parallel baseline
fields with the exact closed five-field envelope: version, full ordered draft,
captured_now, verified provider_call_id and complete expected_receipt. Pure codec
work is distinct from cryptographic/source/SQL/owner authority.

Every receipt-specific case enters the actual `_lifetime` inline in the test task
and reuses the frozen signing `_validated`, `_stores`, `_draft`, `_prepare` helpers.
Thus coverage/start/decision, owned signed reservation/route, publish_plan/answer,
real consume, first-pass, provider mark_sent/network-start/finish with genuine
usage attestation, real guard settlement and validation commit/full-exit/ack precede
the real A store preparation. Expected receipts and signatures are never invented.
Mutated envelopes are negative or explicitly unauthenticated pure-codec examples,
never positive persistence/ownership/finance proof.

The inline baseline creates no child task and retains all actual originals for
the existing lifetime drain. The reused `_NoResources` remains deliberately
non-successful; no D cleanup result is asserted. Existing `_lifetime` preserves
primary errors with a fixed opaque direct BaseException.add_note under narrow
suppress(BaseException). No new fake transaction/outcome/source holder is added.

## Held case matrix

| Family | Held count | Assertions and limits |
| --- | ---: | --- |
| Genuine round-trip and private representations | 2 | Both real decisions; exact five root/five draft fields; full expected canonical receipt; captured envelope round-trip; actual parser bound 1MiB; draft/prepared/permit/private envelope repr hide marker. |
| Closed fields/version/obsolete shape | 10 | Every root field missing, extra root/draft, version, obsolete cost/time/key/UUID shape, omitted route default that changes canonical re-encoding. |
| Exact bytes and JSON ingress | 14 | Text, bytearray, memoryview, None, empty, leading/trailing whitespace, pretty JSON, duplicate root/nested keys, invalid UTF-8, BOM, NaN and truncated JSON. |
| Strict nested scalars/time/UUID/modes | 15 | Nil/malformed/noncanonical uppercase/integer call IDs; naive/alternate-offset/bool/integer time; bool/string charge; 2.0 integer spelling; malformed base64/algorithm; unsupported mode/decision. |
| Whole-envelope coherence with independently valid public nested models | 21 | Receipt/route/reservation/turn UUID relationships; provider/review/request; counts/decision; future settlement/nil ledger/charge ceiling; generated key mismatch; controlled parent; duplicate citation/excerpt/source; unknown citation; future/expired excerpt. |
| Pure ordering and authority separation | 5 | Preserve changed excerpt/citation tuple order, changed text, in-range changed charge and structurally valid changed generated commitment. Decode/re-encode success grants no authentic permit replacement or receipt write. |
| Isolated generic byte boundaries | 2 | Actual existing bounded parser accepts exact 32,768 and 1,048,576 JSON-string bytes, rejects limit+1. These are generic JSON controls, not receipt models. |
| Isolated generic structure boundaries | 3 | Existing parser accepts depth32/containers4096/tokens16384 and rejects one beyond, with other dimensions below their limits. |
| Hostile envelope/nested bounds ingress | 7 | Canonical unknown padding at/above envelope and nested-receipt byte bounds; excess depth/containers/tokens. Requires codec rejection without claiming which guard wins. |

Total: 2+10+14+15+21+5+2+3+7 = 79. This is a source-derived count, not collection.

The pure rejection and unauthenticated acceptance cases retain the authentic
permit's original bytes. Snapshot/cursor/original-count equality and a real SQL
observer establish the intended no-SQL/no-owner-mutation behavior once executed.
Forwarding wrappers observe the actual receipt signing function and trusted-now
helper; no signing or receipt-time choice may occur in encode/decode. These
wrappers call genuine functions if unexpectedly reached, so an incorrect codec
cannot pass by receiving fake signatures or dates.

In coherence cases, each modified SearchReceipt, SearchRouteAuthorization,
SearchAnswer and NormalizedSearchExcerpt is parsed canonically against its actual
strict public model before the expected whole-envelope rejection. Thus those
cases distinguish a valid independent nested model from invalid relationships
between the complete draft and expected receipt. In scalar/JSON cases, rejection
at schema or canonical validation is intended and is not described as HMAC proof.

## Bounds: what these tests do and do not establish

The existing shared parser starts structure_tokens at 1, increments it for each
comma or colon outside strings, and counts each opening bracket/brace as a
container. Controls therefore use 32/33 nested arrays; one outer array plus
4095/4096 empty objects; and flat arrays of 16384/16385 scalar elements. Other
dimensions remain below bounds. Exact byte controls use JSON strings with two
quote bytes plus the required ASCII payload. These isolate real parser limits.

Hostile receipt envelopes derive from genuine preparation but add unknown padding
or excessive containers. They can also fail the closed schema/coherence rules;
the draft expressly does not infer guard precedence from rejection. In particular,
an expected_receipt with a padding field is not a valid SearchReceipt at either
32,768 or 32,769 bytes. The generic parser controls prove the parser's exact size
behavior only; they do not establish C's independent nested-receipt-size guard.

A schema-valid exact 1MiB receipt-input or exact 32KiB controlled receipt is not
constructed. Existing source caps (8), excerpt text limits (2048 each), answer
text limit (12000), bounded identifiers/commitments and the fixed controlled
receipt shape constrain genuine canonical payloads well below those defensive
ceilings in these fixtures. Valid-schema depth32/4096-container/16384-token
receipt envelopes likewise are not constructed. Root must review explicit C
size/depth/container/token enforcement and run its final source-specific gates;
the hostile tests alone cannot establish all enforcement ordering or boundary
reachability. All independent max-depth/configuration and malformed nested-field
permutations beyond the listed cases remain outside this bounded draft.

## Non-repr handling and exact internal observations

The codec uses only adopted `_receipt_input` and `_receipt_from_input` interfaces.
The repr case forwards the already-existing `receipts.parse_contract_json` name
and observes its actual returned model. It identifies the private envelope by its
exact five-field closed model shape, not an invented private class name, requires
at least one such genuine parsed model and a supplied max_bytes of 1,048,576, and
checks its repr together with actual draft/prepared/permit values. There is no
getattr/skip/xfail fallback. If final C legitimately changes where its actual
contract parser is imported, root must explicitly reconcile that observation
point before runtime; failure to find the prerequisite is not behavioral RED.

Raw serialized bytes and the test's plain JSON dict contain the synthetic text;
they are intentionally not asserted to have redacted reprs. The non-repr assertion
targets retained private production values, including the actual parsed envelope.
This does not claim log-sink coverage, secret retention proof or a generalized
privacy audit. All roots and private text here are synthetic fixture values.

## Pure codec is not financial or cryptographic authority

Structurally coherent changed answer text/order cannot be authenticated without
the original permit and genuine HMAC rebuild. Similarly, an in-range changed cost
or changed valid-format commitment is not disproved merely by pure schema parsing.
The five explicit accepted-codec mutations must round-trip without SQL/signing;
their original authentic permit remains byte-for-byte unchanged. No replacement
permit is minted and no write/resume uses those values. The separate frozen
signing tests and C source/store tests must reject changed draft/baseline/source
inputs against authentic owner, finance, full sealed bytes and actual signer.

## Source provenance and prerequisites

Observed source was inspected read-only while the root-controlled B2+C writer may
edit production concurrently. These are observations, not frozen implementation
acceptance. Exact identities at inspection:

```text
signing test ab421f28a09176ea74dc05255a3139f87ac2ed202c55e8e7ea15df160176c584
B1 validation test 7409c1acd796cb01fe9ab64826348ef275d8f5b6f954f8075ff7067962dcd503
receipts.py 68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5
contracts/base.py 312f687974cf11f13fd0cd2e7a225a300fb37b2207141961f5a4e21f8efeba1b
contracts/search.py 9ede8a9a785d6b736bd18dcc53f657fb70c7d8876071192face52ef0bae8bd07
root adjudication 3d2a347556f625bc001d4a523a1a2c4bd30e4cc2c3e273bff27f4f50ad24d826
signing amendment be5d7f3f97f9ae6e00e16c6f87cb905bf8d75bdbc407d0f6ee5e3118dfe8e379
original preparation 7a406513392bc0e3679a5d8d2be3b557a7df9a28e52da23eaba212f25fe2feb8
contract review 6f7fd217f65952798666305b639f904a594107f88c6a85ed3f9651c751caa0cc
```

Exact reused signing signatures: `_validated(database, owner)`, `_stores(database,
owner)`, `_draft(route, now, decision)`, `_prepare(owner, store, draft, sources,
originals)`. Shared fixtures additionally reuse `_lifetime(database, clock,
catalog, evidence)`, `_cursor(owner)`, `_snapshot(database)`, `_sql(database)`,
database/route_clock/catalog/budget_evidence. The frozen signing preparation report
records their complete transitive fixture/signing/native provenance and source
reads; those same helpers were read there and relevant signing definitions were
re-read for this task. Existing contracts/base.py was read completely here,
including strict model normalization, bounded JSON, canonical bytes and commitments.

At inspection the real receipt store still lacks the C constructor owner/status
arguments, `_prepare_input`, the prepared/envelope codecs, owned `record`, receipt
handoff issuer/attempt lookup and repository bind/read paths. These prerequisites
are exhaustively recorded in the unchanged signing preparation report and still
must exist for this genuine baseline to run. The root-reported B1 final49 helper
hash matches the direct observation. No import, AttributeError or signature failure
is promoted to behavioral evidence. Runtime writer must reconcile final B1/B2/C
source provenance and observation points through root before collecting this file.

The shared parser/contract limit controls could run without C, but this agent
has not run them and has no separate runtime authority. All 79 cases stay HELD.

## Remaining gates and explicit handback

This codec module does not complete C, B2 or D. Genuine changed-settlement/source
authority cases, claim/cancellation/unknown-original/incomplete-exit/close races,
committed no-repair/deletion, all workflow branch/factory/port forwarding,
predecessor migration, caller/double migration and durable lifecycle cleanup remain
mandatory. All installed/home/soak/trial/release/GateB/external/credential/robot
holds are unchanged.

On final manifest creation, this agent freezes these new artifacts, stops editing
and explicitly returns source ownership to root. The frozen signing artifacts
remain untouched. Root review and explicit writer runtime transfer are still
required; nothing here releases tests or claims implementation acceptance.
