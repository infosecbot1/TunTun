# Truthful, metadata-only memory list contract

## Scope and decision

This is a bounded prerequisite to the owner memory reader, not delivery of that reader. Repair the already-published API/client contract and existing memory cards so missing metadata has an honest representation and list requests cannot transport memory bodies. The user authorized small design changes without another approval. These changes implement the accepted owner-safe, reveal-on-demand memory design; they do not change privacy authority.

Production memory readers remain unavailable until their actual storage/authorization source is wired. Child record consent/guardian/approval bindings are a separate required writer and projection prerequisite; this change supplies no substitute for them. Detail remains the existing body-or-opaque contract; adding a detail client, reader, filters UI or pagination UI is not in this slice.

## Contract

- Add `unavailable` to memory-only consent, storage, and related-count states. Approval impact enums remain unchanged.
- Memory consent filters accept at most five unique values, matching the five states. Existing canonical repeated-parameter transport remains unchanged except for this bound.
- `current` consent accepts a nullable `next_review_at`: a trusted source may have proved non-expiring consent. `review_due` and `stale` require an aware timestamp. `blocked` and `unavailable` require null. Any present consent review timestamp must not precede memory creation. The DTO validates shape, not consent authority.
- `review_at=null` means no authoritative review date is available. `expires_at=null` means the stored record has no expiry. Never synthesize dates or use either null meaning for the other.
- `MemoryListView.items` contains only `OpaqueAdminMemoryView`, at most 100 items. The exact route guard and browser runtime validator reject body-bearing list items, including bypass-constructed DTO values. Detail retains `MemoryView` as a discriminated body/opaque union.
- Opaque list runtime validation matches its published handle, timestamp, nested keys, enum, lifecycle and count bounds. A memory handle has prefix `memh_v1_`, total length 16..128, and suffix `[A-Za-z0-9_]+`. Pending action counts are safe integers 0..64. No body/audience/exact-sensitivity or extra field enters an opaque item. Preserve the existing cursor contract and generic list validation.
- Existing memory cards localize unavailable consent/storage/count values using the existing unavailable label. Null review displays `Unavailable`; null expiry displays `Does not expire`, with matching English/Hindi keys. Other existing values retain their presentation.

## Validation

Test both DTO projections for every consent state/null/date combination, nested unavailable bands and old values, unknown values, duplicate/oversized filters, list limits and body rejection. Verify generated OpenAPI and TypeScript, with the detail union unchanged. Exercise the actual route's closed error boundary for a body-bearing list and detail success separately. Browser unit tests cover exact opaque shape, invalid handles/times, timestamp ordering, count 0/64/-1/65/fraction, current/null, blocked/unavailable/date rejection, unavailable bands, approval non-widening, five-value canonical query encoding, and truthful English/Hindi memory-card labels. Run in-process ASGI, Python and jsdom tests only; no app server, listener, browser or hardware.

## Preservation

Baseline `memory-read-contract` captures 200 dirty paths at HEAD `f779ee813929fdcf142d4adc681d2704c83f3a09`. Incremental reviews compare overlaps with that baseline, not HEAD. Preserve all prior async, expiry, backup, identity and PTT work. No installation, dependency change, live database, credentials, provider, robot, VPN change, git staging or commits.
