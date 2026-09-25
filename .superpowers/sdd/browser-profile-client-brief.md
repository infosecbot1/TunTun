# Higher-level profile lifecycle client wiring

Accepted C13/C15 profile export/delete routes exist in generated contracts and
TuntunClient. Owner-console-client's closed route union/switch currently omit them.
This task wires those already accepted operations and safe download metadata. It does
not add UI, automatic retries, persistent handles, cross-session recovery or CLI.

## Constraints

- Preserve all existing dirty work. No staging/commits, network/install, services,
  DB/Keychain/hardware actions. Use apply_patch. Cached dependencies already linked.
- Exact raw profile label bytes must survive; no trimming or Unicode normalization.
- Idempotency and grants remain owned by the low-level client. No ActionBinding,
  caller envelope fields, browser storage, navigation URLs or download auto-retries.
- Existing passkey step-up receives the exact server preparation and current session.

## Ownership/interface

Own apps/admin/src/api/owner-console-client.ts and owner-console-client.test.ts only.
You may create tests/unit/admin/owner-console-client-types.ts for compile-time tests.
Do not edit client.ts, client.test.ts, client-types.ts, App.tsx or generated files.
Another implementer is changing low-level downloads independently, producing:

```ts
export type OwnerDownloadArtifact = Readonly<{
  bytes: Uint8Array;
  filename: string;
  mediaType: "application/json" | "application/octet-stream";
}>;
// TuntunClient.downloadArtifact uses same args as existing download, returns above.
```

Add generated-derived AdminMutationRequest variants and runC15Mutation dispatch for:
- POST /api/v1/profiles/{profile_id}/exports
- DELETE /api/v1/profiles/{profile_id}

Use existing PreparedMutationBody and PathParameters helpers and requireMethod.
Change AdminApiClient.downloadOneTime(token) to Promise<OwnerDownloadArtifact> and
delegate directly to requireClient().downloadArtifact with fixed generated route.
Re-export the artifact type for UI consumers. Existing low-level download bytes API
remains for compatibility; high-level API currently has no concrete byte consumer.
Low-level isAuthenticated(): boolean is also being added. Delegate the higher-level
isAuthenticated() query to it (false when the client reference is null), instead of
equating a non-null client object with valid in-memory auth after fail-closed clearing.

## TDD and acceptance

- [ ] Add real high-level-client transport tests that first fail for missing routes:
  export and delete each preserve path/profile ID, decomposed Unicode exact_label,
  generated same idempotency through server428 and bound step-up retry. Verify no
  caller-authority fields, wrong-method rejection before fetch, invalid profile/label
  rejection via existing low-level guards and no normalization.
- [ ] Add metadata-preserving high-level download test (one authenticated same-session
  fetch, validated filename/media/bytes returned, no browser storage writes).
- [ ] Capture RED/GREEN for accurate high-level unauthenticated status after an
  ambiguous transport failure or download-induced underlying session clear.
- [ ] Add compile-time valid variants and @ts-expect-error wrong-method/invalid-export
  intent/caller-envelope examples without weakening types or using broad casts in
  production. Reuse existing test-only synthetic session/proof fixtures.
- [ ] Minimal implementation, focused tests during iteration. Coordinate with parent
  before final tests if dependent downloadArtifact interface is not ready; do not
  add a fallback or edit another agent's files to hide that dependency.
- [ ] Self-review, focused vitest/typecheck evidence in
  .superpowers/sdd/browser-profile-client-report.md (RED/GREEN commands and output,
  files/concerns). Parent will run full shared suite and independent review.

Focused command from apps/admin: node_modules/.bin/vitest run src/api/owner-console-client.test.ts
Typecheck from root: apps/admin/node_modules/.bin/tsc --noEmit -p apps/admin/tsconfig.json
Pre-task snapshots: /private/tmp/tuntun-browser-download-before.gPZp3z.
