"""Deterministic Library export archives, verification, and atomic publication."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import shutil
import tarfile
import tempfile
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from app.catalog.preview_policy import validate_preview_dimensions
from app.catalog.schema_org import CONTRACT_VERSION, metadata_contract_issues
from app.modules.library.site_export import (
    PERSON_COMPONENT_FIELDS, ExportStopped, LibraryExport, measure_export_stage, require_category_translations,
)


EXPORT_FORMAT = "manzara-library-export"
EXPORT_VERSION = 1
PRE_WORK_DATES_CONTRACT = "schema-org.v7"
FIRST_PUBLICATION_CONTRACT = "schema-org.v8"
PRE_ISSUE_PAGES_CONTRACT = "schema-org.v9"
EXPORT_BUNDLE_NAME = "library-export-v1.tar.gz"
EXPORT_FILES = (
    "documents.jsonl",
    "entities.jsonl",
    "collections.jsonl",
    "classifications.jsonl",
    "redirects.jsonl",
)


@dataclass(frozen=True)
class PublishedBundle:
    path: Path
    manifest: dict[str, Any]
    sha256: str


def _json_bytes(payload: Any) -> bytes:
    return (
        json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n"
    ).encode("utf-8")


def _jsonl_bytes(records: Sequence[Mapping[str, Any]], should_stop: Callable[[], bool]) -> bytes:
    payloads = []
    for record in records:
        if should_stop():
            raise ExportStopped("Static Library export stopped during bundle preparation")
        payloads.append(_json_bytes(dict(record)))
    return b"".join(payloads)


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _generated_at() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _write_deterministic_tar_gz(
    path: Path, files: Mapping[str, bytes], order: Sequence[str], should_stop: Callable[[], bool]
) -> None:
    with path.open("wb") as raw_handle:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw_handle, mtime=0) as zipped:
            with tarfile.open(fileobj=zipped, mode="w") as archive:
                for name in order:
                    if should_stop():
                        raise ExportStopped("Static Library export stopped during archive preparation")
                    payload = files[name]
                    info = tarfile.TarInfo(name=name)
                    info.size = len(payload)
                    info.mtime = 0
                    info.mode = 0o644
                    info.uid = 0
                    info.gid = 0
                    info.uname = ""
                    info.gname = ""
                    archive.addfile(info, fileobj=_BytesReader(payload, should_stop))


class _BytesReader:
    """Minimal file object accepted by tarfile without another dependency."""

    def __init__(self, value: bytes, should_stop: Callable[[], bool]) -> None:
        self._value = value
        self._offset = 0
        self._should_stop = should_stop

    def read(self, size: int = -1) -> bytes:
        if self._should_stop():
            raise ExportStopped("Static Library export stopped during archive preparation")
        if size < 0:
            size = len(self._value) - self._offset
        result = self._value[self._offset : self._offset + size]
        self._offset += len(result)
        return result


def write_export_bundle(
    export: LibraryExport,
    *,
    destination: Path,
    check_lock: Callable[[], None],
    generated_at: str | None = None,
    should_stop: Callable[[], bool] = lambda: False,
    timings: dict[str, float] | None = None,
) -> PublishedBundle:
    """Verify the staged bundle, then atomically replace only the published file."""
    require_category_translations(export.classifications)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink():
        raise RuntimeError(f"Export destination must not be a symlink: {destination}")
    if destination.exists() and not destination.is_dir():
        raise RuntimeError(f"Export destination must be a directory: {destination}")
    stage = Path(tempfile.mkdtemp(prefix=f".{destination.name}.", dir=destination.parent))
    try:
        record_sets: dict[str, Sequence[Mapping[str, Any]]] = {
            "documents.jsonl": export.documents,
            "entities.jsonl": export.entities,
            "collections.jsonl": export.collections,
            "classifications.jsonl": export.classifications,
            "redirects.jsonl": export.redirects,
        }
        with measure_export_stage(timings, "jsonl_serialization"):
            payloads = {name: _jsonl_bytes(records, should_stop) for name, records in record_sets.items()}
        file_manifest = {
            name: {
                "records": len(record_sets[name]),
                "sha256": _sha256(payloads[name]),
            }
            for name in EXPORT_FILES
        }
        revision_input = "\n".join(
            f"{name}:{file_manifest[name]['sha256']}" for name in EXPORT_FILES
        ).encode("utf-8")
        manifest = {
            "format": EXPORT_FORMAT,
            "version": EXPORT_VERSION,
            "revision": f"sha256:{_sha256(revision_input)}",
            "generated_at": generated_at or _generated_at(),
            "metadata_contract": CONTRACT_VERSION,
            "files": file_manifest,
            "statistics": {
                "documents_published": len(export.documents),
                "documents_excluded": sum(export.exclusions.values()),
                "documents_with_previews": sum(
                    "preview" in item for item in export.documents
                ),
                "exclusion_reasons": export.exclusions,
            },
        }
        payloads["manifest.json"] = _json_bytes(manifest)
        bundle = stage / EXPORT_BUNDLE_NAME
        with measure_export_stage(timings, "archive_compression"):
            _write_deterministic_tar_gz(
                bundle,
                payloads,
                ("manifest.json", *EXPORT_FILES),
                should_stop,
            )
        with measure_export_stage(timings, "archive_verification"):
            verified = verify_export_bundle(bundle, should_stop=should_stop)
        digest = hashlib.sha256()
        with bundle.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                if should_stop():
                    raise ExportStopped("Static Library export stopped before publication")
                digest.update(chunk)
        if should_stop():
            raise ExportStopped("Static Library export stopped before publication")
        destination.mkdir(exist_ok=True)
        published = destination / EXPORT_BUNDLE_NAME
        check_lock()
        os.replace(bundle, published)
        return PublishedBundle(published, verified, digest.hexdigest())
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def verify_export_bundle(path: Path, *, should_stop: Callable[[], bool] = lambda: False) -> dict[str, Any]:
    """Verify a bundle without a database, storage client or static-site build."""
    identifiers: dict[str, set[str]] = {}
    references: dict[str, set[str]] = {name: set() for name in EXPORT_FILES}
    periodical_names: dict[str, str] = {}
    issue_names: set[tuple[str, str]] = set()
    paths: set[str] = set()
    with tarfile.open(path, "r:gz") as archive:
        members = archive.getmembers()
        if [item.name for item in members] != ["manifest.json", *EXPORT_FILES] or not all(item.isfile() for item in members):
            raise ValueError("Invalid Library export archive members")
        with archive.extractfile("manifest.json") as member:
            manifest = json.load(member)
        if (not isinstance(manifest, dict) or manifest.get("format") != EXPORT_FORMAT
                or type(manifest.get("version")) is not int or manifest["version"] != EXPORT_VERSION
                or manifest.get("metadata_contract") not in (
                    PRE_WORK_DATES_CONTRACT, FIRST_PUBLICATION_CONTRACT, PRE_ISSUE_PAGES_CONTRACT, CONTRACT_VERSION,
                )
                or not isinstance(manifest.get("files"), dict) or set(manifest["files"]) != set(EXPORT_FILES)):
            raise ValueError("Unsupported Library export manifest")
        for name in EXPORT_FILES:
            identifiers[name] = set()
            digest, count = hashlib.sha256(), 0
            with archive.extractfile(name) as member:
                for line in member:
                    if should_stop():
                        raise ExportStopped("Static Library export stopped during bundle verification")
                    digest.update(line)
                    record = json.loads(line)
                    _verify_record(name, record, identifiers[name], references, paths, manifest["metadata_contract"])
                    if name == "collections.jsonl" and "name_history" in record:
                        _verify_periodical_history(record, periodical_names)
                    if name == "documents.jsonl" and "name_id" in record.get("periodical_issue", {}):
                        name_id = record["periodical_issue"]["name_id"]
                        if not isinstance(name_id, str):
                            raise ValueError(f"Invalid periodical name reference: {record['id']}")
                        issue_names.add((name_id, record["relations"]["collection_id"]))
                    count += 1
            declared = manifest["files"][name]
            if (not isinstance(declared, dict) or type(declared.get("records")) is not int
                    or declared != {"records": count, "sha256": digest.hexdigest()}):
                raise ValueError(f"Library export checksum/count mismatch: {name}")
    revision_input = "\n".join(f"{name}:{manifest['files'][name]['sha256']}" for name in EXPORT_FILES).encode("utf-8")
    if manifest["revision"] != f"sha256:{_sha256(revision_input)}":
        raise ValueError("Library export revision mismatch")
    for name, required in references.items():
        if required - identifiers[name]:
            raise ValueError(f"Library export contains dangling references to {name}")
    for name_id, collection_id in issue_names:
        if periodical_names.get(name_id) != collection_id:
            raise ValueError(f"Unknown periodical name {name_id} for {collection_id}")
    return manifest


def _is_issue_date(value: Any) -> bool:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", value):
        return False
    try:
        date.fromisoformat(value + "-01" if len(value) == 7 else value)
    except ValueError:
        return False
    return True


def _verify_periodical_issue(record: Mapping[str, Any]) -> None:
    issue = record["periodical_issue"]
    required = {"number", "number_status", "year", "date", "date_end", "cumulative_number"}
    if not isinstance(issue, dict) or not required.issubset(issue):
        raise ValueError(f"Invalid periodical issue fields: {record['id']}")
    number, status, year = issue["number"], issue["number_status"], issue["year"]
    start, end, cumulative = issue["date"], issue["date_end"], issue["cumulative_number"]
    designation = issue.get("designation")
    if (
        not record["relations"].get("collection_id")
        or ("completeness" in issue and issue["completeness"] != "fragment")
        or ("designation" in issue and (not isinstance(designation, str) or not designation.strip()))
        or (number is None and status is not None)
        or (number is not None and (not isinstance(number, str) or status not in ("confirmed", "reported", "provisional")))
        or (year is not None and type(year) is not int)
        or year != record["facets"]["publication_year"]
        or (start is not None and not _is_issue_date(start))
        or (end is not None and (not _is_issue_date(end) or start is None or len(end) != len(start) or end <= start))
        or (cumulative is not None and (not isinstance(cumulative, str) or not re.fullmatch(r"[0-9]+(?:[–-][0-9]+)?", cumulative)))
    ):
        raise ValueError(f"Invalid periodical issue details: {record['id']}")


def _verify_person_name(record):
    display_name = record.get("display_name")
    components = record.get("name_components")
    if (
        not record["id"].startswith("personality:")
        or "name" in record
        or record.get("kind") != "person"
        or not isinstance(display_name, str) or not display_name.strip()
        or not isinstance(components, dict) or components.keys() != set(PERSON_COMPONENT_FIELDS)
        or components["sex"] not in (None, "M", "F")
        or any(value is not None and (not isinstance(value, str) or not value.strip())
               for value in components.values())
    ):
        raise ValueError(f"Invalid personality name details: {record['id']}")


def _valid_period_years(start, end):
    return (
        all(year is None or (type(year) is int and 1 <= year <= 9999) for year in (start, end))
        and (start is None or end is None or start <= end)
    )


def _verify_periodical_history(record, owners):
    periods = record["name_history"]
    if record.get("kind") != "periodical" or not isinstance(periods, list) or not periods:
        raise ValueError(f"Invalid periodical history: {record['id']}")
    for period in periods:
        if not isinstance(period, dict) or set(period) != {"id", "name", "start_year", "end_year"}:
            raise ValueError(f"Invalid periodical name fields: {record['id']}")
        identifier, name = period["id"], period["name"]
        if (not isinstance(identifier, str) or not re.fullmatch(r"periodical-name:[1-9][0-9]*", identifier)
                or identifier in owners or not isinstance(name, str) or not name.strip()
                or not _valid_period_years(period["start_year"], period["end_year"])):
            raise ValueError(f"Invalid or duplicate periodical name period: {record['id']}")
        owners[identifier] = record["id"]


def _verify_publisher_history(record):
    periods = record["name_history"]
    aliases = record.get("aliases")
    if (not record["id"].startswith("publisher:") or not isinstance(periods, list)
            or not periods or not isinstance(aliases, list)):
        raise ValueError("Invalid publisher history")
    for period in periods:
        if not isinstance(period, dict) or set(period) != {"name", "start_year", "end_year"}:
            raise ValueError("Invalid publisher name period")
        name, start, end = period["name"], period["start_year"], period["end_year"]
        if (not isinstance(name, str) or not name.strip() or name not in aliases
                or not _valid_period_years(start, end)):
            raise ValueError("Invalid publisher name or years")


def _verify_work(work: Mapping[str, Any], contract: str, identifier: str) -> None:
    # Older bundles remain verifiable without admitting the retired field in new metadata.
    if isinstance(work, dict) and contract == FIRST_PUBLICATION_CONTRACT and "firstPublishedYear" in work:
        work = dict(work)
        first = work.pop("firstPublishedYear")
        created, published = work.get("dateCreated"), work.get("datePublished")
        if first is not None and (
            not isinstance(first, str) or not re.fullmatch(r"[0-9]{4}", first) or first == "0000"
            or (isinstance(created, str) and created[:4] > first)
            or (isinstance(published, str) and first > published)
        ):
            raise ValueError(f"Invalid exported metadata: {identifier}")
    if metadata_contract_issues(work) or (contract == PRE_WORK_DATES_CONTRACT and "dateCreated" in work):
        raise ValueError(f"Invalid exported metadata: {identifier}")
    if contract != CONTRACT_VERSION and work.get("@type") == "PublicationIssue" and "numberOfPages" in work:
        raise ValueError(f"Invalid exported metadata: {identifier}")


def _verify_record(name, record, identifiers, references, paths, contract):
    if not isinstance(record, dict):
        raise ValueError(f"Library export record must be an object: {name}")
    if name == "redirects.jsonl":
        raise ValueError("Library export redirects are not implemented")
    identifier, path = record.get("id"), record.get("path")
    if not isinstance(identifier, str) or not identifier or identifier in identifiers:
        raise ValueError(f"Duplicate/invalid Library export ID: {name}")
    if not isinstance(path, str) or not path.startswith("/") or path in paths:
        raise ValueError(f"Duplicate/invalid Library export path: {name}")
    identifiers.add(identifier)
    paths.add(path)
    if "display_name" in record or "name_components" in record:
        if name != "entities.jsonl":
            raise ValueError("Personality name details must belong to an entity")
        _verify_person_name(record)
    if "name_history" in record and name != "collections.jsonl":
        if name != "entities.jsonl":
            raise ValueError("Publisher history must belong to an entity")
        _verify_publisher_history(record)
    if name == "documents.jsonl":
        _verify_work(record["work"], contract, identifier)
        if "preview" in record:
            for page in record["preview"]["pages"]:
                if "dimensions" in page:
                    validate_preview_dimensions(page["dimensions"])
        if "periodical_issue" in record:
            _verify_periodical_issue(record)
        relations = record["relations"]
        if "collection_role" in relations:
            role = relations["collection_role"]
            if not relations.get("collection_id") or not isinstance(role, str) or not role.strip():
                raise ValueError(f"Invalid collection role: {identifier}")
            if "periodical_issue" in record:
                legacy_fragment = "completeness" in record["periodical_issue"]
                if role not in ("issue", "fragment") or (legacy_fragment and role != "fragment"):
                    raise ValueError(f"Inconsistent periodical role: {identifier}")
        entities = {credit["entity_id"] for credit in relations["contributors"] if credit["entity_id"]}
        if relations["publisher_id"]:
            entities.add(relations["publisher_id"])
        references["entities.jsonl"].update(entities)
        for relation, filename in (("collection_id", "collections.jsonl"), ("classification_id", "classifications.jsonl")):
            if relations[relation]:
                references[filename].add(relations[relation])
    if name in {"collections.jsonl", "classifications.jsonl"}:
        if name == "collections.jsonl" and "kind" in record and record["kind"] not in ("periodical", "collection"):
            raise ValueError(f"Invalid Library export collection kind: {identifier}")
        documents = record["document_ids"]
        if (len(set(documents)) != len(documents) or type(record["document_count"]) is not int
                or record["document_count"] != len(documents)):
            raise ValueError(f"Invalid Library export membership: {identifier}")
        references["documents.jsonl"].update(documents)
