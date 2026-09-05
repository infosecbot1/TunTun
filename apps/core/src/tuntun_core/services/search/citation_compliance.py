from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field
from tuntun_contracts.base import ContractModel


class CitationPresentationComplianceRequired(PermissionError):
    pass


class CitationPresentationReviewRecord(ContractModel):
    provider: Literal["openai", "qwen"]
    purpose: Literal["web_search"]
    documentation_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    terms_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    behavior: Literal["visible_local_inspection_copy_only"]
    decision: Literal[
        "accepted_copy_only_compliant",
        "unclear",
        "expired",
        "changed",
        "direct_navigation_required",
    ]
    accepted_at: AwareDatetime
    expires_at: AwareDatetime
    review_version: Annotated[str, Field(min_length=1, max_length=128)]


class CitationPresentationComplianceStore:
    def __init__(self) -> None:
        self._records: dict[tuple[str, str], CitationPresentationReviewRecord] = {}

    def replace(self, record: CitationPresentationReviewRecord) -> None:
        if type(record) is not CitationPresentationReviewRecord:
            raise TypeError("record must be an exact CitationPresentationReviewRecord")
        self._records[(record.provider, record.purpose)] = record

    def require_current(
        self,
        provider: str,
        purpose: str,
        now: datetime,
    ) -> CitationPresentationReviewRecord:
        record = self._records.get((provider, purpose))
        if record is None:
            raise CitationPresentationComplianceRequired(
                "citation_presentation_compliance_required:missing"
            )
        if record.expires_at <= now:
            raise CitationPresentationComplianceRequired(
                "citation_presentation_compliance_required:expired"
            )
        if record.decision != "accepted_copy_only_compliant":
            raise CitationPresentationComplianceRequired(
                f"citation_presentation_compliance_required:{record.decision}"
            )
        return record
