"""Owned asynchronous boundary for the synchronous release-evidence graph."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Any

from scripts.evidence import SignerRegistry
from scripts.release_async import SerialWorker
from scripts.release_evidence_gate import (
    VerificationDependencies,
    VerifiedEvidenceSet,
    verify_evidence_set,
)


class AsyncEvidenceVerification:
    """Own one lazily built evidence graph on one serial worker."""

    def __init__(
        self,
        build_dependencies: Callable[[], VerificationDependencies],
        finalizer: Callable[[], None],
    ) -> None:
        if not callable(build_dependencies) or not callable(finalizer):
            raise TypeError("async evidence verification dependencies required")
        self._build_dependencies = build_dependencies
        self._finalizer = finalizer
        self._dependencies: VerificationDependencies | None = None
        self._owns_resources = False
        self._initialization_failure: BaseException | None = None
        self._admission_lock = Lock()
        self._verification_active = False
        self._worker = SerialWorker(self._close_owned)

    async def verify(
        self,
        paths: Mapping[str, Path],
        schemas: Mapping[str, Mapping[str, Any]],
        registry: SignerRegistry,
        version: str,
        commit: str,
        now: datetime,
    ) -> VerifiedEvidenceSet:
        with self._admission_lock:
            if self._verification_active:
                raise RuntimeError("async evidence verification already in progress")
            self._verification_active = True
        try:
            return await self._worker.acall(
                lambda: verify_evidence_set(
                    paths,
                    schemas,
                    registry,
                    version,
                    commit,
                    now,
                    self._require_dependencies(),
                )
            )
        finally:
            with self._admission_lock:
                self._verification_active = False

    def close(self) -> None:
        self._worker.close()

    async def aclose(self) -> None:
        await self._worker.aclose()

    def _require_dependencies(self) -> VerificationDependencies:
        dependencies = self._dependencies
        if dependencies is not None:
            return dependencies
        if self._initialization_failure is not None:
            raise RuntimeError("async evidence verification initialization failed") from (
                self._initialization_failure
            )
        self._owns_resources = True
        try:
            dependencies = self._build_dependencies()
            if type(dependencies) is not VerificationDependencies:
                raise TypeError("release verification dependencies required")
        except BaseException as construction_error:
            try:
                self._finalizer()
            except BaseException as cleanup_error:
                construction_error.add_note(
                    "additional async evidence initialization cleanup failure: "
                    f"{type(cleanup_error).__name__}: {cleanup_error}"
                )
                self._initialization_failure = construction_error
            else:
                self._owns_resources = False
            raise
        self._dependencies = dependencies
        return dependencies

    def _close_owned(self) -> None:
        if not self._owns_resources:
            return
        self._finalizer()
        self._dependencies = None
        self._owns_resources = False


async def verify_evidence_set_async(
    paths: Mapping[str, Path],
    schemas: Mapping[str, Mapping[str, Any]],
    registry: SignerRegistry,
    version: str,
    commit: str,
    now: datetime,
    dependencies: AsyncEvidenceVerification,
) -> VerifiedEvidenceSet:
    """Verify raw release evidence through its exact owned async group."""

    if type(dependencies) is not AsyncEvidenceVerification:
        raise TypeError("owned async evidence verification required")
    return await dependencies.verify(
        paths,
        schemas,
        registry,
        version,
        commit,
        now,
    )


__all__ = ["AsyncEvidenceVerification", "verify_evidence_set_async"]
