# Partial-entry and SQL containment: independent frozen source review

Spec: PASS (source gate). Quality: PASS (source gate). No actionable source finding was identified. These verdicts cover the frozen four-path implementation against the three released binding briefs. New partial1/SQL7 native qualification remains PENDING; this review does not accept repaired-child behavior, 72 passing nodes, successful native cleanup, or broader release readiness.

## Scope and witnesses

Read the released ROOT, partial, and SQL briefs, ROOT implementation report, both worker reports, and independent plan review. Read the complete 965-line four-path patch once as the changed-code view, in consecutive ranges 1–330, 331–650, and 651–965. Also read the original partial body and original SQL stage/helper/body region from the frozen beforeimage, the entire text-only reconstruction script, and the unchanged lifetime runner to resolve the specific callback-boundary/context-key risk. No changed source needed a second read. Production feasibility findings from independent plan review remain attributed to that review; no broad production crawl was performed.

Independently computed hashes match the supplied frozen witnesses:

| Artifact | SHA-256 |
| --- | --- |
| Four-path patch | `26334f34cb82ef6a47396b496cea3ec6348f8a33f382e6b394e5a045005d3d47` |
| Caller | `234265dec686be50c6c0e8e6c5cda53caf52a792e42f356ca2f5afed5b1d1b8a` |
| Partial probe | `f66852e072ed4d297e5d8568c01c5eca26376d8896d734a12715d8e5aac9425e` |
| SQL probe | `b7fdc4b32e238a6e93693079cfa893f5dcde33269bb6935d590244205c307229` |
| Rollback helper | `aa4d5578284d11deb8bdddac6b0fc4ef4592bd93c928caf578b6be5d7903dc29` |
| Reconstruction script | `a9b5af73c0314909e1ceed31937c12b25deefa61c847e7789123a978728517dd` |
| Original and reconstructed caller, each | `04e55f967d671e0b753fb8c7b8f786984ca391331b0f3f9b6f5e2e49d87a2289` |
| Current 57-path manifest | `dd7d6c7fb3e8b0aa3473df76e54dd8a538baaec9ce9ded35f4248aa1297c64e0` |

The reconstructed file is 49,572 bytes. All 57 current manifest entries independently hash-check OK. Shared lifetime `ab8d24532376da0b05bebf18c98dee5a628cd071515c680ca8f2f02e1a0615e4`, accepted factory `1d7bbe61af01383c0f4a29f6f8cdb13559d2b8029819266f93a635366333f537`, and accepted constructor `abbf6ba6f84a864c27dfaf2d6de6a823428d69fc0e8ad8aaba38d288198a0b74` independently match their immutable witnesses. ROOT's protected-production comparison and final Ruff/format results are supplied evidence, not commands rerun by this reviewer.

## Spec assessment

The caller change has exactly the planned scope: two launcher imports, two public wrappers, preserved seven-stage decorator adjacency/order, two extracted private bodies with default `capture_evidence=None`, the scoped guarded checkpoints, and the optional install/drop keyword seams. Existing statements and their ordering are preserved, including original assertions, partial callbacks, recovery await, restore/resume finally, SQL consume/install/drop commits, SQL error listener try/finally, and both snapshot equality assertions. All new dictionary reads/writes in caller/helper instrumentation are guarded. The None path continues to execute the original operations without requiring the evidence dictionary.

The inverse is legitimate preservation evidence. It receives current text, strips only evidence guards within four named regions with required counts 5/1/1/6, removes the exact new imports/wrappers, restores the two headers/context calls, and reverses optional SQL signatures/calls. It retains the remaining actual source text. It does not read the beforeimage, substitute expected whole bodies, or reconstruct UNKNOWN from a template. Each literal replacement must be unique. Combined with the complete diff review and matching whole reconstructed-file hash, this supports preservation of all original caller text, including UNKNOWN and accepted factory/constructor bodies. The reconstruction was executed by ROOT; this reviewer read its mechanism and hashed the retained output without executing it.

