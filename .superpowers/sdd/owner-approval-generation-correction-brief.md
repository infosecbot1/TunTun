# Pure evidence actor-generation domain correction

SOURCE AUTHORIZED to owner_privacy_projection_binding, only existing
services/actions/approval_evidence.py and tests/unit/actions/test_approval_evidence.py
plus appended original pure task report. Token source/test remain frozen.
Task2C author has no live test/mypy handles and is holding new imports/tests;
it may author disjoint producer tests meanwhile. Use --noconftest for this slice.

Root source evidence: preserved pre-approval proposals.py validates source and
persisted actor generation as exact int>=1, with no JS-safe upper cap; Profile's
DomainModel authority_generation likewise has only ge1, and auth/local.py's
_authority_generation is exact int>=1. The new pure request mistakenly routes
actor generation through a version/count helper capped at2**53-1. Thus a retained
SQL generation2**53 is accepted by existing source admission but new evidence
rejects it. Merely removing that cap is insufficient: canonical_mapping_bytes
uses RFC8785 and rejects a JSON integer outside its safe integer domain.

Root reproduction uses existing pure fixture and generation2**53, plus actual
canonical_mapping_bytes on the scalar. Author must add automated behavioral RED
before patch and cover seal/open, not constructor alone. Task2C separately owns a
real stage/persist/retry regression at that valid retained SQL generation.

Adopted small internal encoding clarification (no public DTO/domain range change):
- actor_authority_generation stays exact positive Python int when actor present,
  None otherwise. Preserve source domain; do not change counts/versions/key bounds.
- For this ONE field only, existing values1..2**53-1 keep exact JSON integer wire
  encoding and byte compatibility. Values>=2**53 encode as canonical positive
  ASCII decimal strings, avoiding RFC8785 precision loss. None remains JSON null.
- Decode string only for this exact field, only ASCII digits with no sign,
  whitespace, leading zero, exponent or decimal, and only integer>=2**53. Reject
  a string for a safe integer, so each value has exactly one canonical encoding.
- Bool/float/nonexact int/string subclasses remain invalid internal inputs.
  Full payload8192-byte bound/canonical byte re-encoding/authenticate-before-parse
  remain unchanged; no new float handling, general encoder coercion or format bump.
- Unknown key/purpose/field/cross-record behavior is unchanged. Do not loosen
  ApprovalRequestKey version1, direct_target_count or any other existing integer.

Required cases: 2**53-1 numeric representation unchanged;2**53 and2**63-1 actual
seal/open preserve exact int; malformed/string-safe numeric representations reject
even when correctly authenticated; existing absent-actor/memory-generation rules
and invalid bool/zero/negative/subclass continue. Keep old positive/negative tests
except replace the erroneous high-generation-is-invalid assertion with valid
boundary witnesses. Same field modified after frozen construction revalidated.

Run RED then full `.venv/bin/pytest --noconftest tests/unit/actions/test_approval_evidence.py -q --tb=short`;
Ruff/format exact2 files and strictmypy pure module. Existingvenv only, no Git/
install/network/live/realDB/credentials/source outside those2. Append report with
exact RED/GREEN commands/results/hashes/all terminal handles. Freeze and tell root;
root reviews/verifies before releasing Task2C imports again. Original accepted
manifest/root-final are historical until superseded correction acceptance.
