"""Evidence request assembly and response parsing, independent of run orchestration."""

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
from app.modules.library.runtime.metadata.evaluation_evidence import EvaluationSample, prepare_evaluation_request
from app.modules.library.runtime.metadata.evaluation_response import _parse_evaluation_response
from app.modules.library.runtime.metadata.evaluation_types import Evaluation, EvaluationTask


@dataclass(frozen=True)
class PreparedMetadataRequest:
    contents: list[dict[str, str]]
    files: dict[Path, str]
    response_schema: type[BaseModel]
    parse: Callable[[str], dict | Evaluation]
    sample: EvaluationSample | None = None


def prepare_processing_request(candidate: MetadataExtractionCandidate, source: MetadataSource, primary_s3, *, mode, workspace, storage,
                               settings, known, log, config, force_visual=False, supplemental=False) -> PreparedMetadataRequest:
    if mode == 'extract':
        request = prepare_metadata_request(candidate, workspace=workspace,
            storage=storage, primary_s3=primary_s3,
            first_pages=settings['first_pages'], last_pages=settings['last_pages'])
        return PreparedMetadataRequest(list(request.contents), request.files, ExtractedMetadata, parse_metadata_response)
    doc = EvaluationTask(md5=source['md5'], publication_id=source['publication_id'], schema_org=source['schema_org'])
    prompt, files, sample = prepare_evaluation_request(candidate, source['schema_org'], workspace=workspace,
        storage=storage, primary_s3=primary_s3, known=known, log=log,
        force_visual=force_visual, supplemental=supplemental)
    return PreparedMetadataRequest(prompt, files, Evaluation,
        partial(_parse_evaluation_response, doc=doc, config=config), sample)
