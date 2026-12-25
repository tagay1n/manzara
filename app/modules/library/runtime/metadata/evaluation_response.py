"""Validate factual evidence and apply the library's ordered selection rules."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictInt, ValidationError

from app.gemini_model_pool import GeminiModelResponseError
from app.task_runtime.logging import redact

DESCRIPTIONS = {"description", "upstream.summary", "upstream.integrated_description"}
TITLE_OR_DESCRIPTION = DESCRIPTIONS | {"name", "upstream.title"}
EXCERPT_SOURCES = DESCRIPTIONS | {
    "isPartOf", "publisher", "upstream.publisher", "upstream.collection",
}
ISBN_FIELDS = {"isbn", "upstream.isbn"}
HISTORICAL_NEWSPAPERS = {"historical_newspaper_issue", "historical_newspaper_supplement"}
WHOLE_EDITIONS = HISTORICAL_NEWSPAPERS | {"complete_issue"}


class Evaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purpose: Literal[
        "legislation", "administration", "historical_report", "independent_work", "independent_learning",
        "publication_excerpt", "individual_poem", "single_assessment", "loose_reference_list",
        "classroom_activity", "ephemera", "unclear", "conflict",
    ]
    isbn_status: Literal["absent", "this_work", "other_work", "uncertain"]
    publication: Literal[
        "historical_newspaper_issue", "historical_newspaper_supplement",
        "complete_issue", "professional_publisher", "neither", "uncertain",
    ]
    reason: str
    evidence_fields: list[str]
    classification_id: StrictInt | None
    category_reason: str | None

    @property
    def decision(self) -> tuple[str, bool | None]:
        """Return the controlling rule and inclusion, with None reserved for deferral."""
        if self.purpose == "conflict":
            return "conflict", None
        uncertain = self.isbn_status == "uncertain" or self.publication == "uncertain"
        loose_item = self.purpose in {"individual_poem", "loose_reference_list"}
        if loose_item or self.purpose in {"publication_excerpt", "single_assessment"}:
            if self.publication in WHOLE_EDITIONS or self.isbn_status == "this_work":
                return "conflict", None
            if loose_item and self.publication == "professional_publisher":
                return "conflict", None
            if uncertain:
                return "insufficient_evidence", None
            return self.purpose, False
        if self.publication in HISTORICAL_NEWSPAPERS:
            return self.publication, True
        if self.purpose == "historical_report":
            return self.purpose, True
        if self.purpose in {"legislation", "administration"}:
            return self.purpose, False
        if self.isbn_status == "this_work":
            return "isbn", True
        if self.publication == "complete_issue":
            return self.publication, True
        if self.publication == "professional_publisher":
            return self.publication, True
        if self.purpose in {"independent_work", "independent_learning"}:
            return self.purpose, True
        if self.purpose == "unclear" or uncertain:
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
    if rule == "loose_reference_list" and not fields & TITLE_OR_DESCRIPTION:
        raise GeminiModelResponseError("Cite the title or description establishing a bare link or citation list")
    if rule == "single_assessment" and not fields & TITLE_OR_DESCRIPTION:
        raise GeminiModelResponseError("Cite the title or description identifying a single exam or Olympiad paper")
    if rule == "individual_poem":
        if not fields & DESCRIPTIONS and not ("genre" in fields and fields & TITLE_OR_DESCRIPTION):
            raise GeminiModelResponseError("Cite a description or title with genre identifying a loose poem")
        return
    if rule == "publication_excerpt":
        if not fields & TITLE_OR_DESCRIPTION or not fields & EXCERPT_SOURCES:
            raise GeminiModelResponseError("Cite the detached component and its publication or anthology source")
        return
    if applicable is None or rule in {"isbn", "professional_publisher"} or fields & TITLE_OR_DESCRIPTION:
        return
    corroborated = "genre" in fields and fields & {"isPartOf", "audience", "author", "editor"}
    if not ("about" in fields or corroborated):
        raise GeminiModelResponseError("Cite the work's title, description, subject or corroborated genre")


def parse_evaluation_response(raw_response: str, *, metadata: dict, offered: set[int]) -> Evaluation:
    try:
        result = Evaluation.model_validate_json(raw_response)
    except ValidationError as exc:
        raise GeminiModelResponseError(f"Invalid metadata evaluation: {exc}") from exc
    result.reason = " ".join(redact(result.reason).split())
    if not result.reason or len(result.reason) > 300:
        raise GeminiModelResponseError("Evaluation needs a reason of 1 to 300 characters")
    _validate_evidence(result, metadata)
    if result.decision[1]:
        if result.classification_id is not None and result.classification_id not in offered:
            raise GeminiModelResponseError("Choose an offered category ID or return null")
        result.category_reason = " ".join(redact(result.category_reason or "").split())
        if not 1 <= len(result.category_reason) <= 300:
            raise GeminiModelResponseError("Category suggestion needs a reason of 1 to 300 characters")
    elif result.classification_id is not None or result.category_reason is not None:
        raise GeminiModelResponseError("Excluded or deferred evaluation requires null category fields")
    return result
