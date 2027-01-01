"""Stable, public, database-independent Library export contract."""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
from itertools import zip_longest
from time import perf_counter
from typing import Any, Callable, Iterable, Mapping
from urllib.parse import urlparse

from app.document_storage import object_url, parse_object_url
from app.catalog.metadata_projection import read_publication_year
from app.catalog.preview_policy import validate_preview_dimensions
from app.catalog.schema_org import (
    metadata_contract_issues,
)
from app.modules.library.previews import medium_preview_key


_MD5_RE = re.compile(r"^[0-9a-f]{32}$")
_SLUG_SPACES_RE = re.compile(r"[\s_]+", flags=re.UNICODE)
_SLUG_CLEAN_RE = re.compile(r"[^\w-]+", flags=re.UNICODE)
_TEMPORARILY_HIDDEN_SOURCE = "/neurotatarlar/kitaplar/monocorpus/_1st_priority_for_OCR/Чыганак/Ильяс"


@dataclass(frozen=True)
class ExportStorage:
    """Public storage locations allowed to appear in a static export."""

    endpoint_url: str
    public_document_bucket: str
    public_preview_bucket: str
    public_content_bucket: str = ""

    def __post_init__(self):
        endpoint = urlparse(self.endpoint_url)
        if (endpoint.scheme not in {"http", "https"} or not endpoint.hostname
                or endpoint.username is not None or endpoint.password is not None
                or endpoint.query or endpoint.fragment or endpoint.path not in {"", "/"}):
            raise ValueError("Static Library export requires a public S3 endpoint without credentials or a path")
        if not self.public_document_bucket:
            raise ValueError("Static Library export requires documents.primary_storage.bucket.public")
        for bucket in (self.public_document_bucket, self.public_preview_bucket, self.public_content_bucket):
            if bucket and ("/" in bucket or "\\" in bucket or bucket.strip() != bucket):
                raise ValueError("Invalid public export bucket")


@dataclass
class LibraryExport:
    """In-memory, version-independent result used by the bundle writer."""

    documents: list[dict[str, Any]] = field(default_factory=list)
    entities: list[dict[str, Any]] = field(default_factory=list)
    collections: list[dict[str, Any]] = field(default_factory=list)
    classifications: list[dict[str, Any]] = field(default_factory=list)
    redirects: list[dict[str, Any]] = field(default_factory=list)
    exclusions: dict[str, int] = field(default_factory=dict)


class ExportStopped(RuntimeError):
    """Raised at a safe document boundary before a bundle is published."""


@contextmanager
def measure_export_stage(timings: dict[str, float] | None, stage: str):
    started = perf_counter()
    yield
    if timings is not None:
        timings[stage] = perf_counter() - started


def _as_mapping(value: Any) -> dict[str, Any]:
    if isinstance(value, Mapping):
        return dict(value)
    if isinstance(value, str) and value.strip():
        try:
            decoded = json.loads(value)
        except json.JSONDecodeError:
            return {}
        return dict(decoded) if isinstance(decoded, Mapping) else {}
    return {}


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return list(value) if isinstance(value, list) else [value]


