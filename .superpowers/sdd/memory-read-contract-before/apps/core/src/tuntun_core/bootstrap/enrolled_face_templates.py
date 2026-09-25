from __future__ import annotations

from typing import cast

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.enrolled_face_templates import (
    enrolled_face_template_repository_facades,
)
from tuntun_core.services.identity.enrolled_face_templates import (
    AsyncUnitOfWorkFactory as EnrolledFaceTemplateUnitOfWorkFactory,
)
from tuntun_core.services.identity.enrolled_face_templates import (
    ClockPort,
    ConsentReadPort,
    EnrolledFaceTemplateReader,
)


def build_enrolled_face_template_reader(
    *,
    async_uow_factory: AsyncUnitOfWorkFactory,
    consents: ConsentReadPort,
    clock: ClockPort,
) -> EnrolledFaceTemplateReader:
    if type(async_uow_factory) is not AsyncUnitOfWorkFactory:
        raise TypeError("enrolled face templates require application async unit-of-work factory")
    facades = getattr(async_uow_factory, "_repository_facades", None)
    if type(facades) is not dict or not {"profiles", "consent_receipts"} <= set(facades):
        raise RuntimeError("enrolled face templates require identity repository facades")
    if not callable(getattr(consents, "require_current_in_uow", None)):
        raise TypeError("enrolled face templates require current consent service")
    if not callable(getattr(clock, "now", None)):
        raise TypeError("enrolled face templates require clock")
    async_uow_factory.register_repository_facades(enrolled_face_template_repository_facades())
    return EnrolledFaceTemplateReader(
        cast(EnrolledFaceTemplateUnitOfWorkFactory, async_uow_factory),
        consents,
        clock,
    )
