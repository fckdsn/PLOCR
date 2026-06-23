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
import ocr_core
import extractor


def log(msg: str):
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def claim_next_job(conn):
    """Atomowo rezerwuje jedno zadanie 'queued' -> 'processing'."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, source_type, original_filename, source_file_path "
            "FROM scan_jobs WHERE status='queued' "
            "ORDER BY created_at ASC, id ASC LIMIT 1 FOR UPDATE"
        )
        job = cur.fetchone()
        if not job:
            return None
        cur.execute(
            "UPDATE scan_jobs SET status='processing' WHERE id=%s", (job["id"],)
        )
    return job


def process_job(conn, job):
    job_id = job["id"]
    log(f"Zadanie #{job_id}: start ({job['source_type']})")

    source_path = job["source_file_path"]

    # 1) Skaner - pobierz obraz przed OCR
    if job["source_type"] == "scanner" and not source_path:
        import scanner
        source_path = scanner.acquire_from_scanner(config.SOURCE_DIR)
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE scan_jobs SET source_file_path=%s, original_filename=%s WHERE id=%s",
                (source_path, os.path.basename(source_path), job_id),
            )
        log(f"Zadanie #{job_id}: zeskanowano -> {source_path}")

    if not source_path or not os.path.exists(source_path):
        raise FileNotFoundError(f"Brak pliku zrodlowego: {source_path}")

    # 2) OCR -> przeszukiwalny PDF
    base = os.path.splitext(os.path.basename(source_path))[0]
    output_pdf = os.path.join(config.PROCESSED_DIR, f"{base}_{job_id}.pdf")
    log(f"Zadanie #{job_id}: OCR...")
    full_text, items = ocr_core.process_to_searchable_pdf(source_path, output_pdf)

    # 3) Wyciagniecie metadanych (z analiza ukladu blokow)
    meta = extractor.extract_all(full_text, items)
    log(f"Zadanie #{job_id}: odczytano {meta}")

    # 4) Zapis wynikow -> oczekuje na akceptacje uzytkownika
    rel_processed = os.path.relpath(output_pdf, config.UPLOAD_DIR).replace("\\", "/")
    with conn.cursor() as cur:
        cur.execute(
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
            (rel_processed, full_text, meta["code"], meta["title"],
             meta["wydanie"], meta["data"], job_id),
        )
    log(f"Zadanie #{job_id}: gotowe -> pending_review")


def mark_error(conn, job_id, message):
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE scan_jobs SET status='error', error_message=%s, processed_at=NOW() WHERE id=%s",
                (message[:2000], job_id),
            )
    except Exception:
        pass


def main():
    log("Worker OCR uruchomiony. Oczekiwanie na zadania...")
    log(f"Folder uploadow: {config.UPLOAD_DIR}")
    conn = db.get_connection()
    while True:
        try:
            conn.ping(reconnect=True)
            conn.begin()
            job = claim_next_job(conn)
            conn.commit()

            if not job:
                time.sleep(config.POLL_INTERVAL_SEC)
                continue

            try:
                process_job(conn, job)
            except Exception as e:
                log(f"BLAD zadania #{job['id']}: {e}")
                traceback.print_exc()
                mark_error(conn, job["id"], str(e))

        except KeyboardInterrupt:
            log("Zatrzymano przez uzytkownika.")
            break
        except Exception as e:
            log(f"BLAD petli: {e}")
            traceback.print_exc()
            time.sleep(config.POLL_INTERVAL_SEC)


if __name__ == "__main__":
    main()
