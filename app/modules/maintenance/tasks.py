"""Task registrations for the Maintenance module."""

from __future__ import annotations

from app.task_runtime.contracts import TaskRegistration

MONOCORPUS_META_EVALUATE_TASK_ID = "maintenance.monocorpus_meta_evaluate"
MAINTENANCE_DOCUMENT_S3_SYNC_TASK_ID = "maintenance.sync_documents_s3"
MAINTENANCE_MONOCORPUS_SYNC_TASK_ID = "maintenance.monocorpus_sync"
ARCHIVE_BATCH_TASK_ID = "maintenance.archive_batch"


def maintenance_task_definitions() -> list[TaskRegistration]:
    """Return registrations for Python task handlers."""
    return [
        TaskRegistration(
            task_id=ARCHIVE_BATCH_TASK_ID, name="archive_batch", title="Archive approved duplicates",
            group="Maintenance", group_id="maintenance",
            handler_module="app.modules.maintenance.archive_batch",
            supported_options=frozenset(), interactive=False,
        ),
        TaskRegistration(
            task_id=MAINTENANCE_MONOCORPUS_SYNC_TASK_ID, name="sync", title="Sync",
            group="Maintenance", group_id="maintenance",
            handler_module="app.modules.maintenance.runtime.sync_monocorpus",
            supported_options=frozenset(), interactive=False,
        ),
        TaskRegistration(
            task_id=MAINTENANCE_DOCUMENT_S3_SYNC_TASK_ID, name="upload_s3", title="Upload to Backblaze S3",
            group="Maintenance", group_id="maintenance",
            handler_module="app.modules.maintenance.runtime.sync_documents_s3",
            supported_options=frozenset(), interactive=False,
        ),
        TaskRegistration(
            task_id=MONOCORPUS_META_EVALUATE_TASK_ID, name="evaluate_metadata", title="Evaluate metadata",
            group="Maintenance", group_id="metadata",
            handler_module="app.modules.library.runtime.run_meta_evaluate",
        ),
    ]
