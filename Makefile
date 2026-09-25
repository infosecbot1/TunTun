.PHONY: bootstrap format lint typecheck test test-security test-contract web-test web-build web-e2e scenario-typecheck scenario-check privacy-atomic-build-deps privacy-atomic-wheel-smoke core-wheel-smoke check verify-private-data security-scan model-manifest-check sbom license-check listener-scan egress-scan fuzz build-hosted-release-artifacts qualify-release-artifacts owner-local-qualify-release-artifacts verify-release-evidence
bootstrap:
	uv sync --all-packages
	pnpm install --frozen-lockfile
format:
	uv run ruff format .
lint:
	uv run ruff check .
	pnpm --filter @tuntun/admin lint
typecheck:
	uv run mypy apps/core/src apps/edge/src packages/contracts/src packages/testing/src
	pnpm --filter @tuntun/admin typecheck
test:
	uv run pytest -m "not live_cloud and not reachy_hardware" --cov --cov-branch
test-security:
	@files="$$(find tests/security -type f -name 'test_*.py' -print 2>/dev/null | sort)"; count="$$(printf '%s\n' "$$files" | sed '/^$$/d' | wc -l | tr -d ' ')"; echo "test-security: $$count discovered files"; if [ "$$count" -gt 0 ]; then uv run pytest $$files -m "not live_cloud and not reachy_hardware"; fi
test-contract:
	@files="$$(find tests/contract -type f -name 'test_*.py' -print 2>/dev/null | sort)"; count="$$(printf '%s\n' "$$files" | sed '/^$$/d' | wc -l | tr -d ' ')"; echo "test-contract: $$count discovered files"; if [ "$$count" -gt 0 ]; then uv run pytest $$files; fi
web-test:
	@if [ ! -f apps/admin/package.json ] || [ ! -f pnpm-workspace.yaml ]; then echo "No projects found"; exit 1; fi
	pnpm --filter @tuntun/admin --fail-if-no-match test
web-build:
	pnpm --filter @tuntun/admin build
	uv run python scripts/verify_private_data.py apps/admin/dist
web-e2e:
	pnpm --filter @tuntun/admin e2e
verify-private-data:
	uv run python scripts/verify_private_data.py .
security-scan:
	uv run python scripts/release_command_specs.py run pip-audit --root .
	uv run python scripts/release_command_specs.py run pnpm-audit --root .
	uv run python scripts/release_command_specs.py run openapi-client-drift --root .
	uv run python scripts/release_command_specs.py run gitleaks --root .
	uv run python scripts/release_command_specs.py run bandit --root .
	uv run python scripts/release_command_specs.py run semgrep --root .
	uv run python scripts/verify_release_evidence.py check-schemas --schema-root security/schemas --registry security/evidence-signers-v1.json
	uv run python scripts/verify_release_evidence.py check-tool-versions --tool-versions security/tool-versions-v1.json
	mkdir -p dist var
	uv run python scripts/release_command_specs.py run verify-private-data --root .
	uv run python scripts/release_command_specs.py run security-gate --root .
model-manifest-check:
	uv run python scripts/release_command_specs.py run check-model-manifest --root .
sbom:
	mkdir -p dist/release-candidate/security
	uv run python scripts/release_command_specs.py run cyclonedx-py --root .
	uv run python scripts/release_command_specs.py run cyclonedx-npm --root .
	uv run python scripts/verify_release_evidence.py check-tool-versions --tool-versions security/tool-versions-v1.json
license-check:
	mkdir -p dist/release-candidate/security
	uv run python scripts/release_command_specs.py run pip-licenses --root .
	uv run python scripts/release_command_specs.py run pnpm-licenses --root .
	uv run python scripts/verify_release_evidence.py check-license-policy --policy security/license-policy-v1.yaml
listener-scan:
	uv run python scripts/scan_network_surface.py --root . --require-listener 127.0.0.1:8787=core --forbid-wildcard --forbid-ipv6
egress-scan:
	uv run python scripts/scan_network_surface.py --root . --forbid-core-tcp --forbid-media-proxy-tcp --forbid-camera-public
fuzz:
	uv run pytest tests/property -q
