from __future__ import annotations

import asyncio
from argparse import Namespace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import ANY

import pytest

from scripts.release_gate import VerifiedCandidate
from scripts.verify_tag import TagVerification

VERSION = "0.1.0-beta.1"
COMMIT = "a" * 40
NOW = datetime(2026, 9, 20, 1, 2, 3, tzinfo=UTC)


class _Composition:
    def __init__(self) -> None:
        self.dependencies = object()
        self.receipt_verifier = object()
        self.binding_context = object()
        self.calls: list[object] = []

    def require_release_schema_paths(self, paths: object) -> None:
        self.calls.append(("schemas", paths))

    def require_signer_registry_paths(self, registry: Path, schema: Path) -> None:
        self.calls.append(("registry", registry, schema))

    def async_release_verification_dependencies(
        self,
        *,
        current_candidate: tuple[str, str],
        now: datetime,
    ) -> object:
        self.calls.append(("dependencies", current_candidate, now))
        return self.dependencies

    def p1r0_receipt_verifier(
        self,
        *,
        current_candidate: tuple[str, str],
    ) -> object:
        self.calls.append(("receipt", current_candidate))
        return self.receipt_verifier

    def p1r0_binding_context(self) -> object:
        self.calls.append("binding")
        return self.binding_context

    async def aclose(self) -> None:
        self.calls.append("aclose")


class _ApprovalComposition(_Composition):
    def signer_registry(self) -> object:
        return object()

    def p1r0_approval_service(self, *, current_candidate: tuple[str, str]) -> object:
        self.calls.append(("approval", current_candidate))
        return object()

    def p1r0_expires_at(self, now: datetime) -> datetime:
        return now + timedelta(minutes=1)

    def signer(self, *_args: object) -> object:
        return object()


def _approval_arguments(tmp_path: Path) -> Namespace:
    return Namespace(
        decision="approve",
        version=VERSION,
        commit=COMMIT,
        security=tmp_path / "security.json",
        acceptance=tmp_path / "acceptance.json",
        soak_bundle=tmp_path / "soak.json",
        trial=tmp_path / "trial.json",
        evidence_schema_paths=tmp_path / "schema-paths.json",
        evidence_schema_paths_schema=tmp_path / "schema-paths.schema.json",
        signer_registry=tmp_path / "signers.json",
        signer_registry_schema=tmp_path / "signers.schema.json",
        signer_service="p1r0-owner-v1",
        output=tmp_path / "p1r0.json",
    )


def _assembly_arguments(tmp_path: Path) -> Namespace:
    return Namespace(
        version=VERSION,
        commit=COMMIT,
        qualification_manifest=tmp_path / "qualification.json",
        role_paths=tmp_path / "role-paths.json",
        security=tmp_path / "security.json",
        acceptance=tmp_path / "acceptance.json",
        soak_bundle=tmp_path / "soak.json",
        trial=tmp_path / "trial.json",
        p1r0=tmp_path / "p1r0.json",
        evidence_schema_paths=tmp_path / "schema-paths.json",
        evidence_schema_paths_schema=tmp_path / "schema-paths.schema.json",
        signer_registry=tmp_path / "signers.json",
        signer_registry_schema=tmp_path / "signers.schema.json",
        output=tmp_path / "candidate",
    )


def _publication_arguments(tmp_path: Path) -> Namespace:
    return Namespace(
        candidate=tmp_path / "candidate" / "release-candidate.json",
        candidate_schema=tmp_path / "release-candidate.schema.json",
        evidence_schema_paths=tmp_path / "schema-paths.json",
        evidence_schema_paths_schema=tmp_path / "schema-paths.schema.json",
        signer_registry=tmp_path / "signers.json",
        signer_registry_schema=tmp_path / "signers.schema.json",
        tag_signers=tmp_path / "tag-signers.json",
        tag_signers_schema=tmp_path / "tag-signers.schema.json",
        tag="v0.1.0-beta.1",
        version=VERSION,
        installed_commit=COMMIT,
        publication_signer_service="publication-owner-v1",
        output=tmp_path / "authorization.json",
    )


