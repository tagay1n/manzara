"""Prepare extraction from source files or evaluation from stored metadata."""

from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Callable

from pydantic import BaseModel

from app.catalog.metadata_records import MetadataSource
from app.modules.library.metadata_evidence import MetadataExtractionCandidate
from app.modules.library.metadata_extraction import (
    ExtractedMetadata, parse_metadata_response, prepare_metadata_request,
)
from app.modules.library.runtime.metadata.evaluation_classification import category_choices
from app.modules.library.runtime.metadata.evaluation_response import Evaluation, parse_evaluation_response
from app.modules.library.runtime.prompts.metadata_evaluation import (
    build_library_applicability_prompt, evaluation_metadata,
)


@dataclass(frozen=True)
class PreparedMetadataRequest:
    contents: list[dict[str, str]]
    files: dict[Path, str]
    response_schema: type[BaseModel]
    parse: Callable[[str], dict | Evaluation]


def prepare_extraction_request(candidate: MetadataExtractionCandidate, primary_s3, *, workspace, storage,
                               settings) -> PreparedMetadataRequest:
    request = prepare_metadata_request(candidate, workspace=workspace,
        storage=storage, primary_s3=primary_s3,
        first_pages=settings['first_pages'], last_pages=settings['last_pages'])
    return PreparedMetadataRequest(list(request.contents), request.files, ExtractedMetadata, parse_metadata_response)


def prepare_evaluation_request(source: MetadataSource, known: list[dict]) -> PreparedMetadataRequest:
    choices = category_choices(source, known)
    metadata = evaluation_metadata(source["schema_org"], source["upstream_metadata"])
    return PreparedMetadataRequest(
        build_library_applicability_prompt(metadata, choices), {}, Evaluation,
        partial(parse_evaluation_response, metadata=metadata, offered={row["id"] for row in choices}),
    )
