# Phase 1 observability

Phase 1 diagnostics expose only content-minimized read models for local operation. Health,
runtime status, usage, and audit-retention views are for bounded status and operator
diagnosis; they are not transcript, prompt, memory, biometric, credential, or provider-body
export surfaces.

Allowed fields are closed, code-owned labels only:

- component/status labels and bounded reason codes;
- aggregate usage counts, units, actual/reserved/projected/cap micros SGD, search/tool cost
  subtotals, unpriced/uncertain attempt counts, and provider/model/category/outcome labels from
  configured registries;
- audit ordinals, timestamps, chain health, outcome/reason, actor/resource pseudonyms, assurance,
  policy/config versions, and retention classes from closed server-side vocabularies;
- runtime booleans rendered as coarse states such as `listening`, `idle`, `active`, or
  `authority_unknown`.

Forbidden fields:

- raw prompts, transcripts, model responses, raw media, or memory content;
- memory/profile/internal credential identifiers unless a separate authorized export flow explicitly
  requires them;
- provider request/response bodies, API keys, tokens, passkeys, private recovery keys, TLS private
  keys, SQLCipher keys, Keychain item values, biometric vectors, and embeddings;
- stack traces or exception messages from failing probes.

Failure semantics:

- probe or ledger failure degrades or fails closed with a stable reason code;
- invalid or unregistered labels, even if they look harmless, are replaced by bounded `*_invalid`
  reason codes;
- component collection is deadline-bounded; one hung probe becomes `probe_timeout` and cannot hang
  the admin route. Cancellation-resistant probes do not extend the route deadline, and the collector
  retains at most one pending task per probe between polls;
- a probe task that is owned by the health collector and ends with `asyncio.CancelledError` is
  rendered as content-free `probe_failed`; cancellation of the caller awaiting `view()` is still
  propagated to the caller and is not converted into a health DTO;
- Task 25 component health is reported as separate mandatory evidence for `edge_daemon`,
  `db_keys_migrations_audit`, `models_wake_identity`, `stt_llm_tts_qwen`, `queues_disk`,
  `privacy`, `backup`, `scheduler`, and `cost_budget`; a combined queue/privacy/backup/scheduler
  summary is rejected as an unregistered component;
- privacy post-response backlog, unknown durable state, corruption, or stalled cycles are surfaced as
  degraded/unhealthy state without exposing job payloads;
- privacy is a mandatory component and cannot be masked by broader queue/disk/scheduler evidence;
- provider usage rows degrade closed unless FX dates are exact `date` values no later than the
  generated date. Historical settled rows remain visible; current pricing/FX eligibility is enforced
  by upstream catalog/gate evidence and the `cost_budget` health component, not inferred from age in
  this read model;
- usage totals use checked integer accumulation and degrade closed if aggregate micros/counts exceed
  the closed DTO bounds. A zero soft/hard cap pair means "unset for this offline view"; nonzero caps
  must provide both values with `soft <= hard`;
- the default audit-retention view covers the last 180 days and uses bounded pagination; returned
  audit ordinals must be unique, sorted, after any cursor, inside the requested time window, and at
  or below the verified chain ordinal. Unfiltered pages must be contiguous; retention-class-filtered
  pages may skip nonmatching global ordinals while chain health proves global continuity. Empty pages
  are available only when the cursor is not beyond the verified chain ordinal;
- one retention-class-filtered page scans at most 50,000 verified candidate rows in 512-row chunks.
  Reaching the exact bound may still return a match; needing a 50,001st candidate degrades the view
  content-free as `audit_retention_unavailable` instead of running an unbounded query;
- audit retention first validates page structure, cursor/window bounds, retention class membership,
  and chain proof. It then applies row-level safe projection for writer labels so default unfiltered
  production history remains usable across identity/consent/enrollment/action/timer/privacy/provider
  writers. Exact known writer labels are preserved; dynamic writer families are projected to coarse
  closed categories such as `identity`, `auth.local_presence`, `timer`, `action`, or
  `action.source`; unrecognized future labels become `unknown`;
- audit actor/resource values are likewise projected. HMAC-derived
  `actor:pseudonym:v1:<base64>` / `resource:pseudonym:v1:<base64>` forms and fixed service actors
  such as `privacy-shield`, `provider-output`, `system`, and `actor:system:identity` may be shown.
  Bare IDs, `subject:<uuid>` forms, UUID text, unregistered labels, and arbitrary safe-looking tokens
  become `actor:unknown` or `resource:unknown`. Any lossy projection degrades the view with
  `audit_retention_record_sanitized` while preserving ordinals and timestamps;
- audit chain health is structurally fail-closed: a `healthy` chain cannot carry a failure reason,
  and degraded/unhealthy chain evidence remains degraded after restart.

Operators should treat these views as signals for local remediation. They are intentionally
insufficient for reconstructing private household content.
