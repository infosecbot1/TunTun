# Installed disclosure key-family repair evidence

Root confirmed full rehearsal RED from real writer/verifier mismatch:
writer used installed-ptt-action_parameters-v1 while verifier required
installed-ptt-audit_payload-v1. Only nonsecret key IDs observed. Real consent
rejected before first decision/provider credential or HTTP.

Minimal source change: one PrivateCommitmentService import and pass
PrivateCommitmentService(access.task1_keys.audit_payload) to local presentation
writer. Existing container facade registration already uses this same key bundle's
audit_payload slot; working local-disclosure integration fixtures do too.
No gates/checks/keys/receipts/storage changed. Do not rewrite prior failed local
presentation records automatically; actual installed state is uninspected.

Beforecopy hash is128078696d69205857ba0adee639af07074676fc152c74a023879d3c34bc7805,
matching154-file baseline. Incremental diff shows exactly import+argument change;
all earlier async/activation/guest changes in this module remain intact.

Root adjacent verification:151 passed,1 inherited warning in10.25s, exit0:
```sh
.venv/bin/python -m pytest -q tests/unit/poc/test_installed_live_cloud_production.py tests/unit/poc/test_installed_live_cloud_admission.py tests/integration/identity/test_local_guest_disclosure_presentation.py tests/integration/identity/test_guest_cloud_signed_event_ingress.py tests/unit/identity/test_guest_cloud_consent_bootstrap.py tests/integration/test_installed_guest_context_lifecycle.py -rs
```
Ruff clean. Strict mypy --follow-imports=silent on this module and repaired policy
module passes:2 source files, only unused LocalAuthentication override note.
Full new installed rehearsal remains pending and is the direct composition
regression. Independent review still required. No home/project completion claim.
