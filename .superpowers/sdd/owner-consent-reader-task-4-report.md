# Owner consent reader Task 4 implementation report

Date: 2026-09-21 (Asia/Singapore)

## Scope and constraints

Implemented only the Task 4 read-only English/Hindi consent disclosure in the
existing People & identity profile cards. I read the complete Task 4 brief, the
complete normative design, and the plan Global Constraints before implementation.
I also used the required TDD/testing anti-pattern guidance and the frontend-design
guidance within the design's explicitly narrow existing-token scope.

No Git writes, commit, install/download, network, listener/server, browser,
SSH/VPN, robot, provider, recording, installed database, Keychain/credential, or
real-system operation was performed. All execution used existing offline DOM and
synthetic transport fixtures. No client, DTO, generated, backend, or Task 1-3 file
was edited by Task 4. The already-present local dependency links were reused; no
dependency state was changed.

## Owned paths

- Created `apps/admin/src/profile-consents.tsx`.
- Created `apps/admin/src/profile-consents.test.tsx`.
- Modified the consent-disclosure integration only in `apps/admin/src/app.tsx` and
  `apps/admin/src/app.test.tsx`.
- Modified the consent-disclosure catalog/tests only in `apps/admin/src/i18n.ts`
  and `apps/admin/src/i18n.test.ts`.
- Modified only `.profile-consents*` disclosure rules and their scoped responsive/
  forced-colors inclusions in `apps/admin/src/styles/global.css`.
- Created this report. Root owns every final acceptance/review bookkeeping step.

## Implementation

`ProfileConsentPanel` exports the exact requested `ProfileConsentClient` Pick and
props contract. It has one native disclosure button with linked `aria-expanded` and
`aria-controls`, a labelled region/heading, native refresh/retry buttons, semantic
loading/status/alert states, and compact divided purpose rows. It invokes only
`profileConsents(profileId)`; it has no mutation, grant, retry timer, polling,
storage, URL, log, SSE, or current-clock behavior.

The component localizes all nine closed purpose labels and all six states. It labels
the latest authenticated decision, grant instant, and expiry separately. Missing
`updated_at: null` renders `No decision recorded` / `कोई निर्णय दर्ज नहीं है` and
never fabricates a current timestamp or says unavailable. A grant with null expiry
renders `Does not expire` / `समाप्ति तिथि नहीं है`. Server `display_text` is rendered
as a plain React text node; a hostile-looking image string remains text in the DOM.

Every opening performs an explicit load and closing clears data. Refresh clears the
previous rows before loading. A monotonically increasing request generation plus
captured client/profile/session revision fences late success and failure. Profile,
client, capability, session, logout, close and unmount invalidations clear protected
state. React Strict Mode effect replay is covered and remains usable.

`App` now treats `profileConsents` as an optional client method independent of the
existing mutation/lifecycle facade. The panel receives a client only when the exact
four methods exist, and receives read availability only from the exact
`/api/v1/profiles/{profile_id}/consents` read capability. Mutation paths and the
status event stream are irrelevant to this reader. The panel is inside each existing
profile card without changing profile lifecycle, authentication, navigation,
search, mutation, or cache ownership behavior.

The visual work deliberately stays in the established owner-console language:
existing Inter/system type, ink/surface/panel/teal/marigold/slate tokens, management
card structure, 44px native controls, visible focus, semantic text state, compact
rules, wrapping/min-width protection, 720px stacking, and forced-colors treatment.
There are no new fonts, assets, animation, gradients, or design-system primitives.

## Genuine RED evidence

### Component RED

Command from `apps/admin`:

```text
node node_modules/vitest/vitest.mjs run src/profile-consents.test.tsx --reporter=verbose
```

Intended failure before production component creation:

```text
FAIL src/profile-consents.test.tsx
Error: Failed to resolve import "./profile-consents"
Test Files 1 failed (1)
```

This was feature absence, not a passing mock. The test already specified exact
profile loading, aria/loading/ready states, English/Hindi state/date meanings,
failure/empty/refresh, close/reopen and refresh races, profile/client/session/logout/
unmount invalidation, and unsupported access.

The first attempted `./node_modules/.bin/vitest` command reported that the absent
`.bin` entry did not exist; that setup probe is not counted as RED. The existing
installed module's `vitest.mjs` entry was then used without installing anything.

### i18n RED

Command:

```text
node node_modules/vitest/vitest.mjs run src/i18n.test.ts --reporter=verbose
```

Intended catalog failure:

```text
FAIL provides truthful English and Hindi consent disclosure language
en.consents.heading: expected undefined to be 'Consent status'
Test Files 1 failed (1); Tests 1 failed | 5 passed (6)
```

### App integration RED

Command:

```text
node node_modules/vitest/vitest.mjs run src/app.test.tsx -t 'reads profile consent through the real facade' --reporter=verbose
```

Intended wiring failure:

```text
FAIL reads profile consent through the real facade and synthetic nonce transport without mutation or SSE capability
Unable to find role="button" and name "Show consent status"
Test Files 1 failed (1); Tests 1 failed | 74 skipped (75)
```

