# Task 4 available-surface negative reachability tests

Add only tests/security/test_identity_negative_reachability.py to enforce the
accepted identity Task4 forbidden-surface contract against real current registries.
No production/schema/settings/route behavior change is requested.

Forbidden exact names: passive_discovery, identity.discovery.enable,
identity.discovery.opt_out, identity.candidate.confirm, identity.candidate.dismiss,
unknown_identity_candidates.

Required real surfaces:
- ActionRegistry.default().names(), ACTION_RESOURCE_TYPE_BY_NAME, ActionProposalDraft
  generated schema; all four registered offline intent partitions plus no_match.
- ConsentPurpose, GuestConsentPurpose, subject/guest receipt schemas, ConsentActionDraft
  and owner ConsentGrantFields schema.
- Settings schema and actual defaults.
- Real composed owner application routes including non-OpenAPI routes, its OpenAPI,
  and full OWNER_API_V1_ROUTES contract. Reject slash/hyphen forms of the forbidden
  discriminators and candidate/reencounter routes as well.
- Actual fresh Alembic-head-migrated SQLCipher sqlite_master definitions and known
  table names; assert encrypted engine and revision0015, no new migration.

Include positive controls so empty or incorrectly obtained inventories cannot pass.
Use existing synthetic owner dependency fixture for actual app registration/HTTP;
do not substitute a handwritten exported route list. Use the real SQLCipher helper,
not the misleading ordinary-SQLite migrated_sqlcipher_engine fixture.

No feature manifest exists. Verify the actual authenticated capabilities response
keeps feature_manifest_available=False and no feature-manifest route is composed;
do not fabricate a manifest or claim to have inspected one.

Tests characterize existing intended absence, so they may immediately pass; do not
invent a production change merely to obtain RED. Record any test-authoring failure
honestly and verify the final file plus adjacent policy/settings/API contracts.
No exploit scripts, offensive reproduction, network/install, real data/keys/models,
hardware, service activation, staging or commits. All earlier dirty work is preserved.

This is a test-only portion of Task4, not full active-face integration or release
certification. Review the supplied one-file diff for spec compliance and test quality.
