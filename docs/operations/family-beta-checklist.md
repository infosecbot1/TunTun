# Phase 1 Family-Ready Private-Beta Checklist

This checklist is the release evidence procedure for the four-day household trial. It is not a
shortcut to ordinary family use. Run it only against the final frozen Phase 1 candidate after the
software acceptance and elapsed-soak tooling have been committed and independently reviewed.

## Non-negotiable boundary

- Keep the service on the approved home LAN. Do not expose an admin or media listener publicly.
- Use the exact installed candidate version, commit and artifact digest for every stage.
- Do not store raw audio, transcripts, prompts, model responses, faces or identifying screenshots
  in the trial packet. Only bounded counts, timings, pseudonymous subject IDs and envelope hashes
  belong in release evidence.
- A family review and the final P1R0 decision are high-risk owner actions. Each requires a fresh,
  action-bound passkey grant and a persisted receipt that the verifier can reopen.
- Biometrics personalize; they never authorize a review, consent, release or sensitive action.
- Children remain excluded unless the second-adult stage has passed, the owner has explicitly
  chosen a child trial, and a current guardian-consent receipt exists for every child.

## Before starting the clock

- [ ] The worktree is clean and the exact candidate commit is frozen.
- [ ] The installed artifact digest matches the signed release inventory and installed-state
      record.
- [ ] Security evidence, production acceptance and both required eight-hour soak runs pass for the
      same candidate. A latency exception, if needed, is signed and backed by a live persisted
      owner-passkey receipt.
- [ ] The owner can activate Privacy Shield, mute and stop locally without cloud availability.
- [ ] Identity-only gating is active; unknown speakers cannot create durable memory.
- [ ] Pending memory writes are queued for review and unknown-candidate storage is empty.
- [ ] The stage observation collector, installed-state collector, signer registry and distinct
      `family_stage`, `family_review` and `family_trial` signing services are configured.
- [ ] The owner has reviewed the known limitations and knows how to stop and report an incident.

Changing any candidate byte, dependency lock, model artifact, policy, prompt, installed service
row, signer registration or installed artifact after this point invalidates the affected elapsed
evidence and restarts the trial from the first invalidated stage.

## Stage 1 — owner, continuous 48 hours

- [ ] Record the trusted wall-clock and monotonic start together.
- [ ] Confirm `writes_queued_at_start`, `interaction_gated_identity_only` and
      `unknown_candidate_storage_absent` are all true.
- [ ] Run normal supervised adult use for at least 48 continuous hours.
- [ ] Stop immediately for any severity 0/1 event, privacy/stop failure, cross-profile leak,
      unapproved memory write, unsafe action or private-data finding.
- [ ] Close the observation with an ordered sample-chain digest and the unchanged installed
      artifact digest.
- [ ] Verify the signed owner-stage envelope before presenting any passkey prompt.
- [ ] Record an owner `proceed` review whose binding commits to the complete owner-stage envelope,
      candidate, decision and expiry. A `stop` decision ends the trial.

## Stage 2 — second adult, continuous 48 hours

- [ ] Start only after the owner review is signed and still live.
- [ ] Bind `prior_review_sha256` to the complete owner-review envelope.
- [ ] Run at least 48 continuous hours with the same zero-failure and safe-start requirements.
- [ ] Confirm the candidate, installed artifact and configuration did not drift.
- [ ] If no child trial is planned, retain the first owner review as the sole stage-transition
      review and proceed to aggregate verification.
- [ ] If a child trial is planned, verify the second-adult stage and record a second fresh owner
      `proceed` review bound to its complete envelope.

## Optional guarded child trial — continuous 1 hour

- [ ] Confirm a current guardian-consent receipt for each exact child/guardian pair, scoped to
      `private_beta_child_trial` and valid at the child-stage start.
- [ ] Bind `prior_review_sha256` to the complete second-adult review envelope.
- [ ] Keep an adult present. Search, actions and unsupervised memory remain disabled.
- [ ] Run for at least one continuous hour with the same zero-failure, safe-start, artifact and
      sample-chain requirements.
- [ ] Stop the child trial immediately on identity uncertainty, privacy uncertainty or unsafe
      content. Do not downgrade the gate or omit the failed interval.

## Aggregate and P1R0 decision

- [ ] Assemble exactly two adult stage envelopes in order, one or two matching owner reviews, and
      the optional child-stage envelope.
- [ ] Reopen every stage/review signature, every persisted owner-passkey receipt and every guardian
      consent receipt. The aggregate signer must not run if any semantic check fails.
- [ ] Verify that all complete envelope hashes, times, sample chains, candidate bindings and the
      installed artifact are exact and duplicate-free.
- [ ] Run the four-role release evidence gate over security, production acceptance, soak bundle and
      family trial.
- [ ] Only after that gate passes, offer the final owner P1R0 passkey ceremony. Reopen the newly
      persisted receipt before signing the P1R0 envelope.
- [ ] Record the owner decision and retain only the content-free canonical evidence packet.

## Mandatory restart or NO-GO conditions

Restart from the earliest affected stage—or record NO-GO—after candidate drift, an interrupted
minimum interval, wall/monotonic divergence beyond tolerance, signer or policy rotation, expired or
revoked authority, duplicate/transplanted evidence, an invalid guardian consent, nonzero prohibited
metric, missing sample-chain provenance, an installed-artifact mismatch, or an unreopenable receipt.
Never edit and re-sign an elapsed record to make it pass.
