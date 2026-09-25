### Task 5: Independent EN/HI budget and provider cards

**Files:**
- Modify: `apps/admin/src/app.tsx`, `apps/admin/src/app.test.tsx`, `apps/admin/src/i18n.ts`, `apps/admin/src/i18n.test.ts`.
- Create: `apps/admin/src/provider-budget-cards.tsx` for read-only evidence rendering; keep mutation orchestration in App.
- Modify fixture only: `tests/e2e/providers-budget.spec.ts` to consume new GET models; preserve mutation assertions, no browser launch.
- Modify fixture/reference only: `tests/e2e/admin-a11y-localization.spec.ts` and its `reference-owner-route-states-chromium-darwin.txt` snapshot; prove changed text/disabled controls using actual App in jsdom, no browser acceptance claim.
- Create: `tests/unit/admin/provider-budget-fixtures.ts` for shared complete DTO fixtures.

**Interfaces:** consume Task 2's generated GET types and existing mutation facade.
No generated/client/backend edits. Reuse management-card/detail-grid/state-pill.

- [ ] Write failing UI tests: budget failure does not hide valid providers;
  provider failure does not hide valid budget; unknown total is never SGD0; known
  floor with unknown liability has explicit copy; malformed freeze remains stopped;
  all three actual route price digests/versions and FX render; Hindi maps every
  visible state; OpenAI has no enable toggle; configured Qwen toggle still obeys
  capability gating. Add observation versus absent last-change assertions.
- [ ] Run Vitest RED, then separate ResourceMessage/ready guards for each section.
  Use typed localized state maps, no raw English enum output. Show recorded
  amounts, freeze, uncertainty, configuration/activation and non-live-health
  disclaimer; keep existing budget/review mutation flow unchanged.
- [ ] Run full admin Vitest, tsc noEmit, ESLint, and Vite build into a new private
  temporary directory (no dev server). Report/review; no actual browser claim.

## Integration and completion

- [ ] Root checks every task's frozen hashes and original dirty-path preservation.
- [ ] Root runs one combined backend selection spanning new assessment/contracts/
  SQL/HTTP/composition plus existing provider/budget/guest PTT; full admin tests,
  typing/lint/build and both generator drift checks. Retain diagnostics honestly.
- [ ] Independent final review of the complete incremental package; resolve all
  Critical/Important findings in one owned fix wave and rerun covering tests.
- [ ] Close only this increment's checkboxes, checkpoint and remaining-work ledger;
  leave full Phase 1 goal active. No commit/merge/cleanup/deploy.