def _category_levels(value: Any) -> list[Any]:
    """Keep empty and invalid levels in place for one-based diagnostics."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return []
    if not isinstance(value, list):
        return []
    return [part.strip() if isinstance(part, str) else part for part in value]


class CategoryTranslationError(ValueError):
    def __init__(self, issues: list[dict[str, Any]]) -> None:
        self.issues = issues
        super().__init__(
            f"Export blocked by {len(issues)} incomplete Tatar category paths. "
            "Review library.category_translation_issues and correct label_tt."
        )


def require_category_translations(classifications: Iterable[Mapping[str, Any]]) -> None:
    issues = []
    for item in classifications:
        labels = _as_mapping(item.get("labels"))
        en, tt = labels.get("en"), labels.get("tt")
        en = en if isinstance(en, list) else []
        tt = tt if isinstance(tt, list) else []
        invalid = []
        for level, (source, value) in enumerate(zip_longest(en, tt), 1):
            if (not isinstance(source, str) or not source.strip()
                    or not isinstance(value, str) or not re.search("[А-Яа-яЁёӘәӨөҮүҖҗҢңҺһ]", value)
                    or source.strip().casefold() == value.strip().casefold()):
                invalid.append(level)
        if invalid or not en:
            issues.append({
                "classification_id": item["id"], "ddc": item["ddc"], "path_en": en,
                "path_tt": tt, "invalid_levels": invalid, "document_count": item["document_count"],
            })
    if issues:
        raise CategoryTranslationError(issues)


def _slug(value: Any, fallback: str) -> str:
    normalized = unicodedata.normalize("NFC", str(value or "")).casefold().strip()
    normalized = _SLUG_SPACES_RE.sub("-", normalized)
    normalized = _SLUG_CLEAN_RE.sub("", normalized).strip("-")
    return normalized or fallback


def _normalize_public_text(value: Any) -> Any:
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, list):
        return [_normalize_public_text(item) for item in value]
    if isinstance(value, dict):
        return {key: _normalize_public_text(item) for key, item in value.items()}
    return value


PERSON_COMPONENT_FIELDS = (
    "surname_full", "surname_initial", "name_full", "name_initial",
    "father_name_full", "father_name_initial", "sex", "title",
)


def _person_display_name(name: str, source: Mapping[str, Any]) -> str:
    surname = source.get("surname_full") or source.get("surname_initial")
    given = source.get("name_full") or source.get("name_initial")
    if surname and given and (name == f"{surname} {given}" or name.startswith(f"{surname} {given} ")):
        return f"{given} {surname}"
    return name


def _person_components(source: Mapping[str, Any], aliases: list[str]) -> dict[str, Any]:
    components = {key: source.get(key) for key in PERSON_COMPONENT_FIELDS}
    suffix = {"M": "улы", "F": "кызы"}.get(components["sex"])
    if not suffix or components["father_name_full"] or components["father_name_initial"]:
        return components

    # A literary name can differ in both surname and given name. Keep the
    # confirmed biographical form together, without mixing the two identities.
    candidates = [alias.split() for alias in aliases if alias.endswith(f" {suffix}")]
    if len(candidates) == 1 and len(candidates[0]) == 4:
        surname, given, father, _ = candidates[0]
        if all(len(part) > 1 and part.isalpha() for part in (surname, given, father)):
            components.update(surname_full=surname, surname_initial=None,
                              name_full=given, name_initial=None, father_name_full=father)
    return components


def _entity_path(entity_type: str, name: str, catalog_id: int) -> str:
    segment = "authors" if entity_type == "personality" else "publishers"
    return f"/{segment}/{_slug(name, segment[:-1])}--{catalog_id}/"


def _public_object_url(
    raw_url: Any,
    *,
    storage: ExportStorage,
    bucket: str,
) -> str | None:
    value = str(raw_url or "").strip()
    parsed = urlparse(value)
    if (not value or parsed.query or parsed.fragment
            or parsed.username is not None or parsed.password is not None):
        return None
    location = parse_object_url(value, storage.endpoint_url)
    if not location or location[0] != bucket:
        return None
    return object_url(storage.endpoint_url, location[0], location[1])


def _public_reference_url(value: Any, storage: ExportStorage) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.query
            or parsed.username is not None or parsed.password is not None):
        return False
    if parsed.netloc == urlparse(storage.endpoint_url).netloc:
        location = parse_object_url(value, storage.endpoint_url)
        return bool(location and location[0] in {
            storage.public_document_bucket, storage.public_preview_bucket, storage.public_content_bucket,
        })
    return True


def _public_metadata(value: Any, storage: ExportStorage) -> Any:
    """Drop unsafe URL fields without exporting storage/source evidence."""
    if isinstance(value, list):
        return [_public_metadata(item, storage) for item in value]
    if not isinstance(value, dict):
        return value
    result = {}
    for key, item in value.items():
        if key == "url" or (key == "inDefinedTermSet" and isinstance(item, str)):
            urls = [url for url in _as_list(item) if _public_reference_url(url, storage)]
            if urls or isinstance(item, list):
                result[key] = urls if isinstance(item, list) else urls[0]
        else:
            result[key] = _public_metadata(item, storage)
    return result


def _exclusion_reason(row: Mapping[str, Any], storage: ExportStorage) -> str | None:
    digest = str(row.get("md5") or "").strip().lower()
    if not _MD5_RE.fullmatch(digest):
        return "invalid_md5"
    if row.get("inclusion") != "included":
        return "not_included"
    if row.get("selected") is not True:
        return "not_selected"
    if row.get("has_active_cleanup") is True:
        return "active_cleanup"
    if row.get("complete") is not True:
        return "not_full"
    if row.get("restricted") is not False:
        return "sharing_restricted"
    if row.get("mime_type") != "application/pdf":
        return "non_pdf"
    if row.get("metadata_present") is not True:
        return "metadata_not_extracted"
    if row.get("evaluated") is not True:
        return "not_evaluated"
    if row.get("library_reviewed") is not True:
        return "not_library_reviewed"
    if row.get("primary_storage_size") is None or row.get(
        "primary_storage_verified_at"
    ) is None:
        return "unverified_storage"
    if not _public_object_url(
        row.get("document_url"),
        storage=storage,
        bucket=storage.public_document_bucket,
    ):
        return "not_public_storage"
    schema_org = _as_mapping(row.get("schema_org"))
    if not schema_org or metadata_contract_issues(schema_org):
        return "invalid_metadata"
    return None


def _preview(row: Mapping[str, Any], storage: ExportStorage) -> dict[str, Any] | None:
    preview = row.get("preview")
    if not preview or preview["private"] is not False or not storage.public_preview_bucket:
        return None
    pages = []
    roles, numbers = set(), set()
    count = preview["source_page_count"]
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError(f"Invalid preview page count for {row['md5']}")
    for page in preview["pages"]:
        role, number = page["role"], page["page_number"]
        if (role not in {"first", "second", "last"} or role in roles or number in numbers
                or isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= count):
            raise ValueError(f"Invalid preview page selection for {row['md5']}")
        urls = {}
        for variant in ("small", "large"):
            key = page[f"{variant}_key"]
            if (not isinstance(key, str) or not key.strip() or key.startswith("/")
                    or "\\" in key or any(part in {".", "..", ""} for part in key.split("/"))):
                raise ValueError(f"Invalid preview object key for {row['md5']}")
            urls[f"{variant}_url"] = object_url(storage.endpoint_url, storage.public_preview_bucket, key)
        medium_key = medium_preview_key(page["small_key"], page["large_key"])
        urls["medium_url"] = object_url(storage.endpoint_url, storage.public_preview_bucket, medium_key)
        preview_page = {"role": role, "page_number": number, **urls}
        dimensions = page.get("dimensions")
        if dimensions is not None:
            validate_preview_dimensions(dimensions)
            preview_page["dimensions"] = dimensions
        pages.append(preview_page)
        roles.add(role)
        numbers.add(number)
    return {"source_page_count": count, "pages": pages} if pages else None


def _language_facets(value: Any) -> list[str]:
    if not isinstance(value, str):
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def _document_credits(
    credits: Iterable[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], str | None]:
    contributors = []
    publisher_id = None
    for credit in credits:
        entity_type = "publisher" if credit["role"] == "publisher" else "personality"
        entity_id = f"{entity_type}:{credit['entity_id']}" if credit["entity_id"] is not None else None
        if credit["role"] == "publisher":
            publisher_id = entity_id
        else:
            contributors.append({"entity_id": entity_id, "property": credit["role"],
                "role_name": credit["role_name"], "source_name": credit["raw_name"],
                "display_name": credit["display_name"]})
    return contributors, publisher_id


def _build_document(
    row: Mapping[str, Any],
    *,
    storage: ExportStorage,
    contributors: list[dict[str, Any]],
    publisher_id: str | None,
) -> dict[str, Any]:
    digest = str(row["md5"]).lower()
    work = deepcopy(_as_mapping(row.get("schema_org")))
    title = str(work.get("name") or "").strip()
    collection_id = int(row.get("collection_id") or 0)
    if not row.get("collection_include"):
        collection_id = 0
    classification_id = int(row.get("classification_id") or 0)
    content_url = None
    if storage.public_content_bucket and row.get("content_verified_at") is not None:
        content_url = _public_object_url(
            row.get("content_url"),
            storage=storage,
            bucket=storage.public_content_bucket,
        )
    genres = [
        str(item).strip()
        for item in _as_list(work.get("genre"))
        if isinstance(item, str) and item.strip()
    ]
    record: dict[str, Any] = {
        "id": f"document:{digest}",
        "md5": digest,
        "path": f"/books/{_slug(title, 'document')}--{digest[:8]}/",
        "work": work,
        "file": {
            "mime_type": str(row.get("mime_type") or "application/octet-stream"),
            "size": int(row["primary_storage_size"]),
            "download_url": _public_object_url(
                row.get("document_url"),
                storage=storage,
                bucket=storage.public_document_bucket,
            ),
            "content_url": content_url,
        },
        "relations": {
            "contributors": contributors,
            "publisher_id": publisher_id,
            "collection_id": f"collection:{collection_id}" if collection_id else None,
            "classification_id": (
                f"classification:{classification_id}" if classification_id else None
            ),
        },
        "facets": {
            "languages": _language_facets(work.get("inLanguage")),
            "genres": genres,
            "publication_year": read_publication_year(work.get("datePublished")),
            "work_type": str(work.get("@type") or ""),
        },
    }
    role = row.get("collection_role")
    if collection_id and role is not None:
        record["relations"]["collection_role"] = role
    if collection_id and row.get("collection_kind") == "periodical" and role in ("issue", "fragment"):
        record["periodical_issue"] = {
            "number": row["issue_number"],
            "number_status": row["issue_number_status"],
            "year": record["facets"]["publication_year"],
            "date": row["issue_date"],
            "date_end": row["issue_date_end"],
            "cumulative_number": row["cumulative_number"],
        }
        if row.get("issue_designation") is not None:
            record["periodical_issue"]["designation"] = row["issue_designation"]
        if row.get("periodical_name_id") is not None:
            record["periodical_issue"]["name_id"] = f"periodical-name:{row['periodical_name_id']}"
    preview = _preview(row, storage)
    if preview:
        record["preview"] = preview
    return record


def _periodical_history(periods):
    return [
        {
            "id": f"periodical-name:{period['name_id']}",
            "name": period["name"],
            "start_year": period["start_year"],
            "end_year": period["end_year"],
        }
        for period in periods
    ]


def build_library_export(
    candidates: Iterable[Mapping[str, Any]],
    *,
    entities: Iterable[Mapping[str, Any]],
    storage: ExportStorage,
    should_stop: Callable[[], bool] = lambda: False,
    log: Callable[[str], None] = lambda _message: None,
    progress: Callable[..., None] = lambda *_args, **_kwargs: None,
) -> LibraryExport:
    """Transform database-shaped rows into the stable public export domain."""
    entity_rows = [dict(row) for row in entities]
    exclusions: Counter[str] = Counter()
    documents: list[dict[str, Any]] = []
    entity_document_counts: Counter[str] = Counter()
    collection_rows: dict[int, dict[str, Any]] = {}
    classification_rows: dict[int, dict[str, Any]] = {}

    for current, row_value in enumerate(candidates, 1):
        if should_stop():
            raise ExportStopped("Static Library export stopped before publication")
        row = dict(row_value)
        row["schema_org"] = _public_metadata(_as_mapping(row.get("schema_org")), storage)
        reason = _exclusion_reason(row, storage)
        if reason:
            exclusions[reason] += 1
            log(f"static library export: exclude md5={row.get('md5')} reason={reason}")
            progress({"phase": "processing", "current": current, "published": len(documents), "excluded": sum(exclusions.values())})
            continue
        contributors, publisher_id = _document_credits(row["contributions"])
        used_entities = {credit["entity_id"] for credit in contributors if credit["entity_id"]}
        if publisher_id:
            used_entities.add(publisher_id)
        entity_document_counts.update(used_entities)

        ya_path = str(row.get("ya_path") or "")
        if ya_path == _TEMPORARILY_HIDDEN_SOURCE or ya_path.startswith(_TEMPORARILY_HIDDEN_SOURCE + "/"):
            reason = "temporary_source_exclusion"
            exclusions[reason] += 1
            log(f"static library export: exclude md5={row['md5']} reason={reason}")
            progress({"phase": "processing", "current": current, "published": len(documents), "excluded": sum(exclusions.values())})
            continue
        document = _build_document(row, storage=storage, contributors=contributors, publisher_id=publisher_id)
        documents.append(document)
        log(f"static library export: include md5={row['md5']}")
        progress({"phase": "processing", "current": current, "published": len(documents), "excluded": sum(exclusions.values())})
        document_id = str(document["id"])

        collection_id = int(row.get("collection_id") or 0)
        if collection_id and row.get("collection_include"):
            item = collection_rows.setdefault(
                collection_id,
                {
                    "id": f"collection:{collection_id}",
                    "name": str(row.get("collection_title") or "").strip(),
                    "kind": "periodical" if row["collection_kind"] == "periodical" else "collection",
                    "document_ids": [],
                },
            )
            item["document_ids"].append(document_id)
            if item["kind"] == "periodical" and "name_history" not in item and row.get("periodical_history"):
                item["name_history"] = _periodical_history(row["periodical_history"])

        classification_id = int(row.get("classification_id") or 0)
        if classification_id:
            item = classification_rows.setdefault(
                classification_id,
                {
                    "id": f"classification:{classification_id}",
                    "ddc": str(row.get("ddc") or "").strip(),
                    "labels": {
                        "en": _category_levels(row.get("path_en")),
                        "tt": _category_levels(row.get("path_tt")),
                    },
                    "document_ids": [],
                },
            )
            item["document_ids"].append(document_id)

    documents.sort(key=lambda item: str(item["id"]))
    by_entity_id = {}
    alias_names: dict[str, set[str]] = {}
    publisher_history: dict[str, list[dict[str, Any]]] = {}
    for row in entity_rows:
        entity_id = f"{row['entity_type']}:{row['entity_id']}"
        by_entity_id[entity_id] = row
        alias_names.setdefault(entity_id, set()).add(row["alias_name"])
        if row["entity_type"] == "publisher" and row.get("historical"):
            publisher_history.setdefault(entity_id, []).append({
                "name": row["alias_name"], "start_year": row["start_year"], "end_year": row["end_year"],
            })
    exported_entities: list[dict[str, Any]] = []
    for entity_id in sorted(entity_document_counts):
        source = by_entity_id[entity_id]
        entity_type = str(source["entity_type"])
        catalog_id = int(source["entity_id"])
        name = str(source.get("display_name") or "").strip()
        entity = {
            "id": entity_id,
            "kind": source["kind"],
            "path": _entity_path(entity_type, name, catalog_id),
            "aliases": sorted(alias_names.get(entity_id, set()), key=lambda name: (name.casefold(), name)),
            "document_count": entity_document_counts[entity_id],
        }
        if entity_type == "personality" and source["kind"] == "person":
            entity["display_name"] = _person_display_name(name, source)
            entity["name_components"] = _person_components(source, entity["aliases"])
        else:
            entity["name"] = name
        if periods := publisher_history.get(entity_id):
            entity["name_history"] = sorted(periods, key=lambda period: (
                period["start_year"] or 0, period["end_year"] or 10000, period["name"],
            ))
        exported_entities.append(entity)

    collections: list[dict[str, Any]] = []
    for collection_id, item in sorted(collection_rows.items()):
        item["document_ids"].sort()
        item["document_count"] = len(item["document_ids"])
        item["path"] = (
            f"/collections/{_slug(item['name'], 'collection')}--{collection_id}/"
        )
        collections.append(item)

    classifications: list[dict[str, Any]] = []
    for classification_id, item in sorted(classification_rows.items()):
        item["document_ids"].sort()
        item["document_count"] = len(item["document_ids"])
        path_parts = item["labels"].get("en") or [item["ddc"]]
        path_slug = "/".join(_slug(part, "category") for part in path_parts)
        item["path"] = f"/categories/{path_slug}--{classification_id}/"
        classifications.append(item)

    return LibraryExport(
        documents=_normalize_public_text(documents),
        entities=_normalize_public_text(exported_entities),
        collections=_normalize_public_text(collections),
        classifications=_normalize_public_text(classifications),
        redirects=[],
        exclusions=dict(sorted(exclusions.items())),
    )


__all__ = [
    "CategoryTranslationError", "ExportStorage", "ExportStopped", "LibraryExport",
    "build_library_export", "require_category_translations",
]
