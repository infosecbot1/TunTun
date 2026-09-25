# Owner approval history verifier — tests-first authoring note

The new verifier module was first authored as a self-contained pure test surface
using the real `ApprovalEvidenceCommitments`, `PrivateCommitmentService`, frozen
evidence records and primitive history snapshot grammar. It does not import any
test module, use a successful verifier callback, perform SQL, or claim producer,
selector, reader, endpoint or current-authority acceptance.

The initial released callable skeleton produced the required behavioral RED at
`verify_approval_history`: one empty-history test reached the real callable and
failed with `NotImplementedError`, rather than failing during import or fixture
construction. The completed module now covers signed local/external actions,
direct and action-backed memory decisions, enrollment create/cancel associations,
closures, authenticated support selection, source/evidence corruption and exact
reached-support reconciliation. Full evidence is in
`owner-approval-history-verifier-task-report.md`.

Review-v1 correction added real signed pairs for accepted-action actor binding,
undecided-memory transition shape/chronology, repeated enrollment cancellations,
external executed-source claim terminal consistency, prepared observation time,
and intended-stage `memory.propose` full-draft commitment. The existing kind
parameterization demonstrates signed display-kind passthrough only; the new
intended-stage case is the actual action-family relationship fixture added here.
