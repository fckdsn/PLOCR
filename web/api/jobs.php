<?php
// Lista zadan w kolejce (do odpytywania przez frontend - kolejka + powiadomienia).
require __DIR__ . '/db.php';

$pdo = db();
$stmt = $pdo->query(
    "SELECT id, source_type, status, original_filename,
            extracted_code, extracted_title, extracted_wydanie, extracted_data,
            processed_file_path, error_message, created_at, processed_at
       FROM scan_jobs
      WHERE status IN ('queued','processing','pending_review','error')
      ORDER BY created_at DESC, id DESC"
);

json_response(['ok' => true, 'jobs' => $stmt->fetchAll()]);
