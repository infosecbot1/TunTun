# External guest ingress — independent applied-source review

2026-09-25. **No blocking applied-source finding.** Reviewed the 65,690-character external module at SHA-256 `00f266108c4a37753f8b3d6b4a9a24f53202575235386fc8f27396657a16fb6d`, before any helper/import retirement or final formatting. No Python/import/runtime/native/Git execution by this reviewer.

## Exact proposal/application checks

Read the original 15 bodies during the inventory, the complete grouped proposals, and current applied source. Independently compared the text of every complete decorated definition against both its grouped final proposal and the 15 Python blocks in `guest-external-complete-plan.md`: **all 15 match exactly**. Device matches GREEN, not the deliberately obsolete RED. Final grouping is seven ingress definitions/16 cases, five stop definitions/seven cases, two clock definitions/two cases and one device definition/two cases: 15 definitions/27 cases, no added matrix.

Text checks find 15 canonical tracked awaits, zero `_build_sql_identity_container(` calls, zero migrated-engine/raw-engine begin/connect references, and zero local `aclose()` calls. The shared legacy builder import still exists at this review snapshot; removal/retirement requires its separate reference audit and is not included in this verdict.

## Device GREEN and clock two

Applied device GREEN preserves the real revoked row and its session, omits only the impossible session referencing the missing device, and keeps the exact signed event/session UUID, sequence error and global zero-receipt assertions. Added canonical scalar checks require foreign keys on and generated device/session counts 1/1 or 0/0. The actual ingress path has no SQL session lookup before its first conditional device UPDATE. No constraint weakening, unrelated target device, broader exception allowance or fake successful verification appears.

Both clock tests have the exact reviewed test-local `SimpleNamespace` adapter forwarding keyword seconds to positional `case.clock.advance(seconds)`. This creates no independent clock and modifies no production clock/service/helper. The same fixture clock drives the real ceremony's trusted issue/accept sampling. The 121-second failure remains first STT open at initial issue time with no receipts; challenge offsets 0/31/60 and receipt offsets 31/60/60 remain exact. All original SQL/response/purpose assertions survive.

The resolver-delay ingress test separately retains its original `_MutableClock`, actual scheduling yield and 31-second advance shared by resolver/session. Other signed ingress and all stop tests retain the helper's original `_Clock(now)` snapshot, without a false clock-object identity claim.

## Stop five and remaining ingress seven

The five stop definitions match the independently reviewed stop proposal exactly: no-sink unsupported wake/stop order, sink-present wake denial, complete positive `StopSignal` equality, real signal drained before replay, queue/receipt/sequence absence before each of three invalid-input retries, and actual retry event-ID signal all remain. Real signature/HMAC checks lead to real atomic persistent sequence commit before real queue publication. No signal, authorization or receipt success is fabricated.

The other seven retain signed positive event fields/challenge linkage, literal global `subject_count == 0`, generic-handler zero calls, resolver freshness and forward-gap zero state, exact three-purpose presentation/response ordering, all ten forgery labels, both presentation replay errors and the one persisted receipt, and the partial-ceremony exact accepted-STT-only lists. Oversize still exits its exercise after its own zero-count read rather than adding the other nine mutations' challenge-denial path. Partial success retains separate real service commits; no encompassing transaction rolls it back.

## Shared custody and data boundary

All setup SQL uses canonical committed originals, readbacks use canonical rollback readers, and real service/ingress originals execute sequentially inside each single tracked exercise. The synchronous callbacks either assert on scalar results and return `None`, or materialize exact built-in dictionaries/lists/tuples/strings/integers inside the worker. No SQLAlchemy Row/RowMapping, generator, cursor, handler, signal, clock or port crosses `run_sync`. All exercises return `None`; fixture teardown remains sole native-resource owner.

The module's signing, scripted socket/key resolver, real session receive loop/ingress/store/stop queue helpers remain the intended paths, not replacements with synthetic successful validators. No new engine/factory/reopen/family scope/grant/qualification is present. Synthetic pairing/device/TLS inputs and the signed `physical_input` test label are not proof of live Reachy, installed pairing, attended activity or production-home operation.

ROOT reports full-source reconstruction from the saved baseline plus 15 replacements/scaffolding; this reviewer independently verified all 15 replacement texts. A saved pre-edit baseline path was requested to additionally byte-check the shared helper prefix; until that separate comparison is recorded, helper-byte identity rests on ROOT's reconstruction evidence plus this source inspection, not a claimed independent byte comparison.

## Runtime evidence boundary

ROOT reports device RED 1 pass/1 FK setup failure (`5b14a1`), device GREEN two passes (`d3fec4`), clock GREEN two passes (`9b8936`) and first signed-positive pass (`79a714`). These are attributed reports, not execution by this reviewer or evidence-audit findings. The 27-case selection was running when this review began; no terminal all-27 result is claimed here. Final formatting/retirement successors, selected runtime terminal/cleanup and source pins require their own records. No broader/full-goal acceptance follows from this applied-source review.

## Final source successor and independent helper-byte comparison

After ROOT's retirement/formatting notification, independently extracted the fenced original Python source from `guest-external-original-source.md`. It has exactly 59,714 characters and its streamed SHA-256 is `1506ba8b5314d018f0b71d242192d31bfa1674b4121498fcad3dcdea64e04b67`, matching the original inventory baseline.

The final external module has 65,633 characters and SHA-256 `527fda79a5811745a6b0ec1733b4ff5a4773889d394d16122ea84b2d8a499d47`. Its complete pre-test prefix is **byte-for-byte equal** to the original prefix after only four reviewed textual changes: `SimpleNamespace` import, canonical-helper import, fixture-plugin declaration, and removal of the retired `_build_sql_identity_container` import. This independently proves that every external signing/frame/session/socket/resolver/clock/stop helper body in that prefix is unchanged, rather than merely relying on ROOT's reconstruction report.

Repeated comparison against the complete final plan finds fourteen definitions exactly identical. Device GREEN differs only by formatting the added device/session-count assertion onto one line; allowing that one exact whitespace-only rewrite makes the fifteenth definition identical too. Additionally reconstructed the **entire** final external source from the original source, those 15 final blocks and the four import/scaffolding changes: exact equality, including inter-definition material and trailing source. No unreviewed external helper or neighboring source edit is hidden by the per-definition comparison.

The companion profile module currently has 98,449 characters and SHA-256 `1f11b2f028feba6387f5ea4b70d30d86bccdc4074aea409dbb599f6d8e528046`. Read the independent retirement review and inspected its actual deletion boundary: `_build_sql_uow_factory` and `_PresentationSource` remain, the intervening retired full-identity builder is gone, and only its two unused dependency imports were removed while live base-factory/key imports remain. Fresh Python-source search across `tests`, `apps`, `packages` and `scripts` finds no `_build_sql_identity_container` references. Full-profile before/after byte reconstruction remains ROOT's separately recorded evidence; the provided original fenced snapshot is for the external module, not the profile module, so this reviewer does not claim an independent full-profile baseline comparison.

ROOT reports all 27 external cases passed (`f06967`, 18.01 seconds) before the formatting successor; final 64 was running at this follow-up. Those remain attributed execution reports, not a final evidence audit by this source reviewer. The source findings above supersede the earlier pending-prefix comparison and pre-retirement snapshot caveats, while leaving runtime/cleanup, final 64 evidence and broader completion claims separately scoped.
