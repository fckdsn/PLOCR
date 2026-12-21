"""Worker + production repository + real MySQL/MariaDB + PDF filesystem.

Run with pytest --mysql. No MemoryScanJobRepository, SQL mocks or OCR-result
stubs are used here. The PDF is digital, so no model download is needed.
"""
from datetime import date
from pathlib import Path

import fitz
import pymysql
import pytest

from job_repository import ScanJobRepository
from ocr_worker import handle_job, process_job
from pdf_factory import write_text_pdf


pytestmark = pytest.mark.mysql

HEADER = "\n".join([
    "PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA",
    "QP-09/SZBI",
    "WYDANIE: II",
    "DATA OBOWIAZYWANIA: 2024-01-15",
    "Szpital Wojewodzki im. sw. Lukasza. Dokument testowy procedury szpitalnej.",
])


def _insert_job(connection, source=None, status="queued", created_at="2026-11-22 10:00:00"):
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO scan_jobs (source_type, source_file_path, original_filename, status, created_at) "
            "VALUES ('pdf', %s, %s, %s, %s)",
            (str(source) if source else None, Path(source).name if source else None, status, created_at),
        )
        return cursor.lastrowid


def _fetch_job(connection, job_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM scan_jobs WHERE id = %s", (job_id,))
        return cursor.fetchone()


def _claim(connection):
    connection.begin()
    job = ScanJobRepository(connection).claim_next()
    connection.commit()
    return job


def test_claim_reserves_oldest_job_and_commits_to_database(mysql_connection, mysql_database):
    # Arrange
    newer = _insert_job(mysql_connection, created_at="2026-11-22 12:00:00")
    older = _insert_job(mysql_connection, created_at="2026-11-22 08:00:00")

    # Act
    claimed = _claim(mysql_connection)

    # Assert
    assert claimed["id"] == older
    with pymysql.connect(**mysql_database) as observer:
        assert _fetch_job(observer, older)["status"] == "processing"
        assert _fetch_job(observer, newer)["status"] == "queued"


def test_claim_breaks_timestamp_ties_by_id(mysql_connection):
    # Arrange
    first = _insert_job(mysql_connection)
    second = _insert_job(mysql_connection)

    # Act
    claimed_first = _claim(mysql_connection)
    claimed_second = _claim(mysql_connection)

    # Assert
    assert [claimed_first["id"], claimed_second["id"]] == [first, second]


def test_claim_excludes_jobs_that_are_not_queued(mysql_connection):
    # Arrange
    jobs = {status: _insert_job(mysql_connection, status=status)
            for status in ("processing", "pending_review", "done", "error")}

    # Act
    claimed = _claim(mysql_connection)

    # Assert
    assert claimed is None
    assert all(_fetch_job(mysql_connection, job_id)["status"] == status
               for status, job_id in jobs.items())


def test_claim_returns_none_for_an_empty_database_queue(mysql_connection):
    # Arrange
    repository = ScanJobRepository(mysql_connection)
    mysql_connection.begin()

    # Act
    claimed = repository.claim_next()
    mysql_connection.commit()

    # Assert
    assert claimed is None


def test_rollback_makes_a_reserved_job_available_again(mysql_connection):
    # Arrange
    job_id = _insert_job(mysql_connection)
    repository = ScanJobRepository(mysql_connection)
    mysql_connection.begin()
    repository.claim_next()

    # Act
    mysql_connection.rollback()
    restored = _fetch_job(mysql_connection, job_id)
    claimed_again = _claim(mysql_connection)

    # Assert
    assert restored["status"] == "queued"
    assert claimed_again["id"] == job_id


def test_attach_source_persists_filename_and_path(mysql_connection, tmp_path):
    # Arrange
    job_id = _insert_job(mysql_connection)
    source = tmp_path / "zażółć.pdf"
    write_text_pdf(source, [HEADER])
    repository = ScanJobRepository(mysql_connection)

    # Act
    repository.attach_source(job_id, str(source))

    # Assert
    stored = _fetch_job(mysql_connection, job_id)
    assert stored["source_file_path"] == str(source)
    assert stored["original_filename"] == "zażółć.pdf"


def test_save_for_review_persists_metadata_and_clears_previous_error(mysql_connection):
    # Arrange
    job_id = _insert_job(mysql_connection, status="error")
    repository = ScanJobRepository(mysql_connection)
    repository.mark_error(job_id, "Previous processing error")
    metadata = {"code": "QP-09/SZBI", "title": "Procedura bezpieczeństwa",
                "edition": "II", "effective_date": "2024-01-15"}

    # Act
    repository.save_for_review(job_id, "processed/output.pdf", "Zażółć gęślą jaźń", metadata)

    # Assert
    stored = _fetch_job(mysql_connection, job_id)
    assert stored["status"] == "pending_review"
    assert stored["processed_file_path"] == "processed/output.pdf"
    assert stored["raw_ocr_text"] == "Zażółć gęślą jaźń"
    assert stored["extracted_code"] == metadata["code"]
    assert stored["extracted_title"] == metadata["title"]
    assert stored["extracted_wydanie"] == "II"
    assert stored["extracted_data"] == date(2024, 1, 15)
    assert stored["processed_at"] is not None
    assert stored["error_message"] is None


def test_save_for_review_preserves_missing_metadata_as_sql_null(mysql_connection):
    # Arrange
    job_id = _insert_job(mysql_connection)
    repository = ScanJobRepository(mysql_connection)
    metadata = dict.fromkeys(["code", "title", "edition", "effective_date"])

    # Act
    repository.save_for_review(job_id, "processed/output.pdf", "Unlabelled document", metadata)

    # Assert
    stored = _fetch_job(mysql_connection, job_id)
    assert stored["status"] == "pending_review"
    assert all(stored[field] is None for field in (
        "extracted_code", "extracted_title", "extracted_wydanie", "extracted_data"))


def test_worker_processes_real_pdf_and_saves_review_data(mysql_connection, tmp_path):
    # Arrange
    source = tmp_path / "procedure.pdf"
    write_text_pdf(source, [HEADER])
    processed = tmp_path / "processed"
    processed.mkdir()
    job_id = _insert_job(mysql_connection, source)
    repository = ScanJobRepository(mysql_connection)
    job = _claim(mysql_connection)

    # Act
    process_job(repository, job, processed_dir=str(processed), upload_dir=str(tmp_path))

    # Assert
    stored = _fetch_job(mysql_connection, job_id)
    assert stored["status"] == "pending_review"
    assert stored["extracted_code"] == "QP-09/SZBI"
    assert stored["extracted_title"] == "PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA"
    assert stored["extracted_wydanie"] == "II"
    assert stored["extracted_data"] == date(2024, 1, 15)
    assert "QP-09/SZBI" in stored["raw_ocr_text"]
    assert stored["processed_file_path"] == f"processed/procedure_{job_id}.pdf"
    with fitz.open(tmp_path / stored["processed_file_path"]) as document:
        assert "QP-09/SZBI" in document[0].get_text()


def test_worker_records_missing_file_error_in_database(mysql_connection, tmp_path):
    # Arrange
    job_id = _insert_job(mysql_connection, tmp_path / "missing.pdf")
    job = _claim(mysql_connection)
    repository = ScanJobRepository(mysql_connection)

    # Act
    error = handle_job(repository, job, processed_dir=str(tmp_path), upload_dir=str(tmp_path))

    # Assert
    stored = _fetch_job(mysql_connection, job_id)
    assert isinstance(error, FileNotFoundError)
    assert stored["status"] == "error"
    assert "missing.pdf" in stored["error_message"]
    assert stored["processed_at"] is not None
    assert stored["processed_file_path"] is None


def test_worker_records_real_pdf_parser_failure_in_database(mysql_connection, tmp_path):
    # Arrange
    source = tmp_path / "broken.pdf"
    source.write_bytes(b"This is not a PDF file.")
    job_id = _insert_job(mysql_connection, source)
    job = _claim(mysql_connection)
    repository = ScanJobRepository(mysql_connection)

    # Act
    error = handle_job(repository, job, processed_dir=str(tmp_path), upload_dir=str(tmp_path))

    # Assert
    stored = _fetch_job(mysql_connection, job_id)
    assert error is not None
    assert stored["status"] == "error"
    assert stored["error_message"] == str(error)
    assert stored["processed_file_path"] is None
    assert not (tmp_path / f"broken_{job_id}.pdf").exists()


def test_mark_error_clips_text_before_saving_to_database(mysql_connection):
    # Arrange
    job_id = _insert_job(mysql_connection, status="processing")
    repository = ScanJobRepository(mysql_connection)

    # Act
    repository.mark_error(job_id, "Błąd" * 700)

    # Assert
    stored = _fetch_job(mysql_connection, job_id)
    assert stored["status"] == "error"
    assert stored["error_message"] == ("Błąd" * 700)[:2000]
    assert stored["processed_at"] is not None
