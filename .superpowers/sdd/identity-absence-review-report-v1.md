# Identity absence review v1

Reviewer: /root/identity_absence_review. Spec Issues / Task Quality Needs Fixes.
No Critical issues. Three Important findings:

1. test_identity_negative_reachability.py:53-64 reconstructs offline registry with
   handwritten no_match and lacks a positive read-only partition control. Inspect
   actual _REGISTERED_INTENTS and verify a known member in every partition; verify
   no_match through that actual inventory. Outside-diff source verified at
   offline/actions.py:49-73 and executable dispatch at :724-736.
2. :123-129 slash-to-dot and hyphen-to-underscore normalization misses hyphen-form
   dotted discriminator spellings. Candidate path exclusion is too narrow. Normalize
   separators consistently and reject singular/plural candidate route segments.
3. :78-88 guest_receipt and action_draft schemas need their own stable positive
   property/discriminator controls so an empty/wrong schema cannot pass.

Strengths: current actual actions/contracts/settings, composed route+OpenAPI+full
route contract, authenticated capabilities and real head-migrated SQLCipher schema
are inspected; encryption/revision/known-table controls are meaningful; scope is
test-only. Cannot verify full active coordinator/physical integration or release
certification; those are explicitly out of scope.

Minor: existing LangChain pending-deprecation warning in validation output. Track
owning dependency/test configuration maintenance separately, without suppressing it
in this prerequisite's unrelated test.

Controller inspected actual executable offline partition and generated guest/draft
schemas. All three coverage findings are applicable. Dispatch scoped test-only fix
and re-review; production remains unchanged.
