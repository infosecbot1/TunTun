# Route writer brief — focused I1 source rereview

2026-09-23. Reviewed amended brief SHA-256
`78edd2a3ad7d04c9e0ca4114e5a50804f3ddc15af1b8248e4733e5da7ea97c4f`.
**Open findings: Critical 0 / Important 0 / Minor 0. I1 closed at brief level.**

Lines 133–143 now explicitly require one trusted `_decision_time()` capture after
the genuine allowed reservation acknowledgment and result/binding validation,
before route construction. Issuance and the existing 30-second expiry derive
from that capture; sealed continuation retains both without replacement. This
addresses `receipts.py:368–369`'s actual
`reservation.created_at <= route.issued_at <= verifier_now` requirement.
The added advancing-clock genuine policy+budget+adapter case covers successful
first bind and retained timestamps through real same-token rollback continuation.
The paragraph preserves the original consent/provider/citation snapshot and
source-time inversion, future-time and live-expiry rejection.

No contradiction was introduced with historical committed verification
(99–103,115–122), truthful denial handling (145–150), or the existing abandonment
and workflow failure boundaries (152–161). The resolution at 201–208 accurately
records the narrow source finding and its correction without claiming runtime or
implementation acceptance. No additional correction is recommended.

This focused source-only rereview inspected the added paragraphs/resolution and
their adjacent controlling requirements. It did not repeat the full original
review, run Python/SQL/imports/collection/statics, or edit production/tests/the
brief. No children or external operations. Original report remains unchanged at
SHA-256 `07a13dac714800a29404d79370a27a429ecfcaf8f627c315b1eef03b1f3e941b`.
Only this new report was written. Runtime, release, fresh-hash and full objective
acceptance obligations remain with root and the separately authorized owners.
