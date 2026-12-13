"""Run-scoped evaluation evidence using verified primary storage only."""

from dataclasses import dataclass
from functools import partial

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


@dataclass(frozen=True)
class EvaluationSample:
    total_pages: int
    indexes: list[int]

    @property
    def is_complete(self) -> bool:
        return len(self.indexes) == self.total_pages


def _select_evaluation_pages(page_count: int, *, supplemental: bool) -> list[int]:
    if page_count <= 6:
        return list(range(page_count))
    last_index = page_count - 1
    pages = {0, 1, 2, page_count // 2, last_index - 1, last_index}
    if supplemental:
        unused = set(range(3, last_index - 1)) - pages
        for target in (last_index / 4, 3 * last_index / 4):
            if not unused:
                break
            nearest = min(unused, key=lambda index: (abs(index - target), index))
            unused.remove(nearest)
            pages.add(nearest)
    return sorted(pages)


def prepare_evaluation_request(candidate, schema_org, *, workspace, storage, primary_s3, known, log,
                               force_visual=False, supplemental=False):
    excerpt = None
    files = {}
    sample = None
    if not force_visual and candidate.content_url and candidate.mime_type != 'image/vnd.djvu':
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
        filename = 'slice-for-eval-recheck.pdf' if supplemental else 'slice-for-eval.pdf'
        slice_path = workspace / candidate.md5 / filename
        total_pages, pages = create_visual_slice(
            candidate, slice_path, storage=storage, primary_s3=primary_s3,
            select_pages=partial(_select_evaluation_pages, supplemental=supplemental),
        )
        sample = EvaluationSample(total_pages, pages)
        files[slice_path] = 'application/pdf'
    page_numbers = [index + 1 for index in sample.indexes] if sample else None
    if sample:
        log(f'Evaluation visual evidence md5={candidate.md5} pages={page_numbers} source_pages={sample.total_pages}')
    flat = extract_flat_fields(schema_org)
    payload = _drop_none_values({
        'title': flat['title'], 'author': flat['author'], 'publisher': flat['publisher'],
        'isPartOf': schema_org.get('isPartOf'),
        'genre': flat['genre'], 'publish_year': flat['publish_year'], 'isbn': flat['isbn'],
        'page_count': schema_org.get('numberOfPages'), 'inLanguage': schema_org.get('inLanguage'),
        'upstream_metadata': sanitize_upstream_metadata(candidate.upstream_metadata),
        'pdf_slice_attached': bool(files), 'work_type': schema_org.get('@type'),
        'visual_source_page_count': sample.total_pages if sample else None,
        'visual_source_page_numbers': page_numbers,
        'visual_sample_recheck': True if supplemental else None,
        'missing_fields': _collect_patch_fields(schema_org),
        'known_classifications': [{'ddc': row['ddc'], 'path': row['path']} for row in known],
    })
    payload['work_type'] = schema_org.get('@type')
    if payload['work_type'] != 'Book':
        payload.pop('isbn', None)
    return build_library_applicability_prompt(payload, content_excerpt=excerpt), files, sample