build-hosted-release-artifacts:
	rm -rf dist/hosted-release
	mkdir -p dist/hosted-release
	git archive --format=tar --output dist/hosted-release/source-archive.tar HEAD
	printf '%s\n' 'Hosted release portability artifact only. Production qualification remains owner-local.' > dist/hosted-release/README.txt
	shasum -a 256 dist/hosted-release/README.txt dist/hosted-release/source-archive.tar > dist/hosted-release/SHA256SUMS
qualify-release-artifacts: owner-local-qualify-release-artifacts
owner-local-qualify-release-artifacts:
	@test "$${TUNTUN_RELEASE_PHYSICAL_CEREMONY:-}" = "1" || { echo "owner-local release ceremony requires TUNTUN_RELEASE_PHYSICAL_CEREMONY=1 on the approved Keychain target" >&2; exit 2; }
	uv run python scripts/run_release_ceremony.py qualify --root . --version 0.1.0-beta.1 --source-date-epoch 1777777777 --candidate-dir dist/release-candidate --schema-root security/schemas --signer-registry security/evidence-signers-v1.json --lan-scanner-identity "$${TUNTUN_RELEASE_LAN_SCANNER_IDENTITY:?set TUNTUN_RELEASE_LAN_SCANNER_IDENTITY}" --outer-scanner-identity "$${TUNTUN_RELEASE_OUTER_SCANNER_IDENTITY:?set TUNTUN_RELEASE_OUTER_SCANNER_IDENTITY}" --lan-scan-target "$${TUNTUN_RELEASE_LAN_SCAN_TARGET:?set TUNTUN_RELEASE_LAN_SCAN_TARGET}" --outer-scan-target "$${TUNTUN_RELEASE_OUTER_SCAN_TARGET:?set TUNTUN_RELEASE_OUTER_SCAN_TARGET}"
verify-release-evidence:
	uv run python scripts/run_release_ceremony.py verify --root . --version 0.1.0-beta.1 --source-date-epoch 1777777777 --candidate-dir dist/release-candidate --schema-root security/schemas --signer-registry security/evidence-signers-v1.json
scenario-typecheck:
	uv run --offline --no-sync python -I -S scripts/run_isolated_module.py mypy
scenario-check:
	uv run --offline --no-sync python -I -S scripts/run_scenarios.py --turns 2 --assert-resource-bounds --json
privacy-atomic-build-deps:
	uv run --no-sync python scripts/verify_privacy_atomic_package.py provision
privacy-atomic-wheel-smoke:
	uv run --no-sync python scripts/verify_privacy_atomic_package.py smoke
