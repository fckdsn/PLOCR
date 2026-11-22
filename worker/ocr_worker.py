"""Worker kolejki OCR.

Petla: pobiera z tabeli `scan_jobs` zadania o statusie 'queued', przetwarza je
(skan/PDF -> OCR -> przeszukiwalny PDF -> wyciagniecie metadanych) i ustawia
status 'pending_review', dzieki czemu uzytkownik moze poprawic dane i zapisac.

Uruchomienie:
    cd worker
    python ocr_worker.py
"""
import os
import time
import traceback
from datetime import datetime

import config
import db
import extractor
import ocr_core
from job_repository import ScanJobRepository


def log(msg: str):
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def process_job(
    repository,
    job,
    recognize=None,
    acquire_scan=None,
    processed_dir=None,
    upload_dir=None,
):
    """Turn one queued file into a searchable PDF and extracted metadata."""
    if recognize is None:
        recognize = ocr_core.process_to_searchable_pdf
    processed_dir = processed_dir or config.PROCESSED_DIR
    upload_dir = upload_dir or config.UPLOAD_DIR

    job_id = job["id"]
    log(f"Zadanie #{job_id}: start ({job['source_type']})")

    source_path = job["source_file_path"]

    if job["source_type"] == "scanner" and not source_path:
        if acquire_scan is None:
            import scanner
            source_path = scanner.acquire_from_scanner(config.SOURCE_DIR)
        else:
            source_path = acquire_scan()
        repository.attach_source(job_id, source_path)
        log(f"Zadanie #{job_id}: zeskanowano -> {source_path}")

    if not source_path or not os.path.exists(source_path):
        raise FileNotFoundError(f"Brak pliku zrodlowego: {source_path}")

    base = os.path.splitext(os.path.basename(source_path))[0]
    output_pdf = os.path.join(processed_dir, f"{base}_{job_id}.pdf")
    log(f"Zadanie #{job_id}: OCR...")
    full_text, items = recognize(source_path, output_pdf)

    metadata = extractor.extract_all(full_text, items)
    log(f"Zadanie #{job_id}: odczytano {metadata}")

    relative_path = os.path.relpath(output_pdf, upload_dir).replace("\\", "/")
    repository.save_for_review(job_id, relative_path, full_text, metadata)
    log(f"Zadanie #{job_id}: gotowe -> pending_review")


def handle_job(repository, job, **kwargs):
    try:
        process_job(repository, job, **kwargs)
    except Exception as exc:
        log(f"BLAD zadania #{job['id']}: {exc}")
        traceback.print_exc()
        repository.mark_error(job["id"], str(exc))
        return exc
    return None


def main():
    log("Worker OCR uruchomiony. Oczekiwanie na zadania...")
    log(f"Folder uploadow: {config.UPLOAD_DIR}")
    conn = db.get_connection()
    repository = ScanJobRepository(conn)
    while True:
        try:
            conn.ping(reconnect=True)
            conn.begin()
            job = repository.claim_next()
            conn.commit()

            if not job:
                time.sleep(config.POLL_INTERVAL_SEC)
                continue

            handle_job(repository, job)

        except KeyboardInterrupt:
            log("Zatrzymano przez uzytkownika.")
            break
        except Exception as e:
            log(f"BLAD petli: {e}")
            traceback.print_exc()
            time.sleep(config.POLL_INTERVAL_SEC)


if __name__ == "__main__":
    main()
