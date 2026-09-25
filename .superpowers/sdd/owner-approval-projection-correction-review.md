# Projection corrective four-file review

**Spec: I1/I2 closed; M1 only partially closed (Minor follow-up).**
**Quality: Approved with the Minor test-fidelity follow-up below.**
No Critical/Important production finding. Full corrective checklist acceptance
should wait for the small M1 assertion correction and root's final gates.

Read complete brief, report, original review, preflight and all four complete
beforecopy-relative diffs. Fresh c511a7 hashes match root's exact47c2c491,
55bba23e,88bcbe24,8ae309a0 packet. Named unchanged checks were the actual signer
open/seal comparison behavior, test _verified/_verify helpers and source lifecycle
checks needed to judge the spies/positive fixtures. No imports/tests/SQL ran.

## I1 closed

C2 history.py:545–552 checks every non-null nested memory-draft key against exact
configured material AFTER real request opening. Shared _authenticate is called
by both full verification and authenticated selection, before relationship/ID
derivation; standalone memory, standalone intention and repeated unknown paired
keys cannot bypass it. Domain still closes algorithm/base64/key grammar.
New real-signer tests at verifier.py:1373–1434 parameterize both entry points and
all three cohorts, with valid known-key positives before unknown-key rejection.

Complete algorithm/key equality plus hmac.compare_digest is used for intended-stage
and decision/closure owning-request links (history.py:91–96,566,574,733–739).
Projection.py:113–123/163–169 uses the same complete comparison while remaining
keyless. Existing request revalidation establishes its helper input grammar.
No body load, purpose inference, private signer access, new key API or authority
expansion. Known-key matching is not independent draft-preimage/purpose proof.

Spy fidelity: verifier.py:1436–1486 delegates every call to original compare_digest.
It asserts the exact nested digest pair, not just some outer-auth call. Each exact
owning request digest is compared once by outer request authentication; requiring
at least2 occurrences separately for decision and closure proves the additional
link comparison on these fixtures. Subsequent seal_request used to obtain expected
digests signs but does not itself compare. Projection test installs its spy AFTER
_verified, so its exact nested pair cannot be satisfied by C2/outer authentication.

## I2 closed

Projection tests:316–356 use the real signed _verified/C2 path for approved
memory.approve/edit_approve/reject support against differing rejected/approved
underlying state, plus support at exact/just-after deadline while underlying has
a later deadline and remains pending. They assert one underlying result and its
own state/time. These are valid authenticated synthetic-history witnesses, not
actual mutation/provider proof; the report accurately limits that claim.

## M1 — no-extra/no-overlap assertion still does not inspect actual partition

`test_owner_approval_projection.py:600–646`: looping all registry actions through
actual projection now proves no supported action is omitted/misclassified. But
lines613–616 derive sensitive as registry-minus-test-sets and compare only those
test-local sets. They never inspect production _SENSITIVE_ACTIONS/_ACTION_COPY/
_REFERENCES. Adding `invented.action` to production _SENSITIVE_ACTIONS, or an
overlapping production special entry hidden by an earlier _summary branch,
would leave this regression green. Thus report's exhaustive no-extra/no-overlap
claim is stronger than its witness; current source still matches by inspection.

Small test-only correction: compare actual frozen production partition constants
to expected memory/special/sensitive sets, assert their disjointness and full
registry union, and compare _ACTION_COPY action→kind entries to expected special
kinds. Keep the existing actual projection loop. Tests may inspect these private
constants; production must not import current registry/policy. No new API needed.

## Evidence and limits

Author report records genuine unknown-key/spying RED, explicitly separates six
fixture identity-assertion mistakes from RED, then574pure pass and4Ruff/format,
2strict passes, all terminal. I did not duplicate them. Root fresh pure/SQL evidence
is separately owned/pending at review time. Selector/event storage/domain paths
are outside this packet and unchanged; no GET/writer/installation/Phase1 claim.

## M1 final closure — actual production partition parity

Bounded rereview read the complete current projection-test delta against its
preserved correction beforecopy and the actual projection/proposal constants
(read-only command857c51, exit0). The revised finite-partition test compares
_REFERENCES, _SENSITIVE_ACTIONS and exact _ACTION_COPY entries, proves the actual
sets disjoint, and compares their complete action-to-kind mapping with actual
proposals._APPROVAL_KINDS. The existing every-action real projection loop remains.
Extra entries, overlaps and incorrect special mappings are now observable;
these imports remain test-only. M1 is CLOSED; this supersedes the finding above.

Final component verdicts: **Spec Compliant; Quality Approved.** I1/I2/M1 are
closed, with no remaining findings in this corrective scope. Current test SHA256:
`cc97624cc863001773bda9b84919f1635e4116cdaa76bf32b327d52dbcb86620`.
Read-only hashes also confirm unchanged projection source
`88bcbe2446f28ddb4a4abc93ae74343825062edba6530df84a6dbb286a5e0961`
and C2 source `47c2c491cace2945f8576f7e150bff637ed9090f5dfad1362788b62e6c595fd3`.
Root reports scoped Ruff/format pass293185; fresh pure91532 and SQL28045 remain
pending in the latest supplied evidence. No tests were duplicated for this review;
this closure does not assert those gates passed or full endpoint acceptance.
