# Repository mutation v1 — root review adjudication

2026-09-23. NOT accepted. Full independent review74498da32fd76a9b1f86fd9475eb90fafc8b71191ac80752b99832ee359c75fb
was read in771a2e and hash-checked26423c: C0/I1/M0, needs fixes.
Root also read actual start/transition and accepted household/index/selector
helpers (a21cfa,0fa4c7), actual admission code37d1d6 and the full author report.

I1 is accepted as an in-scope implementation defect. Fresh start must not
allocate after a missing/behind retained-new watermark or an orphan retained
active operation. Its current helper omits those checks while the existing
selector and _validate_index_owner enforce them. No Git/schema/authority change
or new policy is needed to reuse those bounded proof checks before INSERT.

Author may correct only after exact full persistence35061 is observed terminal.
Preserve v1 patch9ea2acc2/manifestedc56619 and v1 snapshots/report. Add genuine
negative REDs for absent watermark, lagging watermark with sequence collision,
and sufficient watermark plus active retained/no-current. Use actual owner/UoW,
immediate no-write and post-rollback assertions; no forged positive terminal.
Correct using existing bounded materializing reads, owner/source verification,
no watermark repair/deletion/reset or broad historical source scan. Publish
explicit correction delta and corrected freeze; run full affected suites and
same-reviewer re-review. Root acceptance/fresh verification follows separately.

Reused HH/turn is a real admission possibility but is not independently a second
v1 defect merely because earlier operation sources coexist. The contract is
operation-scoped; do not invent durable turn uniqueness or claim turn-wide
absence. Existing receipt-by-turn collision is separately a concrete new-row
read-integrity rejection, since _prove always reads that key.
Keep a mandatory production integration test: genuine prior route/reservation
without receipt, install, actual coordinator/session readmission of same turn,
then new owner start/decision and real source writes; include reservation-only
history. Prove no adoption/misattribution/resurrection of old source/accounting
or incorrect lifecycle reconciliation. No production zero-cost assurance until
actual mandatory coupling proves the new operation's source absence/creation.

Author still solely owns Python/SQL runtime; all reviewers/root SOURCE-ONLY.
No production/full Task3/Phase1/home/release acceptance. All existing holds and
mandatory financial/terminal/replay/lifecycle/recovery/composition gates persist.
