# Task 3 — independent operational console observations

## Test-only follow-up — current

Added one deferred privacy-request rejection case to operational-status-cards.test.tsx.
It proves access is visible while privacy is pending, stays visible after rejection,
uses the sanitized unavailable message rather than raw error details, and does not
offer a LAN mutation control. No production source or other fixture changed.
The first run (76432, terminal exit1,7passed/1failed) expected raw error text;
source inspection of App's catch and ResourceMessage confirmed intentional
sanitization. Corrected only that expectation and explicitly assert no raw detail.
This is additional coverage of existing behavior, not a new production RED/GREEN claim.

Root19853 terminal exit0: full admin Vitest **416passed/15files**,7.99s.
Root60168 terminal exit0: wholeTS plus focused test ESLint before expectation fix;
final post-fix repeat95475 terminal exit0 for wholeTS and focusedESLint.
Root28091 terminal exit0 applies only to the final TypeScript bytecomparison.
Its Python invocation omitted required --check; separate rootcheck proved invalid
CLI exit1. Correct --check plus && pipeline is tracked in root-verification.md.
The original Task3v1 review remains valid for eight unchanged paths. Independent
owner_reachy_access_contract review of test-only follow-up: SpecCompliant,
QualityApproved, noCritical/Important/Minor; frozen hash4b04c05e…f8bff6f matched.
The symmetric-failure coverage suggestion is closed. No browser/live verification.

Implemented the frontend portion; root combined backend/final gates remain
separate. No Git/live/browser actions. Nine owned changed paths:

- apps/admin/src/app.tsx
- apps/admin/src/app.test.tsx
- apps/admin/src/i18n.ts
- apps/admin/src/operational-status-cards.tsx
- apps/admin/src/operational-status-cards.test.tsx
- tests/e2e/phase1-management.spec.ts
- tests/e2e/privacy-access.spec.ts
- tests/e2e/admin-a11y-localization.spec.ts
- tests/e2e/admin-a11y-localization.spec.ts-snapshots/reference-owner-route-states-chromium-darwin.txt

## Behavior

Reachy and access each render independently of the offline/privacy read, with
strict generated GET types, localized states, separate transport/session/privacy
facts, explicit unknown and observation time. Copy disclaims physical/audio/
motion/stop verification and listener/reachability claims. Existing prepared
mutations still require both relevant read resources, capability and fresh
authority. Access has only loopback in this GET contract; the old LAN-comparison
disable branch is unreachable and removed, with all actual capability/freshness
gates retained. Privacy effect display no longer requires access data and its
misleading access-mode-as-remote-sessions row is replaced by the configuration card.

## RED and diagnosis

Initial command from repo root with --config found no tests because the Vite
include patterns require apps/admin cwd; not counted as RED. Correct command:

`node ../../node_modules/vitest/vitest.mjs run src/operational-status-cards.test.tsx --reporter=dot`
(all Vitest commands below run from apps/admin).

Root94345 TERMINAL exit1: all4 intended tests failed because the independent
Reachy/access articles did not exist and the old paired-resource condition hid
available data. After implementation75370 TERMINAL exit0:4passed.

Further rejected-client-read, stale gesture and normalized reference tests were added.
The new reference test first incorrectly returned overview data for the passkey
read, raising an undefined-array error; fixed only its fake to answer overview
and leave unrelated reads pending.90418 then reached the intended mismatch:
stored degraded reference still began with privacy effects, while actual DOM
now begins with access configuration. Updated exactly that900-character
normalized workspaceText from observed DOM; no browser capture was claimed.

## GREEN and static evidence

- Root10069 terminal exit0:96passed/3files,5.88s for initial operational/App/i18n.
- Root52111 terminal exit0:99passed/3files,6.51s for all7 operational tests plus
  App/i18n after fixture/reference correction. No unhandled errors.
- Root94682 terminal exit0: **415passed/15files**,8.98s, complete admin Vitest
  `node ../../node_modules/vitest/vitest.mjs run --reporter=dot`.
- Root13978 terminal exit0: whole TypeScript
  `node node_modules/typescript/bin/tsc --noEmit -p apps/admin/tsconfig.json`.
  Earlier root22819 found Task1 test-only TS2790; its owner corrected the omitted-
  field negative fixture using Reflect.deleteProperty. No DTO weakening.
- Root23429 terminal exit0: ESLint for all8 handwritten Task3 source/test paths
  using existing config and --max-warnings0.
- Root18990 terminal exit0: full configured ESLint across admin source/config,
  unit-admin/E2E/UI test source with --max-warnings0.
- Root29071 terminal exit0: private Vite production build,45modules, output
  `/private/tmp/tuntun-reachy-access-build.HIo5dO`. Retain standard outside-root/
  not-emptied notice. No server or browser started; build output not deleted.

Task3 source frozen in `owner-reachy-access-task-3-v1-diff.md`/hashes, nine paths.

## Independent component review

owner_reachy_access_runtime reviewed all823 baseline-relative diff lines and
independently matched all9 current hashes: SpecCompliant, QualityApproved, no
Critical/Important findings. Minor evidence wording corrected above: the test
injects a rejected client read, not an HTTP503 transport response. Access tests
prove missing privacy does not hide access; no asynchronous privacy-failure test
is claimed. Additional symmetric failure coverage remains a Minor suggestion.
No source byte changed after the reviewed packet.

## Review notes

Retained existing styles; no visual overhaul or screenshot. E2E fixtures are
migrated to actual strict GET shapes but no browser/E2E execution is claimed.
Access read does not start a listener; successful Reachy read does not enable a
gesture or promise physical health. No backend/source ownership overlap.
