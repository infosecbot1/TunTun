# Minor Search catalog constant-placement decision

2026-09-22. User permits small design changes without approval. Root identified
that the original plan places the sole canonical route tuple in bootstrap while
requiring the pure catalog record to reject altered labels. A reverse bootstrap
import or duplicated canonical labels would be unnecessary dependency coupling.

Resolution: canonical scalar triples live once in services/owner_search.py;
bootstrap constructs its frozen route-record tuple from that data. Record fields,
projector/build signatures, result DTOs, exact twelve route values, provider rule,
ranking, bounds and all authorization/storage behavior stay unchanged. No new file
or public API is required. This is an internal placement change, not a major
product/privacy/authority decision. The alternative reverse bootstrap dependency
and a second duplicated table were rejected for coupling/drift respectively.

Original design0d931682 and planb2b997f4 are preserved as the two
owner-search-*-before-catalog-placement.md files. The original planning review and
staged test review remain evidence for their original bytes; Task2's implementation
brief and independent review must explicitly include this small amendment.
