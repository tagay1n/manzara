"""Validate factual evidence and apply the library's ordered selection rules."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from app.gemini_model_pool import GeminiModelResponseError
from app.task_runtime.logging import redact

from .evaluation_classification import normalize_library_classification

TITLE_OR_DESCRIPTION = {
    "name", "description", "upstream.title", "upstream.summary",
    "upstream.integrated_description",
}
ISBN_FIELDS = {"isbn", "upstream.isbn"}
HISTORICAL_NEWSPAPERS = {"historical_newspaper_issue", "historical_newspaper_supplement"}
WHOLE_EDITIONS = HISTORICAL_NEWSPAPERS | {"complete_issue"}


class Evaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purpose: Literal[
        "legislation", "administration", "historical_report", "independent_work", "independent_learning",
        "classroom_activity", "ephemera", "unclear", "conflict",
    ]
    isbn_status: Literal["absent", "this_work", "other_work", "uncertain"]
    publication: Literal[
        "historical_newspaper_issue", "historical_newspaper_supplement",
        "complete_issue", "professional_publisher", "neither", "uncertain",
    ]
    reason: str
    evidence_fields: list[str]
    library_ddc: str | None
    library_path: list[str] | None

    @property
    def decision(self) -> tuple[str, bool | None]:
        """Return the controlling rule and inclusion, with None reserved for deferral."""
        if self.purpose == "conflict":
            return "conflict", None
        if self.publication in HISTORICAL_NEWSPAPERS:
            return self.publication, True
        if self.purpose == "historical_report":
            return self.purpose, True
        if self.purpose in {"legislation", "administration"}:
            return self.purpose, False
        if self.isbn_status == "this_work":
            return "isbn", True
        if self.publication in {"complete_issue", "professional_publisher"}:
            return self.publication, True
        if self.purpose in {"independent_work", "independent_learning"}:
            return self.purpose, True
        if self.purpose == "unclear" or self.isbn_status == "uncertain" or self.publication == "uncertain":
            return "insufficient_evidence", None
        return self.purpose, False

    def report(self) -> dict:
        rule, applicable = self.decision
        return {**self.model_dump(mode="json"), "rule": rule, "applicable": applicable}


def _validate_evidence(result: Evaluation, metadata: dict) -> None:
    fields = set(result.evidence_fields)
    if not fields or fields - metadata.keys():
        raise GeminiModelResponseError("Cite the supplied metadata fields supporting the decision")
    if ISBN_FIELDS & metadata.keys():
        if result.isbn_status == "absent" or not fields & ISBN_FIELDS:
            raise GeminiModelResponseError("Cite and assess the supplied ISBN")
    elif result.isbn_status != "absent":
        raise GeminiModelResponseError("No validated ISBN was supplied")

    if result.publication == "professional_publisher":
        publisher = metadata.get("publisher") or {}
        organization = "publisher" in fields and publisher.get("@type") == "Organization"
        if not organization and not fields & {"upstream.publisher", "upstream.integrated_description"}:
            raise GeminiModelResponseError("Cite the issuing publisher's organizational credit or imprint")
    if result.publication in WHOLE_EDITIONS and not fields & TITLE_OR_DESCRIPTION:
        raise GeminiModelResponseError("Cite the title or description identifying a whole issue or supplement")
    if result.purpose == "historical_report" and not fields & TITLE_OR_DESCRIPTION:
        raise GeminiModelResponseError("Cite the title or description supporting independent historical analysis")

    rule, applicable = result.decision
    if applicable is None or rule in {"isbn", "professional_publisher"} or fields & TITLE_OR_DESCRIPTION:
        return
    corroborated = "genre" in fields and fields & {"isPartOf", "audience", "author", "editor"}
    if not ("about" in fields or corroborated):
        raise GeminiModelResponseError("Cite the work's title, description, subject or corroborated genre")


def parse_evaluation_response(raw_response: str, *, metadata: dict) -> Evaluation:
    try:
        result = Evaluation.model_validate_json(raw_response)
    except ValidationError as exc:
        raise GeminiModelResponseError(f"Invalid metadata evaluation: {exc}") from exc
    result.reason = " ".join(redact(result.reason).split())
    if not result.reason or len(result.reason) > 300:
        raise GeminiModelResponseError("Evaluation needs a reason of 1 to 300 characters")
    _validate_evidence(result, metadata)
    if result.decision[1]:
        result.library_ddc, result.library_path = normalize_library_classification(
            result.library_ddc, result.library_path,
        )
    elif result.library_ddc is not None or result.library_path is not None:
        raise GeminiModelResponseError("Excluded or uncertain evaluation requires null classification")
    return result
