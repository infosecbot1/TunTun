# Route group preparation — root source review, NOT execution release

2026-09-23. Budget writer still owns sole Python/SQL runtime; route production
implementation and future test imports/collection remain held pending budget
acceptance plus explicit exact-baseline release. Root owns the frozen draft now.

## Implementation contract

Brief78edd2a3ad7d04c9e0ca4114e5a50804f3ddc15af1b8248e4733e5da7ea97c4f
implements the adopted sealed-route/actual same-body adapter continuation design.
Independent review07a13dac FULL root-readd94aaf found C0/I1/M0: existing policy
captures route time before real budget creation, violating authentic accounting.
Root independently confirmed receipts.py constraint3d2441, then required a ONCE
post-reservation issuance/expiry capture plus genuine advancing-clock integration.
Reviewer's focused rereview5ab82e919d6fe48f033d5fc46f82411b28f1bbd159c3593a647d2e6d313f4562,
FULL root-read43f0c8, closes I1 with C0/I0/M0 at SOURCE-CONTRACT level only.
No native/accounting verifier weakening, automatic retry or public policy change.

## Test preparation

Original draft65d5841a (13functions/53source-counted cases) was fully read:
report2dd882 and all790lines ad8b3d/72a4dc/a1b0ef. Original reportb1062c36 and
patchfd9a3cad remain preserved. Root requested narrow truthful fixture corrections:
expiry can cause tentative INSERT then atomic rollback, actual bounded cleanup
and foreign-task drains, and publication rejection after rollback rather than
an impossible post-plan/answering setup.

Amendment report and entire before-to-after delta were root-readbe7675; all four
hashes verified. Final draft is14functions/52source-counted cases, ALL UNEXECUTED:

- module:2544a379d2dcd25e92e0dfd606cab606d168154bdba2aab4769b300878080a55;
- exact original before-image:65d5841a925b6fa1434b2b651269091c9d86a24156c3fee034edab296c583924;
- amendment report:dff6bbed2935af14242c71af1710a6e231333ddec718fe97898a5ebaec13829f;
- full-context delta:566fac8160582df003a69e44945ef9428198319cad36febe455c7c426b719219.

Temporary __test__=False prevents accidental test execution, NOT module imports.
Future writer must remove it after explicit release, establish intended collection,
capture this exact draft as before-image, adapt accepted genuine helpers, and
obtain genuine RED/GREEN. Missing methods/signatures and fixture failures are not
behavioral RED. No scope may be called green because guarded cases were omitted.
Runtime must still prove assertion-failure teardown and actual original outcomes.

Source preparation does not cover the mandatory route shell/policy/source-lifecycle
and predecessor0022/runtime/composition gates enumerated in the draft report and
brief. Full route/receipt/validation/terminal/cleanup/restart/workflow/owner/API/UI,
GateB and commissioning/soak/trial/release remain mandatory. All existing external,
Git/install/credential/device/cleanup/major-policy holds persist.
