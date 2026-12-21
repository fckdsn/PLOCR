"""Test double for isolated worker unit tests; never verifies production SQL."""
import os

from job_repository import clip_error_message


class MemoryScanJobRepository:
    def __init__(self, jobs=None):
        self.jobs = list(jobs or [])

    def _find(self, job_id):
        for job in self.jobs:
            if job["id"] == job_id:
                return job
        raise KeyError(job_id)

    def claim_next(self):
        queued = [job for job in self.jobs if job["status"] == "queued"]
        queued.sort(key=lambda job: (job.get("created_at", ""), job["id"]))
        if not queued:
            return None
        job = queued[0]
        job["status"] = "processing"
        return job

    def attach_source(self, job_id, source_path):
        job = self._find(job_id)
        job["source_file_path"] = source_path
        job["original_filename"] = os.path.basename(source_path)

    def save_for_review(self, job_id, processed_relative_path, full_text, metadata):
        job = self._find(job_id)
        job["status"] = "pending_review"
        job["processed_file_path"] = processed_relative_path
        job["raw_ocr_text"] = full_text
        job["extracted_code"] = metadata["code"]
        job["extracted_title"] = metadata["title"]
        job["extracted_wydanie"] = metadata["edition"]
        job["extracted_data"] = metadata["effective_date"]
        job["error_message"] = None

    def mark_error(self, job_id, message):
        job = self._find(job_id)
        job["status"] = "error"
        job["error_message"] = clip_error_message(message)