The common helper is mandatory in both domain validators and returns its fixed twelve reference keys only after strict checks. Its input state also has the exact twelve keys supplied by the unchanged lifetime runner. The lifecycle original must be the one actual AsyncUnitOfWork with the same nonzero transaction UUID, affirmative `rolled_back` outcome, completed native exit/release, released factory ownership/lock, actual cleanup result/error/settlement identities, rollback acknowledgment, preserved cursor/source state, and failed cleanup record. Historical inventory checks allowing committed or rolled-back setup items do not widen the lifecycle original's required outcome. There is no configurable acceptance branch or exception allowlist.

The partial suffix runs after those common checks. It validates the actual first-enter/first-exit failures, saved genuine methods and restored methods, the real pending-owner probe, immutable active-state snapshot before pause, body-side paused state before restoration, unfinished settlement and retained ownership/lock at that time, and the single actual recovery tuple in the cleanup owner. The original saved `aclose` performs recovery after resume; the instrumentation adds no recovery action or task. The retained native reference must end closed/inactive with the same UUID and affirmative rollback. Completion is recorded only after the original assertions, native patch restoration, and snapshot comparison.

The SQL suffix preserves all seven original trigger/tag/statement mappings. Consume, install, and drop observations occur after their original awaited contexts exit. The validator requires exactly those three roles in order, distinct genuine originals and nonzero UUIDs, committed complete outcomes, full release, and no overlap with the lifecycle or capture inventories. These are direct transactions, not a replacement exhaustive inventory; original snapshot UoWs remain unchanged. Listener installation is observed, removal is observed inside the original finally, and actual absence is checked again at each domain invocation. The single real error tuple still carries the matching SQL fragment/tag and a distinct worker-thread identity. Body completion remains after the original awaited trigger drop. SQL historical bound/claimed/sealed/capture flags retain the distinct SQL requirements; the partial path requires their opposite where specified.

## Quality and boundary assessment

The unchanged lifetime runner invokes the full domain predicate before inserting actual cleanup task/C into custody, after the real manager failure, and after the real database-finalizer refusal. Both suffixes are therefore mandatory at every required boundary. Its twelve-key state matches the helper exactly. Native imports remain lazy in the new probes/helper; parent imports introduce no native initialization. The adapters use the original launcher and retained-root interface without a runner clone, alternate factory/constructor observer, fake native proof, replay, added SQL query, or suppressed failure.

The callback runs before the actual saved close; the unchanged failed-close checks require exact M/cause, actual manager/barrier identities, task/error ordering, held roots and blocked coordinator state. The actual database `__aexit__` remains outside the manager-error catch and must refuse with the actual first cleanup primary. This establishes that the source requires those facts, not that they have occurred in the repaired children. Unchanged child bounds remain 40-second communicate and 5-second reap. ROOT retains runtime authority and the released group bounds/concurrency constraints.

No additional production read was necessary: the changed-code review exposed no new concrete conflict with the production facts already independently checked at the plan gate. ROOT's style-only blank-line changes and formatting do not alter the reviewed behavior. Worker preformat hashes are correctly superseded by the frozen hashes above.

## Remaining gate and authority

The supplied RED partial1 `9ab6e6ec` and SQL7 `873b7ba0` interpretations remain attributed to ROOT's complete baseline inspection. They establish original-body/harness completion and manager failure, not repaired predicates, C-first custody, repaired child exit, or actual first-C database refusal. ROOT must now perform bounded qualification and the subsequent independent source/evidence gate before any 72-node acceptance claim. UNKNOWN remains outside the eight-node change and qualification group.

Only this report was written with apply_patch. This reviewer performed reads and hashes only: no Python imports/execution, tests, collection, lint, formatting, reconstruction execution, Git, install, network, native/installed-database, robot, VPN, or deletion actions. No source changes, home/physical acceptance, Phase1, Gate B/D, or release-completion claim is made.
