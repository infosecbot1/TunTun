# Accounting repair — root in-flight source notes

2026-09-23. These are source observations of an actively edited implementation,
not final review findings or runtime proof. Author retains runtime and has been
notified. Do not accept/reject the finished task from these notes without reading
the frozen result and its regression evidence.

1. Root caught an intermediate optional unavailable-settlement placeholder.
   Author agreed to remove it. The approved replacement is an immutable base/
   accounting facade split, one actual production guard, and a separate real
   services-only identity composition for release/security tools that have no
   budget catalog/limit inputs. See current implementation brief e0a24759.
2. Source14d68d/dc679c showed all terminal calls routed directly into settled
   verification. Author must distinguish legitimate released/finished/cancelled
   proven-unsent replay from settled replay, and legitimate finished calls whose
   reservations are still reserved/sent from already-settled rows. Root requested
   actual RED/proof for both lifecycle cases; no runtime claim yet.
3. Source199d04/e0e7db showed the retained legacy budget-reservation port rolling
   back a quarantine exception without the main provider port's post-exit freeze
   action. Author must retain authentic outer-owner quarantine behavior if this
   adapter remains. The bound-facade handler's post-exit freeze call must represent
   explicit detached guard authority, not use of a closed transaction facade.
4. Current sourcee9815f/d3c48a: first claim_begun unsent release checks the
   reservation state/version/phase/outcome and call ID/phase/usage, but does not
   compare reservation request/provider/model/category with the route-bound
   call or check preexisting charged/ledger state. The later released replay
   verifier is stronger. Root requested an authentic narrowly corrupted
   reservation-request counterexample and repair if confirmed, not a claimed
   runtime failure. Current bound handler still calls facade.freeze after exit;
   the prior explicit detached-authority obligation remains for final review.

Latest owner response: full identity38359 was deliberately drained, terminal
exit2/12pass/1warning/KeyboardInterrupt; fake worker fallback caused the stop.
Owner reports authentic initial-release charge RED and focused binding/charge/
released-replay GREEN, plus direct worker and bound outer-owner quarantine GREEN.
Root read corrected sourcebaea5c/2e593d: handler now requires direct authority,
and initial release compares request/provider/model/category, rejects preexisting
charge/settlement/reconciliation fields and nonzero ledger before mutation.
These notes do not replace final frozen report/diff and independent verification.

Parallel source-only caller slices A/B have 12 disjoint existing test paths each.
Primary author must include their frozen changes in the combined runtime and
independent review package. Root examined six extra factory-only paths in
eeb91a/dcd23f; these directly construct owner authentication/readers, local
presence, or guest-session services, not the full identity worker container, so
they need no mechanical guard injection under the approved split.

No root Python, pytest, SQL, or static Python runtime was used in these checks.
All historical root handles are terminal; the accounting author owns the only
runtime lane. No Git/external/installed/live scope change.
