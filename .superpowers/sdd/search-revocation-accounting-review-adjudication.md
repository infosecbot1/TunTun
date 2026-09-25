# Accounting review adjudication — 2026-09-23

Root accepts both Important findings in independent review
`aa3458859c4189ff018d341a14238d6dbd6016a523b875b21eddd549d9e5b133`.
This is a bounded correctness correction, not new pricing, release, retention,
or audit policy. Original frozen diff `c03051cc` must remain unchanged.

Root read the full review (651867), the actual first-finalization branches
(2ed2af), guard settlement/release verification (e90750), terminal-settlement
verification (b05756), and the implementation obligations (316bb5).

1. The route-to-call check does not establish the call-to-reservation tuple.
   The genuine conservative writer authenticates reservation pricing, but its
   non-success path can mutate a coherent corrupt call/route pair without
   checking request/provider/model/category against the reservation. Ordinary
   SQL foreign keys prevent normal creation of this state, not legacy/corrupt
   source recovery. Enforce the full tuple before any mutation in the shared
   authenticated writer. Add a real corrupted-source RED then GREEN regression
   proving unchanged call, reservation, ledger, route and marker on rejection.
   Use existing test-only corruption techniques, never weaken production FKs.
2. Initial claim_begun release does not authenticate pricing, while replay does.
   Authenticate through a narrow guard/source-domain seam before initial
   release; preserve no-charge release semantics. Carry exact evidence reason
   and request to the existing rollback-then-detached-freeze owner. Add genuine
   damaged-pricing first-attempt RED then GREEN with no source/accounting
   mutation and verified freeze after rollback, including bound ownership.

Same accounting author owns implementation, focused regressions, and the sole
Python/SQL lane. Complete or deliberately drain the known live test process
before changing its inputs. Implement/test findings individually, then rerun
affected combined gates. Keep source corrections in a separate review delta;
retain immutable originals. No Git, installed, network, provider, hardware,
dependency-install or major-policy authority is added.

A disjoint source-only test preparation may cover authentic successful terminal
replay (exact usage and conservative receipt), tampered receipt/binding rejection,
and stable historical proof after unrelated monthly totals change. Its test
file stays separate from the author's accounting regression file and is not
executed until explicit handback to the sole runtime owner. Absence of these
tests alone is not asserted to be another implementation defect.

## Provenance and verification status

Root's preceding exact-diff audit compared all 35 exact changed-file sections
against captured original copies and current files: 35 matched, zero failures.
This is a source provenance check, not behavioral acceptance. The optional older
identity_support comparison was intentionally excluded. Detailed path mapping
is in the companion frozen-diff audit record.

Root rechecked original diff and review hashes (f8d46d). The two omitted ordinary
test baselines were reconstructed by the author and root independently verified
their exact accepted hashes (f8d46d): receipts `2a503bf2`, revocation `034ef7a6`.
Their final supplemental diff remains pending. No exact dirty-before copy of
identity_support exists; its explicitly older reference is
`.superpowers/sdd/owner-approval-final-corrections-before/tests/identity_support.py`
(`d2dc227633bff1697412923869fece1e9fbbae7150009b3b18e65bad7fbc9094`).
Do not relabel that reference as an exact task baseline.

Latest author runtime report: ordinary four-module gate terminal chunk30fa4b,
49 passed/1 warning/exit0 in11.49s; A-slice session88348 live past31% with no
failure output at that observation. Root did not run or independently verify
these gates. Revalidate current owner/handle before runtime actions.
HEADf779ee8 and empty index independently rechecked316bb5.

Accounting is NOT accepted. Profile cleanup brief remains unreleased, and full
Phase1 remains active with unchanged completion requirements and holds.
