"""Repository for the OCR queue.

The worker talks to this object instead of building SQL itself, so the queue
can be replaced in tests without a database connection.
"""
import os


def clip_error_message(message: str, limit: int = 2000) -> str:
    return (message or "")[:limit]


class ScanJobRepository:
    """MySQL implementation of the scan queue."""

    def __init__(self, connection):
        self._connection = connection

    def claim_next(self):
        """Reserve the oldest queued job and mark it as processing."""
        with self._connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, source_type, original_filename, source_file_path "
                "FROM scan_jobs WHERE status='queued' "
                "ORDER BY created_at ASC, id ASC LIMIT 1 FOR UPDATE"
            )
            job = cursor.fetchone()
            if not job:
                return None
            cursor.execute(
                "UPDATE scan_jobs SET status='processing' WHERE id=%s",
                (job["id"],),
            )
        return job

    def attach_source(self, job_id, source_path):
        with self._connection.cursor() as cursor:
            cursor.execute(
                "UPDATE scan_jobs SET source_file_path=%s, original_filename=%s WHERE id=%s",
                (source_path, os.path.basename(source_path), job_id),
            )

    def save_for_review(self, job_id, processed_relative_path, full_text, metadata):
        with self._connection.cursor() as cursor:
            cursor.execute(
                """UPDATE scan_jobs SET
                       status='pending_review',
                       processed_file_path=%s,
                       raw_ocr_text=%s,
                       extracted_code=%s,
                       extracted_title=%s,
                       extracted_wydanie=%s,
                       extracted_data=%s,
                       processed_at=NOW(),
                       error_message=NULL
                   WHERE id=%s""",
                (
                    processed_relative_path,
                    full_text,
                    metadata["code"],
                    metadata["title"],
                    metadata["edition"],
                    metadata["effective_date"],
                    job_id,
                ),
            )

    def mark_error(self, job_id, message):
        try:
            with self._connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE scan_jobs SET status='error', error_message=%s, "
                    "processed_at=NOW() WHERE id=%s",
                    (clip_error_message(message), job_id),
                )
        except Exception:
            return
