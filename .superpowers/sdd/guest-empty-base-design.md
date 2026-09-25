# Empty-subject guest fixture design — 2026-09-25

## Scope and decision

Continue the approved async repair using a small internal fixture selection, not a production or ownership architecture change. The existing issued_install/lockout_case remains the sole genuine resource custodian. Add guest_identity_base before canonical owner seeding and before any recovery qualification. The exact existing accounting factory, full identity builder, bound ClosedEnrollmentAuthority, original tracking and common finally remain in use.

A seeded identity_base would change two original global subject_count == 0 assertions. Replacing them with 1, filtering the owner away, or deleting a seeded owner would weaken/change the original scenario. A separate new engine/factory or borrowed/no-op-close wrapper would violate custody constraints. Therefore select the same accepted lifetime at its actual pre-subject state: skip only _seed_lockout_owner for this explicit request, normalize its phase, compose real identity before first original, and yield guest-only fields. The original consumer assertions verify empty subjects and original guest counts. All other phases remain byte-preserved except the necessary explicit conditional around their unchanged seed call.

## Contract

The view exposes phase, identity, services, factory, keys, clock, custody, layout and snapshot. It exposes no household_id, owner_subject_id, enrolled fence, canonical credential or family qualification. Each migrated guest test creates its original household/device/session/presentations. Literal zero-subject assertions and global guest table counts remain unchanged. Authority binding is not family-scope entry or permission to mutate family state.

Implementation refinement: keep yield before the first original, as in the minimal reviewed three-hunk fixture proposal, instead of adding a fixture read. The two original literal zero-subject assertions and original global guest counts supply the runtime state oracle. This preserves registration ordering without adding a baseline original. The exact bound authority and budget guard remain composed, not exposed as new consumer capabilities.

Source audit: installation _dispatch initializes eligible signed genesis without domain owner rows; _seed_lockout_owner alone inserts the SQL owner context. The full builder registers real facades/signals and metadata-reads; authority construction binds exact factory/layout but does not acquire a family mutation scope. Common close_custody requires actual originals/factory/engine closure and observation; it does not require a seeded SQL owner. No new native lifetime or production policy is introduced.

## Verification boundary

Test-first migrate only the original signed-positive case to the unsupported view and record its phase assertion as a fixture-selection RED, not a product regression. Apply the reviewed fixture branch and rerun the same exact case GREEN. Then migrate the other nine originals with preserved cryptographic/service/assertion order. Final exact ten plus previously accepted 27 controls, focused Ruff/format, independent review, source preservation and hashes. Runtime remains ROOT-only, native-alone, existing venv, 180-second process-group supervisor, 512 MiB floor, no bytecode/cache, unique temporary basetemp. No broad legacy module runs.

No Git writes, install/network/listeners/installed database/credentials/native authentication/VPN/robot/manual cleanup/quarantine clearing. No home readiness or full delivery acceptance follows from this isolated fixture/test slice. Shared guest helper remains required by 15 external signed-ingress consumers even after these ten local calls are migrated.