def _patch_publication_setup(
    monkeypatch: pytest.MonkeyPatch,
    release: Any,
    composition: _Composition,
    arguments: Namespace,
) -> None:
    import scripts.evidence_schema_paths as schema_paths_module

    def parse(path: Path, **_kwargs: object) -> dict[str, Any]:
        if path == arguments.candidate_schema:
            return {"type": "object"}
        if path == arguments.candidate:
            return {"version": VERSION, "commit": COMMIT}
        raise AssertionError(path)

    monkeypatch.setattr(release, "parse_control_json", parse)
    monkeypatch.setattr(release, "load_evidence_schemas", lambda *_args: {})
    monkeypatch.setattr(release.SignerRegistry, "load", lambda *_args: object())
    monkeypatch.setattr(release, "_load_composition", lambda: composition)
    monkeypatch.setattr(
        schema_paths_module,
        "load_evidence_schema_paths",
        lambda *_args, **_kwargs: {},
    )


@pytest.mark.asyncio
async def test_approval_driver_repeated_cancellation_drains_cleanup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import scripts.approve_p1r0 as release
    import scripts.release_ceremony_composition as composition_module

    operation_entered = asyncio.Event()
    cleanup_entered = asyncio.Event()
    release_cleanup = asyncio.Event()
    composition = _ApprovalComposition()

    async def approve(*_args: object, **_kwargs: object) -> object:
        operation_entered.set()
        await asyncio.Future()
        raise AssertionError("unreachable")

    async def close() -> None:
        cleanup_entered.set()
        await release_cleanup.wait()
        composition.calls.append("aclose")

    composition.aclose = close  # type: ignore[method-assign]
    monkeypatch.setattr(
        composition_module,
        "load_release_ceremony_composition",
        lambda: composition,
    )
    monkeypatch.setattr(release, "load_evidence_schema_paths", lambda *_args: {})
    monkeypatch.setattr(release, "_load_schemas", lambda *_args: {"p1r0_approval": {}})
    monkeypatch.setattr(release, "approve_p1r0", approve)

    task = asyncio.create_task(release._run_p1r0_approval(_approval_arguments(tmp_path)))
    await operation_entered.wait()
    task.cancel()
    await cleanup_entered.wait()
    task.cancel()
    await asyncio.sleep(0)
    assert not task.done()

    release_cleanup.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert composition.calls[-1] == "aclose"


@pytest.mark.asyncio
async def test_approval_driver_keeps_operation_failure_primary_when_cleanup_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import scripts.approve_p1r0 as release
    import scripts.release_ceremony_composition as composition_module

    composition = _ApprovalComposition()

    async def approve(*_args: object, **_kwargs: object) -> object:
        raise PermissionError("evidence denied")

    async def close() -> None:
        raise RuntimeError("approval cleanup failed")

    composition.aclose = close  # type: ignore[method-assign]
    monkeypatch.setattr(
        composition_module,
        "load_release_ceremony_composition",
        lambda: composition,
    )
    monkeypatch.setattr(release, "load_evidence_schema_paths", lambda *_args: {})
    monkeypatch.setattr(release, "_load_schemas", lambda *_args: {"p1r0_approval": {}})
    monkeypatch.setattr(release, "approve_p1r0", approve)

    with pytest.raises(PermissionError, match="evidence denied") as caught:
        await release._run_p1r0_approval(_approval_arguments(tmp_path))

    assert isinstance(caught.value.__cause__, RuntimeError)
    assert str(caught.value.__cause__) == "approval cleanup failed"


