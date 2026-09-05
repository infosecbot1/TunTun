from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Final

from tuntun_contracts.base import ContractModel, registered_contract_models
from tuntun_contracts.search import (
    CitationInspection,
    NormalizedSearchExcerpt,
    SanitizedSearchRequest,
    SearchAnswer,
    SearchFirstPassResult,
    SearchModeSummaryV1,
    SearchReceipt,
    SearchRouteAuthorization,
    SearchRouteConsumptionClaim,
    SearchSourceCandidate,
    SearchStatusV1,
    WebModeDecision,
)

if TYPE_CHECKING:
    from scripts.contract_generator_common import (
        build_model_schemas,
        render_json_document,
        run_directory_generator,
        run_generator,
    )
elif __package__:
    from .contract_generator_common import (
        build_model_schemas,
        render_json_document,
        run_directory_generator,
        run_generator,
    )
else:
    from contract_generator_common import (
        build_model_schemas,
        render_json_document,
        run_directory_generator,
        run_generator,
    )

DEFAULT_OUTPUT_PATH: Final = Path("packages/contracts/schema/v1/contracts.schema.json")
OUTPUT_PATH: Final = DEFAULT_OUTPUT_PATH
DEFAULT_STANDALONE_SEARCH_OUTPUT_DIRECTORY: Final = Path("schemas/search/v1")
STANDALONE_SEARCH_OUTPUT_DIRECTORY: Final = DEFAULT_STANDALONE_SEARCH_OUTPUT_DIRECTORY
STANDALONE_SEARCH_SCHEMA_MODELS: Final[tuple[tuple[str, type[ContractModel]], ...]] = (
    ("citation-inspection-v1.schema.json", CitationInspection),
    ("normalized-search-excerpt-v1.schema.json", NormalizedSearchExcerpt),
    ("sanitized-search-request-v1.schema.json", SanitizedSearchRequest),
    ("search-answer-v1.schema.json", SearchAnswer),
    ("search-first-pass-result-v1.schema.json", SearchFirstPassResult),
    ("search-mode-summary-v1.schema.json", SearchModeSummaryV1),
    ("search-receipt-v1.schema.json", SearchReceipt),
    ("search-route-authorization-v1.schema.json", SearchRouteAuthorization),
    ("search-route-consumption-claim-v1.schema.json", SearchRouteConsumptionClaim),
    ("search-source-candidate-v1.schema.json", SearchSourceCandidate),
    ("search-status-v1.schema.json", SearchStatusV1),
    ("web-mode-decision-v1.schema.json", WebModeDecision),
)
STANDALONE_SEARCH_SCHEMA_FILENAMES: Final = tuple(
    filename for filename, _model in STANDALONE_SEARCH_SCHEMA_MODELS
)


def _model_name(model: type[ContractModel]) -> str:
    return f"{model.__module__}.{model.__qualname__}"


def render() -> bytes:
    document: dict[str, object] = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "schema_version": "1.0",
        "models": build_model_schemas(
            registered_contract_models(),
            container_pointer="/models",
        ),
    }
    return render_json_document(document)


def render_standalone_search_schemas() -> dict[str, bytes]:
    rendered: dict[str, bytes] = {}
    for filename, model in STANDALONE_SEARCH_SCHEMA_MODELS:
        rendered[filename] = render_json_document(
            {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "model": _model_name(model),
                "schema": model.model_json_schema(
                    mode="validation",
                    ref_template="#/$defs/{model}",
                ),
                "schema_version": "1.0",
            }
        )
    return rendered


def _standalone_search_output_directory() -> Path:
    if (
        OUTPUT_PATH == DEFAULT_OUTPUT_PATH
        or STANDALONE_SEARCH_OUTPUT_DIRECTORY != DEFAULT_STANDALONE_SEARCH_OUTPUT_DIRECTORY
    ):
        return STANDALONE_SEARCH_OUTPUT_DIRECTORY
    return OUTPUT_PATH.parent.parent / "standalone-search-v1"


def main(argv: Sequence[str] | None = None) -> int:
    aggregate_status = run_generator(
        output_path=OUTPUT_PATH,
        renderer=render,
        argv=argv,
    )
    if aggregate_status != 0:
        return 1
    return run_directory_generator(
        output_directory=_standalone_search_output_directory(),
        expected_names=STANDALONE_SEARCH_SCHEMA_FILENAMES,
        renderer=render_standalone_search_schemas,
        argv=argv,
    )


if __name__ == "__main__":
    raise SystemExit(main())
