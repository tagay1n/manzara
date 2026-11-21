"""Run-scoped evaluation evidence using verified primary storage only."""

from app.modules.library.metadata_evidence import create_visual_slice, load_verified_text_slice
from app.modules.library.runtime.metadata.evaluation_patch import _collect_patch_fields
from app.modules.library.runtime.metadata.evaluation_text import (
    _build_content_excerpt,
    _drop_none_values,
)
from app.modules.library.runtime.metadata.fields import extract_flat_fields
from app.modules.library.runtime.prompts.metadata_evaluation import (
    build_library_applicability_prompt,
)
from app.modules.library.upstream_metadata import sanitize_upstream_metadata
from app.runtime_config import config_integer


def prepare_evaluation_request(candidate, schema_org, *, workspace, storage, primary_s3, known, log,
                               first_pages, last_pages):
    excerpt = None
    files = {}
    if candidate.content_url and candidate.mime_type != 'image/vnd.djvu':
        try:
            text = load_verified_text_slice(
                candidate, workspace=workspace, storage=storage, primary_s3=primary_s3,
            )
            excerpt = _build_content_excerpt(text, config_integer("metadata", "evaluation_excerpt_chars"))
        except Exception as exc:
            if candidate.mime_type != 'application/pdf':
                raise
            log(f'Evaluation text unavailable md5={candidate.md5}; trying PDF evidence: {exc}')
    if excerpt is None:
        if candidate.mime_type not in {'application/pdf', 'image/vnd.djvu'}:
            raise ValueError(f'No usable evaluation content for {candidate.md5}')
        slice_path = workspace / candidate.md5 / 'slice-for-eval.pdf'
        create_visual_slice(
            candidate, slice_path, storage=storage, primary_s3=primary_s3,
            first_pages=first_pages, last_pages=last_pages,
        )
        files[slice_path] = 'application/pdf'
    flat = extract_flat_fields(schema_org)
    payload = _drop_none_values({
        'title': flat['title'], 'author': flat['author'], 'publisher': flat['publisher'],
        'genre': flat['genre'], 'publish_year': flat['publish_year'], 'isbn': flat['isbn'],
        'page_count': schema_org.get('numberOfPages'), 'inLanguage': schema_org.get('inLanguage'),
        'upstream_metadata': sanitize_upstream_metadata(candidate.upstream_metadata),
        'pdf_slice_attached': bool(files), 'work_type': schema_org.get('@type'),
        'missing_fields': _collect_patch_fields(schema_org),
        'known_classifications': [{'ddc': row['ddc'], 'path': row['path']} for row in known],
    })
    payload['work_type'] = schema_org.get('@type')
    if payload['work_type'] != 'Book':
        payload.pop('isbn', None)
    return build_library_applicability_prompt(payload, content_excerpt=excerpt), files
