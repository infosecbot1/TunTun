# Owner profile wire and client alignment

Accepted requirements are C12/C13/C14 in the Phase1 control-console execution plan,
plus the implemented exact-label/whole-profile export backend. Preserve all dirty
work; no commits/staging, network, hardware, Keychain, installs, or real secrets.

## Scope and interfaces

Own only api/dtos.py, api/profile_consent_dtos.py, apps/admin/src/api/client.ts,
their direct contract/client tests, and generated admin-v1.yaml/admin-v1.ts.
Root owns routes/owner_app/bootstrap and an independent agent owns result lookup.
Do not change global ContractModel semantics, route paths/names, or the higher-level
owner-console UI in this task.

ProfileDeleteRequest and ProfileExportRequest require top-level exact_label: strict
str of 1..128 Unicode code points, UTF-8 encodable, no C0/C1 controls (0..31,127..159).
Preserve every raw label code point from JSON validation through model dumping and
the generic client prepare/retry body. Canonically equivalent encodings are NOT exact.
Retain mandatory idempotency_key and required-nullable step_up_grant_id; clients never
supply binding/proposal/household/session/owner/version/commitment fields.

Add scoped ExactLabelMutationRequest(BoundMutationRequest), overriding the inherited
before-validator name normalize_and_validate_contract_value to preserve raw exact_label
while retaining superclass handling of other fields and strict JSON UUID parsing.
ProfileDeleteRequest and ProfileExportRequest derive from it. Export retains
desired_export with ONLY format='ttbk' and scope='whole_profile'. Preserve raw
StepUpRequiredView.display_text too; do not NFC-normalize the confirmation text.

OneTimeDownloadView.expires_in_seconds becomes strict integer1..60 rather than Literal60.
This lets a retried existing token report its actual remaining time, not another minute.
Do not alter token format, path transport, or 60-second maximum.

Update the generic client route payload rules to require exact_label and reject invalid
surrogate sequences/C0/C1/overlong labels and any legacy/extra export fields. Keep canonical
request snapshot and idempotency/grant-only retry behavior. No Unicode normalization.

## TDD and acceptance

First add/run failing tests for both request schemas and actual JSON decoding using
decomposed Cafe\u0301 vs composed Café, surrogate/control rejection, closed TTBK fields,
mandatory label/grant/idempotency, confirmation display fidelity, and remaining time
1/59/60 accepted,0/61/bool rejected. Add a generic-client two-call prepare/retry test
with decomposed label proving identical label bytes and idempotency key/header and only
the grant changing; invalid label/export values must fail before transport.

Update existing positive fixtures intentionally (no loosening assertions), regenerate
OpenAPI and TS using installed offline tools, then run the affected contract tests and
client tests/typecheck. Test OpenAPI retains profile route schemas, header and428 response.
Ruff check/format touched Python; diff check. Do not run expensive unrelated suites.

Report exact RED/GREEN commands/output, paths changed, self-review, and concerns to
.superpowers/sdd/owner-profile-wire-report.md. Return a concise status and report path.
