"""Isolated worker error handling with injected dependencies."""
from memory_queue import MemoryScanJobRepository
from ocr_worker import handle_job


def _job(source_path=None, source_type="pdf"):
    return {"id": 1, "status": "processing", "source_file_path": source_path, "source_type": source_type}


def test_worker_marks_a_missing_source_file_as_an_error(tmp_path):
    # Arrange
    job = _job(str(tmp_path / "missing.pdf"))
    repository = MemoryScanJobRepository([job])

    # Act
    error = handle_job(repository, job, processed_dir=str(tmp_path), upload_dir=str(tmp_path))

    # Assert
    assert isinstance(error, FileNotFoundError)
    assert job["status"] == "error"
    assert "missing.pdf" in job["error_message"]


def test_worker_records_a_scanner_failure(tmp_path):
    # Arrange
    job = _job(source_type="scanner")
    repository = MemoryScanJobRepository([job])

    def acquire_scan():
        raise RuntimeError("Nie znaleziono podlaczonego skanera.")

    # Act
    error = handle_job(repository, job, acquire_scan=acquire_scan,
                       processed_dir=str(tmp_path), upload_dir=str(tmp_path))

    # Assert
    assert "skanera" in str(error)
    assert job["status"] == "error"
    assert "skanera" in job["error_message"]


def test_worker_clips_a_long_processing_error(tmp_path):
    # Arrange
    source = tmp_path / "procedure.pdf"
    source.write_bytes(b"%PDF-1.4")
    job = _job(str(source))
    repository = MemoryScanJobRepository([job])

    def recognize(_source, _output):
        raise RuntimeError("E" * 2500)

    # Act
    handle_job(repository, job, recognize=recognize,
               processed_dir=str(tmp_path), upload_dir=str(tmp_path))

    # Assert
    assert job["status"] == "error"
    assert job["error_message"] == "E" * 2000
