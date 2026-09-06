# Admin Hindi Localization Regression Record

Date: 2026-09-07
Scope: Phase 1 owner console privacy, access, and authorization copy in `apps/admin/src/i18n.ts`.

## Automated Evidence

The regression test `apps/admin/src/i18n.test.ts` locks the current Hindi strings for the audited privacy/access/authorization message subset and rejects the known legacy Hinglish tokens that previously appeared in user-facing Hindi copy, including `capture`, `egress`, `continuations`, `retention`, `dispatch`, `outcomes`, `modal`, `mutation`, `Step-up`, and `write controls`.

This record is source-level automated regression evidence only. It is not a professional translator signoff. Human content signoff for professional Hindi remains pending before a release may claim professional review.

## Preserved Terms

These terms intentionally remain as proper nouns, protocol names, or technical identifiers. Their surrounding explanations are localized.

| Term | Reason |
| --- | --- |
| `Tuntun` | Product/persona name. |
| `Tuntun Home` | Canonical product feature name for the registered privacy effect `p2.tuntun_home_dispatch`; the action concept is localized as `कार्रवाई प्रेषण`. |
| `Privacy Shield` | Product control name used consistently across the owner console. |
| `Core` | Named local service boundary in the Phase 1 architecture. |
| `LAN HTTPS` | Network/protocol mode name. |
| `API` | Interface type name; user-facing explanations describe availability and failure state in Hindi. |
| `PIN` | Authentication factor abbreviation. |

Transliterated technical nouns such as `क्लाउड`, `माइक्रोफोन`, `मीडिया`, `एआई`, `डेस्कटॉप`, `रोबोट`, and `प्लगइन` are retained as standard technical Hindi usage in this console context.
