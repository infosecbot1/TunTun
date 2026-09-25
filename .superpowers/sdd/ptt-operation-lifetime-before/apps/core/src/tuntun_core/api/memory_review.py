from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from tuntun_contracts.base import Sensitivity
from tuntun_contracts.memory import MemoryAudience, MemoryContent
from tuntun_core.api.owner_admin_dtos import ApprovalHandle


class PreparedMemoryReview(BaseModel):
    """Internal exact review; public transport requires closed content views."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    approval_id: ApprovalHandle
    child_profile_id: UUID
    decision: Literal["approve", "edit_approve", "reject"]
    operation: Literal["create", "replace"]
    proposal_version: int = Field(ge=1)
    target_version: int | None = Field(default=None, ge=1)
    content: MemoryContent
    audience: MemoryAudience
    sensitivity: Sensitivity
    expires_at: AwareDatetime
    target_valid_until: AwareDatetime | None