This test uses the real `createAdminApiClient`, actual proof/nonce request handling,
and a synthetic fetch transport. It does not mock `ProfileConsentPanel`.

### Strict Mode regression RED

After the minimal component was present, the new Strict Mode test genuinely exposed
effect-replay invalidation:

```text
node node_modules/vitest/vitest.mjs run src/profile-consents.test.tsx -t 'Strict Mode' --reporter=verbose
FAIL remains usable after React Strict Mode effect replay
Unable to find an element with the text: Face recognition
```

The component remained in `Loading consent status…`. The minimal fix re-established
the mounted flag on each effect setup while retaining cleanup generation fencing.

## GREEN and covering evidence

Final fresh commands were run in parallel only after Task 2 published the exact
`AdminApiClient.profileConsents` and generated-derived `ConsentListView` interface.

From `apps/admin`:

```text
node node_modules/vitest/vitest.mjs run src/profile-consents.test.tsx src/app.test.tsx src/i18n.test.ts --reporter=verbose
```

Result:

```text
Test Files 3 passed (3)
Tests 89 passed (89)
Duration 9.59s
exit 0
```

This covers component English/Hindi output, all state meanings, null/no-expiry date
semantics, plain-text server copy, native button/aria linkage, explicit empty/error/
refresh behavior, no unsupported invocation, Strict Mode, close/reopen and request
races, changed profile/client/session/logout/unmount, real App/facade/nonce GET,
malformed guarded response, real facade session loss, and the complete existing App
and i18n regression files.

Whole admin TypeScript:

```text
node node_modules/typescript/bin/tsc -p . --noEmit --pretty false
```

Result: no output, exit 0.

Scoped ESLint:

```text
node apps/admin/node_modules/eslint/bin/eslint.js --config apps/admin/eslint.config.js apps/admin/src/profile-consents.tsx apps/admin/src/profile-consents.test.tsx apps/admin/src/app.tsx apps/admin/src/app.test.tsx apps/admin/src/i18n.ts apps/admin/src/i18n.test.ts --max-warnings 0
```

Result: no output, exit 0.

Scoped whitespace check:

```text
git diff --check -- apps/admin/src/profile-consents.tsx apps/admin/src/profile-consents.test.tsx apps/admin/src/app.tsx apps/admin/src/app.test.tsx apps/admin/src/i18n.ts apps/admin/src/i18n.test.ts apps/admin/src/styles/global.css
```

Result: no output, exit 0.

Static CSS inspection found Task4's 44px controls, focus-visible rule,
`overflow-wrap: anywhere`, divided rows, 720px responsive section, and forced-colors
inclusions. This is static source evidence only, not browser/visual/VoiceOver proof.

## Frozen source hashes

```text
9d7ae0523434198766e7411511c766339c8cf9ec994d2a7e48598813ee50038e  apps/admin/src/profile-consents.tsx
8ee5858844f2f9db47cadf5576726d7b6a04355ef9ec6106766222edf260817d  apps/admin/src/profile-consents.test.tsx
8c100925a834b6ec57fb00928c43f0d71e5773cf8590810b68bc023525714e44  apps/admin/src/app.tsx
e1f5277f0736b7715a358cc44d3569751fa52f7a0c9d99a2563f188090dd81f8  apps/admin/src/app.test.tsx
b9730247bfaaa9cb8158a78d962d9a755c117db5b155d084bcb2e87e337721b1  apps/admin/src/i18n.ts
29c78b98d8dbad2fafed4516338468093dc9c5c13f74bb1f9be042ed6ddd73c4  apps/admin/src/i18n.test.ts
12e35a49097e4bc7e152694962256e2c030a73baad2263217dc9d2714ff93de6  apps/admin/src/styles/global.css
```

## Dependency limits, concerns and open gates

- Task 4 consumes the concurrently published Task 2 method and generated-derived
  return type without editing its client/guard/generated files. Task 2's own final
  static evidence/review was still pending when the interface was consumed; root
  must bind Task 4 acceptance to the reviewed Task 2 hashes, guard and facade.
- The Task 4 real-facade tests prove browser-client request/guard/session behavior
  with a synthetic nonce transport. They do not claim the Task 3 Python route or
  installed runtime is composed or accepted.
- No real browser, screenshot, 320px render, accessibility tree, VoiceOver, or visual
  inspection was permitted. Those remain explicit gates; this report claims only DOM
  semantics and static responsive/focus/wrapping rules.
- Full admin Vitest/build, combined backend, generated drift, mutation-schema check,
  baseline-aware packaging, independent review, and final acceptance remain root
  responsibilities. The focused Task 4 covering set and whole TypeScript/scoped lint
  are the only passing claims here.
- No warnings appeared in Task 4's final Vitest, TypeScript or ESLint outputs.

## Live handles and final state

No command session, test runner, listener, browser, server, fetch outside synthetic
fixtures, or physical/live handle remains open. No source changed after the hashes
above except this report. Task 4 is frozen for independent review; this is not root
acceptance or Phase 1 completion.