# Resolve the highest versions allowed by the wheel's current dependency ranges; do not use uv.lock.
core-wheel-smoke:
	@set -eu; \
	base="$${TMPDIR:-/tmp}"; \
	case "$$base" in /*) ;; *) exit 97 ;; esac; \
	base="$$(cd "$$base" && pwd -P)"; \
	while [ "$$base" != / ] && [ "$${base%/}" != "$$base" ]; do base="$${base%/}"; done; \
	prefix="$${base%/}/tuntun-core-wheel."; \
	smoke="$$(mktemp -d "$${prefix}XXXXXX")"; \
	cleanup() { case "$$smoke" in "$$prefix"*) rm -rf -- "$$smoke" ;; *) exit 97 ;; esac; }; \
	trap cleanup 0; \
	export UV_CACHE_DIR="$$smoke/uv-cache"; \
	uv build --package tuntun-contracts --wheel --out-dir "$$smoke/dist"; \
	uv build --package tuntun-privacy-atomic --wheel --out-dir "$$smoke/dist"; \
	uv build --package tuntun-core --out-dir "$$smoke/dist"; \
	set -- "$$smoke"/dist/tuntun_core-*.whl; \
	[ "$$#" -eq 1 ] && [ -f "$$1" ]; \
	core_wheel="$$1"; \
	uv venv --python 3.12 "$$smoke/venv"; \
	uv pip install --resolution highest --find-links "$$smoke/dist" --python "$$smoke/venv/bin/python" "$$core_wheel"; \
	mkdir -m 700 "$$smoke/private-db"; \
	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import importlib.util as u, json, os; from importlib.metadata import requires, version; from pathlib import Path; from uuid import UUID; assert u.find_spec("tuntun_testing") is None; from typer.testing import CliRunner; from tuntun_core.cli.main import app; import tuntun_core.cli.commands.simulate; from tuntun_core.adapters.sqlcipher import migrations as migration_module; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; from tuntun_core.adapters.sqlcipher.crypto import RecordCipher, RecordContext; assert "tuntun-contracts==0.1.0-beta.1" in (requires("tuntun-core") or []); assert version("tuntun-contracts") == "0.1.0b1"; config_path = migration_module._migration_config_path(); assert "_migration_assets" in config_path.parts; assert (config_path.parent / "migrations" / "versions" / "0003_biometric_template_enrollment_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0004_authentication.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0005_memory.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0006_timers.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0007_privacy_post_response_jobs.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0008_prepared_mutations.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0009_lifecycle_action_results.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0010_production_webauthn.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0011_local_presence_recovery.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0012_managed_backups.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0013_restore_webauthn_challenge_compat.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0014_argon2id_human_credentials.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0015_owner_action_sessions.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0016_private_beta_child_trial_consent.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0017_failed_backup_creation.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0018_owner_backup_page_index.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0019_child_memory_proposal_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0020_child_memory_record_auth.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0021_child_memory_locators.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0022_owner_approval_evidence.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0023_search_status_lifecycle.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0024_installation_ownership.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0025_search_operation_subject_binding.py").is_file(); assert (config_path.parent / "migrations" / "versions" / "0026_owner_lockout_transaction.py").is_file(); key = bytes(range(32)); db_path = Path(os.environ["TUNTUN_CORE_WHEEL_DB"]); migration_module.upgrade_encrypted(db_path, key, None); db = open_sqlcipher(db_path, key); assert db.execute("SELECT version_num FROM alembic_version").fetchall() == [("0026_owner_lockout_transaction",)]; consent_schema = db.execute("SELECT sql FROM sqlite_master WHERE type=? AND name=?", ("table", "consent_receipts")).fetchone()[0]; assert "private_beta_child_trial" in consent_schema; assert "guardian_generation IS NOT NULL" in consent_schema; enrollment_columns = {row[1] for row in db.execute("PRAGMA table_info(enrollment_sessions)")}; template_columns = {row[1] for row in db.execute("PRAGMA table_info(biometric_templates)")}; memory_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_records)")}; proposal_columns = {row[1] for row in db.execute("PRAGMA table_info(memory_proposals)")}; timer_columns = {row[1] for row in db.execute("PRAGMA table_info(timers)")}; privacy_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "privacy_post_response_%"))}; prepared_columns = {row[1] for row in db.execute("PRAGMA table_info(prepared_mutations)")}; lan_session_fk = {(row[2], row[3], row[4]) for row in db.execute("PRAGMA foreign_key_list(lan_admin_sessions)")}; lifecycle_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=?", ("table",))}; managed_backup_columns = {row[1] for row in db.execute("PRAGMA table_info(managed_backups)")}; assert "synthetic_template_id" in enrollment_columns; assert "enrollment_session_id" in template_columns; assert "content_json" in memory_columns; assert "confidence_micros" in proposal_columns; assert {"state", "claim_id", "announcement_receipt_id"} <= timer_columns; assert {"privacy_post_response_jobs", "privacy_post_response_component_jobs"} <= privacy_tables; assert {"admin_session_id", "owner_generation", "intent_commitment_hmac"} <= prepared_columns; assert ("admin_sessions", "admin_session_id", "id") in lan_session_fk; assert "lifecycle_action_results" in lifecycle_tables; assert "webauthn_credentials" in lifecycle_tables; assert "local_presence_receipts" in lifecycle_tables; assert "managed_backups" in lifecycle_tables; assert "managed_backup_profile_index" in lifecycle_tables; assert "backup_recovery_recipients" in lifecycle_tables; assert "memory_record_child_authorities" in lifecycle_tables; assert "child_memory_approval_locators" in lifecycle_tables; assert {name for name in lifecycle_tables if name.startswith("search_status_")} == {"search_status_coverage", "search_status_household", "search_status_current", "search_status_route_index"}; assert db.execute("SELECT singleton,projection_version,writer_protocol_version,state,admission_baseline,installed_route_count,installed_receipt_count FROM search_status_coverage").fetchall() == [(1, 1, 1, "incomplete", 0, None, None)]; assert db.execute("SELECT COUNT(*) FROM search_status_household").fetchone() == (0,); assert db.execute("SELECT COUNT(*) FROM search_status_current").fetchone() == (0,); assert db.execute("SELECT COUNT(*) FROM search_status_route_index").fetchone() == (0,); assert db.execute("SELECT COUNT(*) FROM search_operation_subject_bindings").fetchone() == (0,); assert "search_operation_subject_bindings" in lifecycle_tables; assert {"owner_admin_recovery_epochs", "owner_lockout_runs", "owner_lockout_retirement_snapshots", "owner_lockout_retirement_receipts", "owner_lockout_login_evidence", "owner_lockout_qualifications"} <= lifecycle_tables; assert "revoked_at" in {row[1] for row in db.execute("PRAGMA table_info(authentication_grants)")}; assert "authority_retired_at" in {row[1] for row in db.execute("PRAGMA table_info(action_proposals)")}; assert "authority_retired_at" in prepared_columns; assert db.execute("SELECT COUNT(*) FROM owner_lockout_runs").fetchone() == (0,); assert db.execute("SELECT COUNT(*) FROM owner_lockout_qualifications").fetchone() == (0,); assert "content_indexed_at" in managed_backup_columns; db.close(); context = RecordContext(household_id=UUID(int=1), table="biometric_templates", row_id=UUID(int=2), purpose="voice-template", schema_version="1.0"); cipher = RecordCipher(bytes(range(32))); encrypted = cipher.encrypt(b"isolated-wheel-record-sentinel", context); assert cipher.decrypt(encrypted, context) == b"isolated-wheel-record-sentinel"; result = CliRunner().invoke(app, ["version"]); assert result.exit_code == 0 and result.stdout == "0.1.0-beta.1\n"; missing = CliRunner().invoke(app, ["simulate", "--scenario", "missing.yaml"]); assert missing.exit_code == 2 and missing.stdout == "" and missing.stderr == "simulation-extra-required\n"; models = CliRunner().invoke(app, ["models", "list"]); assert models.exit_code == 0; model_payload = json.loads(models.stdout); assert [entry["id"] for entry in model_payload] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
	env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'from datetime import UTC, datetime; from importlib.resources import files as resource_files; from tuntun_core.resources.live_cloud_bundle import load_packaged_live_cloud_poc_resource_bundle; from tuntun_core.services.policy.action_registry import ActionRegistry; policy = resource_files("tuntun_core").joinpath("_policy_assets/default.yaml"); assert policy.is_file(); assert ActionRegistry.default().version == "phase1-v1"; bundle = load_packaged_live_cloud_poc_resource_bundle(); bundle.require_current(datetime(2026, 9, 9, tzinfo=UTC)); assert bundle.resource_sha256("provider-defaults") != "0" * 64; assert bundle.provider_defaults_path.is_file(); assert bundle.resource_sha256("offline-prompt-timer-due") != "0" * 64; assert bundle.offline_prompt_manifest.ids == ("confirm", "unavailable", "timer_due"); assert bundle.offline_prompt_manifest_path.is_file(); assert [row.model for row in bundle.price_catalog.prices] == ["gpt-5.6-sol", "gpt-transcribe", "tts-1"]; assert [entry.model_id for entry in bundle.model_registry.models] == ["vosk-small-en-us-0.15", "vosk-small-hi-0.22"]'; \
	TUNTUN_CORE_WHEEL_DB="$$smoke/private-db/identity.db" env -u PYTHONPATH "$$smoke/venv/bin/python" -c 'import os; from pathlib import Path; from tuntun_core.adapters.sqlcipher.connection import open_sqlcipher; key = bytes(range(32)); db = open_sqlcipher(Path(os.environ["TUNTUN_CORE_WHEEL_DB"]), key); tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type=? AND name LIKE ?", ("table", "action_%"))}; assert {"action_proposals", "action_execution_claims", "action_receipts"} <= tables; db.close()'
check: lint typecheck test test-security test-contract web-test web-build verify-private-data scenario-typecheck scenario-check privacy-atomic-wheel-smoke core-wheel-smoke
