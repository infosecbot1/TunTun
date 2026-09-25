# Enrolled-face templates review v2 — approved

Reviewer: /root/enrolled_face_templates_review. Spec Compliance Approved;
Task Quality Approved. No Critical or Important findings remain.
All production files remain unchanged from reviewed v1.

Resolved required acceptance cases in
tests/integration/storage/test_enrolled_face_templates.py:

- :467 real ConsentService sees no current FACE receipt; reader translates that
  specific current_consent_required denial.
- :501 newer HMAC-valid FACE receipt updates current membership and is accepted by
  the real service, but reader rejects the old enrollment/template linkage.
- :686 shorter consent deadline allows revalidation before expiry with original
  observation/deadline, then rejects at exact half-open expiry.
- :715 shorter template deadline proves equivalent nonrenewal/exact expiry behavior.

Reviewer found the tests distinguish real missing consent, valid replacement and
snapshot expiry. The shared expiry-signing helper removes duplication without
weakening assertions. Supplied fix evidence:4 focused cases and87 combined tests
passed plus scoped static checks. Reviewer read the delta without suite reruns.

Minor inherited finding: pre-existing LangChainPendingDeprecationWarning remains
reported and unsuppressed, nonblocking for this prerequisite. Keep the dependency
maintenance item available for eventual whole-branch review.

Controller cross-task resolution: later fresh-time consumption, matching, trusted
frame/liveness association, persona handoff, physical/model acceptance and activation
remain unfinished and are not inferred from this approval. Production remains
blocked_owner_acceptance. The reader deliberately preserves the original deadline;
future consumers must recheck fresh time after awaits and before use.

Root broad final verification was still running when the reviewer approved v2.
Final result and source-stability evidence are recorded in the prerequisite
checkpoint and enrolled-face-root-evidence.md once the run completes.
