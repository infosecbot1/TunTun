# Search reasoning prompt provenance

## Decision and authority

Adopted under the user's delegation for small internal design changes. This is
a required shipped-control prerequisite, not a substitute for full Phase 1 or
for reservation-bound privacy receipt integration. No saved-record format changes.

The real second-pass request currently uses code-defined system instructions and
the SearchAnswer schema. The existing prompt digest covers conversation assets
only. The offline probe in `.superpowers/sdd/test_search_prompt_provenance_probe.py`
changed only the search system instruction: actual wire bytes changed, while the
conversation and file-resource digests correctly remained unchanged. Run26065d
passed that diagnostic; it confirms the gap, not a repaired privacy route.

Alternatives considered:

1. A separate versioned, code-defined search control manifest (selected): one
   shared wire builder is the source for both live payloads and static provenance.
2. A new packaged prompt asset: adds packaging/load/lifetime plumbing without a
   present need for externally configured instructions.
3. Expand the conversation digest: rejected because it mislabels separate controls
   and changes unrelated conversation provenance.

## Design

Create `services/search/reasoning_controls.py`. Move the exact second-pass text
and output-token limit into this module; use the existing validated generic
OpenAI reasoning builder for both actual wire construction and a static template.
The actual adapter keeps its exact existing canonical serialization of ephemeral
question, locale and citation spans, then calls the shared builder with that text.
The static template calls the same builder with the system message only. It must
never accept or serialize question/citation/session material.

The public canonical manifest is
`{"schema_version":"tuntun.search.reasoning-prompt.v1","wire_template":...}`.
Its template covers system instructions, SearchAnswer schema/name/strict mode,
model, token limit, tool prohibition, store=false, reasoning effort and service
tier. Hash those public bytes with SHA-256. This is not authentication of a saved
receipt or a hash of a private request. Existing private request HMACs stay intact.

Add a required `search_reasoning_prompt_sha256` field to
`LiveCloudPocResourceBundle`, computed by the loader from the shared controls and
validated against them in post-init. Preserve existing conversation
`prompt_bundle_sha256`, file-resource commitments and `bundle_sha256` semantics
and values. The latter remains a file-resource digest, not an all-code digest.
No new aggregate or persistent envelope is introduced. Both repository and
packaged loading must expose the same shipped-search digest.

## Acceptance

- Exact synthetic wire bytes and public builder signatures remain unchanged.
- Manifest equals the static portion of the actual wire, with only the user
  message removed; no ephemeral input enters its public digest.
- Instruction, schema, token-limit and generic static-control revisions change
  both actual wire controls and manifest digest.
- Returned mutable payloads cannot poison subsequent manifests or requests.
- Repository/package bundles expose the separate validated digest; malformed or
  stale digests fail construction. Existing two digest meanings stay unchanged.
- Existing wire, schema absence, execution and resource tests retain all assertions.

## Limits

Actual per-attempt privacy metadata still requires genuine identity confidence,
policy/model snapshot and reservation-bound producer/effective receipt-ID wiring.
This task does not fabricate those values or claim full positive search execution.
Receipt authentication, all lifecycle failures and other Phase 1 gates remain.
No Git writes/install/network/credential/native capture/Reachy/VPN operation.
