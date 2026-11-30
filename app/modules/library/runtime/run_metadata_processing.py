"""Sequential publication metadata extraction and individual file evaluation."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from functools import partial

from sqlalchemy.exc import DBAPIError

from app.artifacts import workspace_dir
from app.catalog.contracts import CatalogConflict
from app.catalog.metadata_records import MetadataPublication, MetadataSource
from app.catalog.metadata_processing import METADATA_BATCH_SIZE, MetadataProcessingStore
from app.document_storage import load_document_storage_settings, prune_document_cache
from app.gemini_config import load_required_gemini_model_pool
from app.gemini_model_pool import (
    GeminiModelPoolExhaustedError,
    GeminiModelPoolItemRejectedError,
    GeminiModelPoolOperationalError,
    GeminiModelPoolUnavailableError,
    run_ordered_model_pool,
)
from app.gemini_requests import generate_structured_json
from app.gemini_runtime import GeminiLocationUnsupportedError, GeminiRuntimeManager, GeminiStopRequestedError
from app.local_state import AIItemCheckpointStore
from app.task_settings import resolve_task_settings
from app.modules.library.corrupt_document import (
    CorruptDocumentError,
    build_corrupt_cleanup_plan,
)
from app.catalog.schema_org import metadata_contract_issues
from app.modules.library.metadata_evidence import MetadataExtractionCandidate
from app.modules.library.metadata_extraction import (
    PROMPT_VERSION,
    metadata_quality_issue,
)
from app.modules.library.runtime.metadata.processing_request import prepare_processing_request
from app.modules.library.runtime.metadata.evaluation_response import (
    _schema_after_evaluation,
)
from app.postgres_engine import get_postgres_engine, is_transient_postgres_error
from app.repositories.document_cleanup import DocumentCleanupRepository
from app.runtime_config import (
    config_integer,
    load_runtime_config,
    required_integer,
)
from app.runtime_states import resolve_task_outcome
from app.s3_transfer import create_s3_client
from app.task_runtime.logging import format_result_json, redact

EVALUATION_PROMPT_VERSION = 'prompt.v11/interior-page-sampling'
FLOWS = {'extract': 'library.metadata_extract.catalog.v1', 'evaluate': 'library.metadata_evaluate.catalog.v1'}
DISCOVERY_RETRY_DELAYS = (1, 2, 4)


def _cooldown(config):
    return required_integer(config, 'gemini', 'metadata_extraction_operational_retry_cooldown_seconds',
                            minimum=60, maximum=604_800)


def _needs_extraction(schema):
    return (bool(metadata_contract_issues(schema)) or metadata_quality_issue(schema) is not None
            or not str(schema.get('inLanguage') or '').strip())


def _can_retry(state, *, version, models):
    if not state or state['contract_version'] != version:
        return True
    if state['status'] == 'terminal' and set(state.get('model_pool') or []) == set(models):
        return False
    if state.get('retry_after'):
        return datetime.fromisoformat(state['retry_after'].replace('Z', '+00:00')) <= datetime.now(timezone.utc)
    return True


def _candidate(source: MetadataSource):
    path = str(source.get('source_path') or '').replace('\\', '/')
    return MetadataExtractionCandidate(md5=source['md5'], mime_type=str(source['mime_type'] or '').lower().strip(),
        document_url=source['document_url'], content_url=source['content_url'],
        upstream_metadata=source['upstream_metadata'], primary_storage_size=source['primary_storage_size'],
        source_filename=path.rsplit('/', 1)[-1], source_path=path)


class Progress:
    def __init__(self, context, total):
        self.context = context
        self.total = total
        self.counters = Counter(succeeded=0, review_required=0, failed=0, terminal=0, source_deferred=0,
                                quota_deferred=0, service_deferred=0, checkpoint_raced=0,
                                corrupted_planned=0, corrupted_plan_reused=0)
        self.current = 0
        self.attempts = Counter()
        self.successes = Counter()

    def publish(self, *, force=False):
        self.context.progress({'phase': 'processing', 'current': self.current, 'total': self.total,
            'percent': round(100 * self.current / self.total, 2) if self.total else 100,
            'remaining': max(0, self.total - self.counters['succeeded'] - self.counters['review_required'] - self.counters['terminal']),
            **self.counters, 'model_attempts': dict(self.attempts), 'model_successes': dict(self.successes)}, force=force)

    def attempt(self, model):
        self.attempts[model] += 1
        self.publish()

    def complete(self, outcome, model=None):
        self.current += 1
        self.counters[outcome] += 1
        if model:
            self.successes[model] += 1
        self.publish()


class Processor:
    def __init__(self, context, mode, store, config, storage, models, version, checkpoints, progress, cooldown, known,
                 metadata_settings):
        self.context, self.mode, self.store = context, mode, store
        self.config, self.storage, self.models = config, storage, models
        self.version, self.checkpoints, self.progress = version, checkpoints, progress
        self.flow, self.cooldown, self.known = FLOWS[mode], cooldown, known
        self.metadata_settings = metadata_settings
        self.workspace = workspace_dir('library', 'metadata-' + mode, run_id=context.run_id)
        self.abort = False
        self.global_unavailable = False
        self.stop_reason = None
        self.items_path = self.workspace / 'items.jsonl'
        self.items_path.write_text('', encoding='utf-8')
        self.manager = GeminiRuntimeManager(context.db, task_id=context.task_id, should_stop=self.stopped)

    def stopped(self):
        return self.context.should_stop() or self.abort or self.global_unavailable

    def log(self, text):
        self.context.log(text)

    def _checkpoint_args(self, source: MetadataSource):
        return dict(flow_id=self.flow, item_id=source['checkpoint_id'], contract_version=self.version,
                    models=self.models, run_id=self.context.run_id)

    def defer(self, source, error, retry_at=None):
        retry_at = retry_at or datetime.now(timezone.utc) + timedelta(seconds=self.cooldown)
        self.checkpoints.record_deferral(**self._checkpoint_args(source),
            retry_after=retry_at.isoformat(), error=redact(error))

    def finish(self, publication, outcome, *, source=None, model=None, proposals=None, error=None):
        record = {'publication_id': publication['publication_id'], 'outcome': outcome}
        if self.mode == 'extract':
            record['operation'] = 'reassess' if publication['metadata_present'] else 'extract'
        if source:
            record['md5'] = source['md5']
        if model:
            record['model'] = model
        if proposals:
            record['proposal_ids'] = proposals
        if error:
            record['error'] = redact(error)
        with self.items_path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + '\n')
        self.progress.complete(outcome, model)
        self.log('Metadata item final ' + json.dumps(record, ensure_ascii=False))

    def _plan_corruption(self, publication, source, candidate, error):
        if self.mode != 'extract':
            return
        if not candidate.source_path:
            self.log(f'Corrupt source md5={candidate.md5} has no source path; guarded cleanup planning is deferred')
            return
        plan = build_corrupt_cleanup_plan(storage=self.storage, md5=candidate.md5,
            source_path=candidate.source_path, mime_type=candidate.mime_type,
            source_size=candidate.primary_storage_size, task_id=self.context.task_id,
            run_id=self.context.run_id, error=error)
        repository = DocumentCleanupRepository(self.context.db.database_url, schema=self.context.db.schema)
        try:
            with self.store.mutation(publication, source) as (conn, _):
                cleanup_id, created = repository.enqueue_cleanup(plan, conn=conn)
            self.progress.counters['corrupted_planned' if created else 'corrupted_plan_reused'] += 1
            payload = {'kind': 'library.metadata_corruption_plan', 'publication_id': publication['publication_id'],
                       'md5': candidate.md5, 'cleanup_id': cleanup_id, 'created': created}
            path = self.workspace / f'corruption-{candidate.md5}.json'
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
            self.context.artifact({**payload, 'plan_path': str(path)})
            self.log(f'Corruption plan md5={candidate.md5} cleanup_id={cleanup_id} created={created}')
        finally:
            repository.dispose()

    def process(self, publication: MetadataPublication):
        if self.stopped():
            return
        if not publication['sources']:
            self.finish(publication, 'source_deferred', error='No complete, unrestricted evidence file with verified primary storage')
            return
        primary_s3 = None
        completed_before = self.progress.current
        try:
            primary_s3 = create_s3_client(self.storage.primary, profile="metadata")
            self._process_sources(publication, self.manager, primary_s3)
        except BaseException as exc:
            self.abort = True
            if self.progress.current == completed_before:
                self.finish(publication, 'failed', error=exc)
            raise
        finally:
            if primary_s3 is not None:
                primary_s3.close()

    def _recheck_evaluation(self, publication, source, candidate, prepared, result, prepare, send):
        if result.value.content_status == 'sufficient':
            return result
        if candidate.mime_type in {'application/pdf', 'image/vnd.djvu'}:
            for supplemental in (False, True):
                if self.stopped():
                    return None
                if prepared.sample and (not supplemental or prepared.sample.is_complete):
                    continue
                try:
                    prepared = prepare(force_visual=True, supplemental=supplemental)
                except Exception as exc:
                    self.defer(source, exc)
                    self.finish(publication, 'source_deferred', source=source, error=exc)
                    return None
                if self.stopped():
                    return None
                result = send(prepared)
                if result.value.content_status == 'sufficient':
                    return result
            if result.value.content_status == 'cover_only_or_blank':
                return result
        error = f'Evaluation needs clearer content evidence: {result.value.reason}'
        self.defer(source, error)
        self.finish(publication, 'source_deferred', source=source, error=error)
        return None

    def _process_sources(self, publication, manager, primary_s3):
        last_error = None
        terminal = 0
        for source in publication['sources']:
            if self.stopped():
                return
            state = self.checkpoints.get(self.flow, source['checkpoint_id'])
            if not _can_retry(state, version=self.version, models=self.models):
                terminal += int(bool(state and state['status'] == 'terminal'))
                continue
            candidate = _candidate(source)
            self.log(f'Metadata item start publication_id={publication["publication_id"]} md5={source["md5"]}')
            prepare = partial(prepare_processing_request, candidate, source, primary_s3,
                mode=self.mode, workspace=self.workspace, storage=self.storage,
                settings=self.metadata_settings, known=self.known, log=self.log, config=self.config)
            try:
                prepared = prepare()
            except Exception as exc:
                if isinstance(exc, CorruptDocumentError):
                    try:
                        self._plan_corruption(publication, source, candidate, exc)
                    except CatalogConflict as conflict:
                        self.finish(publication, 'checkpoint_raced', source=source, error=conflict)
                        return
                if isinstance(exc, CatalogConflict):
                    self.finish(publication, 'checkpoint_raced', source=source, error=exc)
                    return
                last_error = exc
                self.defer(source, exc)
                self.log(f'Source preparation deferred md5={source["md5"]}: {exc}; trying another eligible file')
                continue
            if self.stopped():
                return

            def send(evidence, *, already_attempted=None):
                def request(model, api_key, _lease):
                    self.log(f'Gemini request publication_id={publication["publication_id"]} md5={source["md5"]} model={model}')
                    self.progress.attempt(model)
                    return generate_structured_json(api_key=api_key, model_name=model, contents=evidence.contents,
                        response_schema=evidence.response_schema, files=evidence.files,
                        timeout_seconds=config_integer("gemini", "request", "metadata_timeout_seconds"),
                        response_timeout_seconds=self.metadata_settings['response_timeout_seconds'])

                def failure(model_name, kind, error):
                    # Recheck failures do not exclude a model from the initial request on resume.
                    if already_attempted is not None:
                        self.checkpoints.record_failure(**self._checkpoint_args(source), model_name=model_name,
                            kind=kind, error=redact(error))
                    self.log(f'Model failure md5={source["md5"]} model={model_name} kind={kind} error={error}')

                return run_ordered_model_pool(manager=manager, models=self.models, request=request, parse=evidence.parse,
                    record_failure=failure, run_id=self.context.run_id, yield_on_timeout=True,
                    already_attempted=already_attempted or ())

            attempts = (state.get('attempts') or []) if state and state['contract_version'] == self.version else []
            try:
                result = send(prepared, already_attempted={row['model'] for row in attempts})
                if self.mode == 'evaluate' and not self.stopped():
                    result = self._recheck_evaluation(publication, source, candidate, prepared, result, prepare, send)
                    if result is None:
                        return
                if self.stopped():
                    return
                evaluation = None
                schema = result.value
                if self.mode == 'evaluate':
                    schema = _schema_after_evaluation(source['schema_org'], result.value)
                    evaluation = {'applicable': result.value.applicable, 'reason': result.value.reason,
                                  'ddc': result.value.library_ddc, 'path': result.value.library_path}
                if self.mode == 'extract':
                    self.log(f'Extracted metadata publication_id={publication["publication_id"]} '
                             f'md5={source["md5"]} model={result.model_name}\n'
                             + format_result_json(schema))
                else:
                    self.log(f'Evaluated metadata publication_id={publication["publication_id"]} '
                             f'md5={source["md5"]} model={result.model_name}\n'
                             + format_result_json(result.value.model_dump(mode='json', by_alias=True)))
                proposals = self.store.save(publication, source, schema, actor=self.context.task_id,
                    method=f'{result.model_name}/{self.version}', evaluation=evaluation)
                for prior in publication['sources']:
                    self.checkpoints.clear(self.flow, prior['checkpoint_id'])
                if self.mode == 'extract':
                    category = ('review_unchanged' if schema == source['schema_org'] else 'review_changed') if publication['metadata_present'] else 'initial_extracted'
                    self.progress.counters[category] += 1
                self.finish(publication, 'review_required' if proposals else 'succeeded', source=source,
                            model=result.model_name, proposals=proposals)
                return
            except GeminiLocationUnsupportedError as exc:
                self.stop_reason = str(exc)
                self.context.stop_event.set()
                self.log(self.stop_reason)
                return
            except (GeminiModelPoolExhaustedError, GeminiModelPoolItemRejectedError) as exc:
                self.checkpoints.mark_terminal(**self._checkpoint_args(source), reason=redact(exc))
                self.finish(publication, 'terminal', source=source, error=exc)
                return
            except GeminiModelPoolUnavailableError as exc:
                self.defer(source, exc, exc.retry_at)
                if exc.all_models_unavailable:
                    self.global_unavailable = True
                self.finish(publication, 'quota_deferred', source=source, error=exc)
                return
            except GeminiModelPoolOperationalError as exc:
                if not exc.retryable:
                    self.finish(publication, 'failed', source=source, error=exc)
                    self.abort = True
                    raise
                self.defer(source, exc, exc.retry_at)
                self.finish(publication, 'service_deferred', source=source, error=exc)
                return
            except GeminiStopRequestedError:
                return
            except CatalogConflict as exc:
                self.finish(publication, 'checkpoint_raced', source=source, error=exc)
                return
            except Exception as exc:
                if not is_transient_postgres_error(exc):
                    self.finish(publication, 'failed', source=source, error=exc)
                    self.abort = True
                    raise
                self.defer(source, exc)
                self.finish(publication, 'service_deferred', source=source, error=exc)
                return
        self.finish(publication, 'terminal' if terminal == len(publication['sources']) and terminal else 'source_deferred', error=last_error)


def _retry_eligible(publication: MetadataPublication, *, mode, checkpoints, version, models):
    if not publication['sources']:
        return True
    states = checkpoints.get_many(FLOWS[mode], [source['checkpoint_id'] for source in publication['sources']])
    return any(_can_retry(states.get(source['checkpoint_id']), version=version, models=models)
               for source in publication['sources'])


def _discovery_read(processor, read):
    """Retry only read-only discovery, with each call checking out a connection anew."""
    for attempt in range(len(DISCOVERY_RETRY_DELAYS) + 1):
        if processor.stopped():
            raise InterruptedError('Metadata discovery stopped')
        try:
            return read()
        except DBAPIError as exc:
            code = getattr(exc.orig, 'pgcode', None)
            connection_error = (exc.connection_invalidated or (
                is_transient_postgres_error(exc)
                and (code is None or code.startswith('08') or code in {'57P01', '57P02', '57P03'})))
            if not connection_error:
                raise
            if attempt == len(DISCOVERY_RETRY_DELAYS):
                raise RuntimeError(
                    f'Metadata discovery PostgreSQL connection unavailable after {attempt + 1} attempts; '
                    'completed results are retained; resume when connectivity is restored'
                ) from exc
            delay = DISCOVERY_RETRY_DELAYS[attempt]
            processor.log(f'Metadata discovery: PostgreSQL connection failed; '
                          f'retry {attempt + 1}/{len(DISCOVERY_RETRY_DELAYS)} in {delay}s')
            processor.context.progress({'phase': 'waiting for PostgreSQL discovery retry',
                'current': processor.progress.current, 'total': processor.progress.total,
                'retry': attempt + 1, 'retry_delay_seconds': delay}, force=True)
            if processor.context.stop_event.wait(delay):
                raise InterruptedError('Metadata discovery stopped')


def _process_batches(processor, skipped, discovery):
    after_id = 0
    after_order = 0
    after_title = after_author = 0
    ceiling = (_discovery_read(processor, processor.store.extraction_ceiling)
               if processor.mode == 'extract' else None)
    after_md5 = ''
    processed_publications = set()
    limit = processor.context.options.limit
    while not processor.stopped():
        remaining = limit - processor.progress.total if limit is not None else METADATA_BATCH_SIZE
        if remaining <= 0:
            return
        processor.context.progress({'phase': 'discovering', 'scanned': discovery['scanned'],
            'eligible': processor.progress.total, 'current': processor.progress.current,
            'total': processor.progress.total}, force=True)
        batch_options = {'batch_size': min(remaining, METADATA_BATCH_SIZE)}
        if processor.mode == 'extract':
            batch = _discovery_read(processor, lambda: processor.store.extraction_batch(
                processor.stopped, after_id=after_id, after_order=after_order,
                after_title=after_title, after_author=after_author, queue_ceiling=ceiling, **batch_options))
        else:
            batch, processor.known = _discovery_read(processor, lambda: processor.store.evaluation_batch(
                processor.stopped, languages=processor.config['sup_langs']['tt']['codes'],
                after_md5=after_md5, **batch_options))
        if not batch:
            discovery['inventory_exhausted'] = True
            processor.log(f'Metadata {processor.mode}: no further candidates returned in this queue pass')
            return
        # Advance even when every item is deferred locally, so a run cannot cycle on one batch.
        after_id = batch[-1]['publication_id']
        if processor.mode == 'extract':
            after_order = batch[-1]['metadata_review_order']
            after_title = int(bool(str(batch[-1]['name'] or '').strip(' ')))
            after_author = int(any(c['role'] == 'author' for c in batch[-1]['sources'][0]['metadata_record']['credits']))
        if processor.mode == 'evaluate':
            after_md5 = batch[-1]['evidence_md5']
        discovery['scanned'] += len(batch)
        candidates = []
        for publication in batch:
            if processor.stopped():
                return
            if processor.mode == 'evaluate' and _needs_extraction(publication['schema_org']):
                skipped['unusable_metadata'] += 1
                continue
            if not _retry_eligible(publication, mode=processor.mode, checkpoints=processor.checkpoints,
                                  version=processor.version, models=processor.models):
                skipped['retry_excluded'] += 1
                continue
            candidates.append(publication)
        processor.progress.total += len(candidates)
        processor.log(f'Metadata batch: fetched={len(batch)} eligible={len(candidates)} scanned={discovery["scanned"]}')
        processor.progress.publish(force=True)
        for publication in candidates:
            if processor.stopped():
                return
            if processor.mode == 'evaluate' and publication['publication_id'] in processed_publications:
                publication = _discovery_read(processor, lambda: processor.store.refresh_evaluation(
                    publication['evidence_md5'], processor.stopped,
                    languages=processor.config['sup_langs']['tt']['codes']))
                if publication is None:
                    skipped['no_longer_pending'] += 1
                    processor.progress.total -= 1
                    continue
                if _needs_extraction(publication['schema_org']):
                    skipped['unusable_metadata'] += 1
                    processor.progress.total -= 1
                    continue
                if not _retry_eligible(publication, mode=processor.mode, checkpoints=processor.checkpoints,
                                      version=processor.version, models=processor.models):
                    skipped['retry_excluded'] += 1
                    processor.progress.total -= 1
                    continue
            processor.process(publication)
            if processor.mode == 'evaluate':
                processed_publications.add(publication['publication_id'])


def _process_queue(processor, skipped, discovery):
    continuous = processor.mode == 'extract' and processor.context.options.limit is None
    idle_poll = (required_integer(processor.config, 'metadata', 'idle_poll_seconds')
                 if continuous else None)
    while not processor.stopped():
        discovery['inventory_exhausted'] = False
        completed_before = processor.progress.counters['succeeded'] + processor.progress.counters['review_required']
        _process_batches(processor, skipped, discovery)
        if discovery['inventory_exhausted']:
            discovery['passes_completed'] += 1
        if not continuous or processor.stopped():
            return
        completed_after = processor.progress.counters['succeeded'] + processor.progress.counters['review_required']
        if completed_after > completed_before:
            processor.log('Metadata extraction: queue pass complete; starting the next review rotation')
            continue
        processor.log(f'Metadata extraction: no runnable publications; checking again in {idle_poll}s')
        processor.context.progress({'phase': 'waiting for metadata candidates',
            'current': processor.progress.current, 'scanned': discovery['scanned'],
            'passes_completed': discovery['passes_completed']}, force=True)
        if processor.context.stop_event.wait(idle_poll):
            return


def execute(context, *, mode):
    summary = {'kind': 'library.metadata_extraction_summary' if mode == 'extract' else 'library.metadata_evaluation_summary',
               'unit': 'publication' if mode == 'extract' else 'document', 'checkpoint_namespace': FLOWS[mode]}
    if context.should_stop():
        return {**summary, 'outcome': 'stopped', 'stopped': True}
    store = MetadataProcessingStore(get_postgres_engine(context.db.database_url, schema=context.db.schema), schema=context.db.schema)
    store.preflight()
    config = load_runtime_config()
    cooldown = _cooldown(config)
    models = load_required_gemini_model_pool()
    version = PROMPT_VERSION if mode == 'extract' else EVALUATION_PROMPT_VERSION
    metadata_settings = resolve_task_settings(config, context.task_id, options=context.options)
    if mode == 'extract':
        version += f'/review-queue-v1/pages-{metadata_settings["first_pages"]}-{metadata_settings["last_pages"]}'
    summary['extraction_settings' if mode == 'extract' else 'evaluation_settings'] = metadata_settings
    storage = load_document_storage_settings(config)
    checkpoints = AIItemCheckpointStore(context.db.local_state_path)
    skipped = Counter()
    discovery = {'scanned': 0, 'inventory_exhausted': False, 'passes_completed': 0}
    progress = Progress(context, 0)
    prune_document_cache(storage.cache_path, max_bytes=storage.cache_max_bytes)
    processor = Processor(context, mode, store, config, storage, models, version, checkpoints, progress, cooldown, [],
                          metadata_settings)
    context.artifact({'kind': 'library.metadata_item_results', 'items_path': str(processor.items_path)})
    fatal = None
    try:
        label = 'extraction' if mode == 'extract' else 'evaluation'
        settings_message = f'Metadata {label} settings: response timeout={metadata_settings["response_timeout_seconds"]}s'
        if mode == 'extract':
            settings_message += (f', first pages={metadata_settings["first_pages"]}'
                                 f', last pages={metadata_settings["last_pages"]}')
        context.log(settings_message)
        context.log(f'Metadata processing: mode={mode}; fetching batches of up to {METADATA_BATCH_SIZE} {summary["unit"]}s')
        _process_queue(processor, skipped, discovery)
    except InterruptedError as exc:
        if not processor.stopped():
            fatal = exc
    except Exception as exc:
        fatal = exc
    progress.publish(force=True)
    items_path = processor.items_path
    counters = dict(progress.counters)
    deferred = (any(counters.get(key, 0) for key in ('source_deferred', 'quota_deferred', 'service_deferred', 'review_required', 'terminal'))
                or bool(skipped['retry_excluded']) or bool(skipped['unusable_metadata']))
    stopped = context.should_stop()
    outcome = resolve_task_outcome(failed=bool(fatal or counters.get('checkpoint_raced')),
                                  stopped=stopped, deferred=deferred or processor.global_unavailable)
    error = redact(fatal) if fatal else ('Metadata snapshots changed; inspect items and resume with a fresh batch'
                                       if counters.get('checkpoint_raced') else None)
    return {**summary, 'outcome': outcome, 'stopped': stopped, 'processed': progress.current,
            'total': progress.total, 'eligible': progress.total,
            'remaining': max(0, progress.total - counters['succeeded'] - counters['review_required'] - counters['terminal']),
            'already_complete': skipped['already_complete'], 'unprocessed': progress.total - progress.current, **counters,
            'skipped': dict(skipped), 'model_attempts': dict(progress.attempts), 'model_successes': dict(progress.successes),
            'items_path': str(items_path), 'workspace_path': str(processor.workspace),
            **discovery,
            **({'stop_reason': processor.stop_reason} if processor.stop_reason else {}),
            **({'error': error} if error else {})}