@pytest.mark.asyncio
async def test_approval_driver_setup_failure_closes_composition(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import scripts.approve_p1r0 as release
    import scripts.release_ceremony_composition as composition_module

    composition = _ApprovalComposition()

    def reject(_paths: object) -> None:
        raise ValueError("approval setup rejected")

    composition.require_release_schema_paths = reject  # type: ignore[method-assign]
    monkeypatch.setattr(
        composition_module,
        "load_release_ceremony_composition",
        lambda: composition,
    )
    monkeypatch.setattr(release, "load_evidence_schema_paths", lambda *_args: {})

    with pytest.raises(ValueError, match="approval setup rejected"):
        await release._run_p1r0_approval(_approval_arguments(tmp_path))

    assert composition.calls[-1] == "aclose"


@pytest.mark.asyncio
async def test_assembly_driver_repeated_cancellation_drains_cleanup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import scripts.assemble_release as release

    operation_entered = asyncio.Event()
    cleanup_entered = asyncio.Event()
    release_cleanup = asyncio.Event()

    async def close() -> None:
        cleanup_entered.set()
        await release_cleanup.wait()

    async def context(*_args: object, **_kwargs: object) -> object:
        return release.CliVerificationContext(object(), object(), object(), close)

    async def assemble(*_args: object, **_kwargs: object) -> object:
        operation_entered.set()
        await asyncio.Future()
        raise AssertionError("unreachable")

    monkeypatch.setattr(release, "_load_cli_schemas", lambda *_args: {})
    monkeypatch.setattr(release, "_load_cli_registry", lambda *_args: object())
    monkeypatch.setattr(release, "_build_cli_verification_context", context)
    monkeypatch.setattr(release, "_load_cli_role_paths", lambda *_args: {})
    monkeypatch.setattr(release, "assemble", assemble)

    task = asyncio.create_task(release._cmd_assemble(_assembly_arguments(tmp_path)))
    await operation_entered.wait()
    task.cancel()
    await cleanup_entered.wait()
    task.cancel()
    await asyncio.sleep(0)
    assert not task.done()

    release_cleanup.set()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_assembly_driver_keeps_operation_failure_primary_when_cleanup_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import scripts.assemble_release as release

    async def close() -> None:
        raise RuntimeError("assembly cleanup failed")

    async def context(*_args: object, **_kwargs: object) -> object:
        return release.CliVerificationContext(object(), object(), object(), close)

    async def assemble(*_args: object, **_kwargs: object) -> object:
        raise PermissionError("assembly verification denied")

    monkeypatch.setattr(release, "_load_cli_schemas", lambda *_args: {})
    monkeypatch.setattr(release, "_load_cli_registry", lambda *_args: object())
    monkeypatch.setattr(release, "_build_cli_verification_context", context)
    monkeypatch.setattr(release, "_load_cli_role_paths", lambda *_args: {})
    monkeypatch.setattr(release, "assemble", assemble)

    with pytest.raises(PermissionError, match="assembly verification denied") as caught:
        await release._cmd_assemble(_assembly_arguments(tmp_path))

    assert isinstance(caught.value.__cause__, RuntimeError)
    assert str(caught.value.__cause__) == "assembly cleanup failed"


@pytest.mark.asyncio
async def test_assembly_context_setup_failure_closes_composition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import scripts.assemble_release as release
    import scripts.evidence_schema_paths as schema_paths_module
    import scripts.release_ceremony_composition as composition_module

    composition = _Composition()

    def reject(_paths: object) -> None:
        raise ValueError("assembly setup rejected")

    composition.require_release_schema_paths = reject  # type: ignore[method-assign]
    monkeypatch.setattr(
        composition_module,
        "load_release_ceremony_composition",
        lambda: composition,
    )
    monkeypatch.setattr(
        schema_paths_module,
        "load_evidence_schema_paths",
        lambda *_args, **_kwargs: {},
    )
    arguments = Namespace(
        evidence_schema_paths=Path("schema-paths.json"),
        evidence_schema_paths_schema=Path("schema-paths.schema.json"),
        signer_registry=Path("signers.json"),
        signer_registry_schema=Path("signers.schema.json"),
    )

    with pytest.raises(ValueError, match="assembly setup rejected"):
        await release._build_cli_verification_context(
            version=VERSION,
            commit=COMMIT,
            now=NOW,
            arguments=arguments,
        )

    assert composition.calls[-1] == "aclose"


@pytest.mark.asyncio
async def test_publication_driver_repeated_cancellation_drains_cleanup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import scripts.release_gate as release

    operation_entered = asyncio.Event()
    cleanup_entered = asyncio.Event()
    release_cleanup = asyncio.Event()
    composition = _Composition()
    arguments = _publication_arguments(tmp_path)

    async def verify(*_args: object, **_kwargs: object) -> tuple[object, object]:
        operation_entered.set()
        await asyncio.Future()
        raise AssertionError("unreachable")

    async def close() -> None:
        cleanup_entered.set()
        await release_cleanup.wait()
        composition.calls.append("aclose")

    composition.aclose = close  # type: ignore[method-assign]
    _patch_publication_setup(monkeypatch, release, composition, arguments)
    monkeypatch.setattr(release, "verify_candidate", verify)

    task = asyncio.create_task(release._run_release_gate(arguments))
    await operation_entered.wait()
    task.cancel()
    await cleanup_entered.wait()
    task.cancel()
    await asyncio.sleep(0)
    assert not task.done()

    release_cleanup.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert composition.calls[-1] == "aclose"


@pytest.mark.asyncio
async def test_publication_driver_keeps_operation_failure_primary_when_cleanup_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import scripts.release_gate as release

    composition = _Composition()
    arguments = _publication_arguments(tmp_path)

    async def verify(*_args: object, **_kwargs: object) -> tuple[object, object]:
        raise PermissionError("publication verification denied")

    async def close() -> None:
        raise RuntimeError("publication cleanup failed")

    composition.aclose = close  # type: ignore[method-assign]
    _patch_publication_setup(monkeypatch, release, composition, arguments)
    monkeypatch.setattr(release, "verify_candidate", verify)

    with pytest.raises(PermissionError, match="publication verification denied") as caught:
        await release._run_release_gate(arguments)

    assert isinstance(caught.value.__cause__, RuntimeError)
    assert str(caught.value.__cause__) == "publication cleanup failed"


@pytest.mark.asyncio
async def test_publication_driver_setup_failure_closes_composition(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import scripts.release_gate as release

    composition = _Composition()
    arguments = _publication_arguments(tmp_path)

    def reject(_paths: object) -> None:
        raise ValueError("publication setup rejected")

    composition.require_release_schema_paths = reject  # type: ignore[method-assign]
    _patch_publication_setup(monkeypatch, release, composition, arguments)

    with pytest.raises(ValueError, match="publication setup rejected"):
        await release._run_release_gate(arguments)

    assert composition.calls[-1] == "aclose"


@pytest.mark.asyncio
async def test_publication_driver_rejects_candidate_identity_change_before_signing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import scripts.release_gate as release

    composition = _Composition()
    arguments = _publication_arguments(tmp_path)
    signed = False

    async def verify(*_args: object, **_kwargs: object) -> tuple[object, object]:
        return (
            VerifiedCandidate(VERSION, "b" * 40, "c" * 64, {}, "d" * 64),
            object(),
        )

    def signer(*_args: object) -> object:
        nonlocal signed
        signed = True
        return object()

    _patch_publication_setup(monkeypatch, release, composition, arguments)
    monkeypatch.setattr(release, "verify_candidate", verify)
    monkeypatch.setattr(release, "_composition_signer", signer)

    with pytest.raises(ValueError, match="identity changed"):
        await release._run_release_gate(arguments)

    assert signed is False
    assert composition.calls[-1] == "aclose"


@pytest.mark.asyncio
async def test_record_verified_draft_scope_closes_before_returning_receipt(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import scripts.release_gate as release

    composition = _Composition()
    receipt = object()
    monkeypatch.setattr(release, "_load_composition", lambda: composition)
    monkeypatch.setattr(release, "_composition_signer", lambda *_args: object())
    monkeypatch.setattr(release, "record_verified_draft", lambda *_args: receipt)

    result = await release._run_record_verified_draft(
        Namespace(
            publication_signer_service="publication-owner-v1",
            draft_release_id=123,
            draft_tag="v0.1.0-beta.1",
        ),
        SimpleNamespace(),
        {},
        {},
        NOW,
    )

    assert result is receipt
    assert composition.calls[-1] == "aclose"


@pytest.mark.asyncio
async def test_record_verified_draft_keeps_primary_failure_when_cleanup_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import scripts.release_gate as release

    composition = _Composition()

    async def close() -> None:
        raise RuntimeError("record cleanup failed")

    def record(*_args: object) -> object:
        raise PermissionError("record verification denied")

    composition.aclose = close  # type: ignore[method-assign]
    monkeypatch.setattr(release, "_load_composition", lambda: composition)
    monkeypatch.setattr(release, "_composition_signer", lambda *_args: object())
    monkeypatch.setattr(release, "record_verified_draft", record)

    with pytest.raises(PermissionError, match="record verification denied") as caught:
        await release._run_record_verified_draft(
            Namespace(
                publication_signer_service="publication-owner-v1",
                draft_release_id=123,
                draft_tag="v0.1.0-beta.1",
            ),
            SimpleNamespace(),
            {},
            {},
            NOW,
        )

    assert isinstance(caught.value.__cause__, RuntimeError)
    assert str(caught.value.__cause__) == "record cleanup failed"


@pytest.mark.asyncio
async def test_assembly_context_uses_owned_async_group_and_read_only_receipt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import scripts.assemble_release as release
    import scripts.evidence_schema_paths as schema_paths_module
    import scripts.release_ceremony_composition as composition_module

    composition = _Composition()
    paths = {"security": Path("security.json")}
    monkeypatch.setattr(
        composition_module,
        "load_release_ceremony_composition",
        lambda: composition,
    )
    monkeypatch.setattr(
        schema_paths_module,
        "load_evidence_schema_paths",
        lambda *_args, **_kwargs: paths,
    )
    arguments = Namespace(
        evidence_schema_paths=Path("schema-paths.json"),
        evidence_schema_paths_schema=Path("schema-paths.schema.json"),
        signer_registry=Path("signers.json"),
        signer_registry_schema=Path("signers.schema.json"),
    )

    context = await release._build_cli_verification_context(
        version=VERSION,
        commit=COMMIT,
        now=NOW,
        arguments=arguments,
    )

    assert context.dependencies is composition.dependencies
    assert context.p1r0_receipt_verifier is composition.receipt_verifier
    assert context.p1r0_binding_context is composition.binding_context
    assert composition.calls == [
        ("schemas", paths),
        ("registry", arguments.signer_registry, arguments.signer_registry_schema),
        ("dependencies", (VERSION, COMMIT), NOW),
        ("receipt", (VERSION, COMMIT)),
        "binding",
    ]
    await context.close()
    assert composition.calls[-1] == "aclose"


@pytest.mark.asyncio
async def test_publication_driver_pins_candidate_identity_and_closes_composition(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import scripts.evidence_schema_paths as schema_paths_module
    import scripts.release_gate as release

    composition = _Composition()
    candidate_path = tmp_path / "candidate" / "release-candidate.json"
    candidate_schema = tmp_path / "release-candidate.schema.json"
    schema_paths = {"security": tmp_path / "security.schema.json"}
    registry = object()
    seen: dict[str, object] = {}

    def parse(path: Path, **_kwargs: object) -> dict[str, Any]:
        if path == candidate_schema:
            return {"type": "object"}
        if path == candidate_path:
            return {"version": VERSION, "commit": COMMIT}
        raise AssertionError(path)

    async def verify_candidate(*args: object, **_kwargs: object) -> tuple[object, object]:
        seen["dependencies"] = args[5]
        seen["receipt"] = args[6]
        seen["binding"] = args[7]
        return (
            VerifiedCandidate(VERSION, COMMIT, "b" * 64, {}, "c" * 64),
            SimpleNamespace(
                allowed=True,
                candidate_version=VERSION,
                candidate_commit=COMMIT,
                evidence_hashes={},
            ),
        )

    class _Signer:
        def sign(self, payload: object) -> object:
            seen["signed"] = payload
            return object()

    monkeypatch.setattr(release, "parse_control_json", parse)
    monkeypatch.setattr(release, "load_evidence_schemas", lambda *_args: {})
    monkeypatch.setattr(release.SignerRegistry, "load", lambda *_args: registry)
    monkeypatch.setattr(release, "_load_composition", lambda: composition)
    monkeypatch.setattr(release, "verify_candidate", verify_candidate)
    monkeypatch.setattr(
        schema_paths_module,
        "load_evidence_schema_paths",
        lambda *_args, **_kwargs: schema_paths,
    )
    monkeypatch.setattr(
        release.TagSignerRegistry,
        "load",
        lambda *_args: object(),
    )
    monkeypatch.setattr(
        release,
        "verify_tag",
        lambda *_args: TagVerification(True, "v0.1.0-beta.1", COMMIT, "D" * 40, ()),
    )
    monkeypatch.setattr(release, "_composition_signer", lambda *_args: _Signer())
    monkeypatch.setattr(release, "_write_signed_evidence", lambda *_args: None)
    args = Namespace(
        candidate=candidate_path,
        candidate_schema=candidate_schema,
        evidence_schema_paths=tmp_path / "schema-paths.json",
        evidence_schema_paths_schema=tmp_path / "schema-paths.schema.json",
        signer_registry=tmp_path / "signers.json",
        signer_registry_schema=tmp_path / "signers.schema.json",
        tag_signers=tmp_path / "tag-signers.json",
        tag_signers_schema=tmp_path / "tag-signers.schema.json",
        tag="v0.1.0-beta.1",
        version=VERSION,
        installed_commit=COMMIT,
        publication_signer_service="publication-owner-v1",
        output=tmp_path / "authorization.json",
    )

    await release._run_release_gate(args)

    assert seen == {
        "dependencies": composition.dependencies,
        "receipt": composition.receipt_verifier,
        "binding": composition.binding_context,
        "signed": seen["signed"],
    }
    assert ("dependencies", (VERSION, COMMIT), ANY) in composition.calls
    assert ("receipt", (VERSION, COMMIT)) in composition.calls
    assert composition.calls[-1] == "aclose"
