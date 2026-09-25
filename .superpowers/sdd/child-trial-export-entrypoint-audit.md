# Child-trial receipt export entrypoint — read-only follow-up map

The accepted storage repair and in-progress verifier lifetime repair do not complete the release ceremony's named receipt-export command.

Verified source facts:
- docs/superpowers/plans/2026-08-27-tuntun-phase1-release-execution.md:8371 names `tuntunctl consent export-release-trial-receipts --purpose private_beta_child_trial --output ...`.
- apps/core/src/tuntun_core/cli/main.py:75-90 registers no consent group. The commands directory has no consent module. A source search found the named export command only in the release plan.
- scripts/record_family_stage.py:1235-1264 consumes canonical JSON at most64KiB with exactly schema_version, purpose, candidate_version, candidate_commit and children. Schema is tuntun.release-child-trial-consents.v1; purpose is private_beta_child_trial. Candidate fields must equal the stage invocation, and the entire ordered children list must equal observation children.
- Child elements contain exactly child_subject_id, guardian_subject_id, guardian_consent_receipt_id. _valid_child_consents at:508 caps16 and rejects zero/equal/duplicate identities. Aggregate verification later reopens current durable authority; the export is not itself a substitute for live consent.
- Existing audit/authority CLI commands can enter installed runtime/Keychain operations. They are not a ready consent-export identity/authorization adapter and must not be invoked just to fill this gap.

Next implementation boundary is not specified by the named command alone: establish the authoritative current candidate source, explicit enrolled-child selection/order, reader authorization/household scope and how the CLI obtains its owned live SQLCipher consent runtime. The shown release command has no candidate or child-selection flags, so adding required flags or inferring children from all profiles would change its public contract. Reuse existing bounded canonical/private-output patterns once those inputs are fixed.

No CLI, schema, actor policy, candidate authority or output file was implemented by this audit. No command entered installed runtime, read real secrets/databases or activated a release. This map prevents mistaking durable storage + verifier reuse for completion of the separate export entrypoint.
