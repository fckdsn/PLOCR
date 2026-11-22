<?php
// Dodanie nowej procedury do kolejki.
//   source=pdf      -> wymaga wgranego pliku (pole "file")
//   source=scanner  -> tworzy zadanie, ktore worker pobierze ze skanera
require __DIR__ . '/db.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    json_error('Tylko POST', 405);
}

$source = $_POST['source'] ?? 'pdf';
if (!in_array($source, ['pdf', 'scanner'], true)) {
    json_error('Nieznane zrodlo');
}

$cfg = app_config();
$sourceDir = $cfg['upload_dir'] . '/source';
if (!is_dir($sourceDir)) {
    @mkdir($sourceDir, 0777, true);
}

$originalName = null;
$relSourcePath = null;

if ($source === 'pdf') {
    if (!isset($_FILES['file']) || $_FILES['file']['error'] !== UPLOAD_ERR_OK) {
        json_error('Brak pliku lub blad wgrywania');
    }

    $f = $_FILES['file'];
    $ext = strtolower(pathinfo($f['name'], PATHINFO_EXTENSION));
    if (!is_allowed_upload_extension($ext)) {
        json_error('Dozwolone pliki: ' . implode(', ', ALLOWED_UPLOAD_EXTENSIONS));
    }
    if (upload_is_too_large((int)$f['size'])) {
        json_error('Plik za duzy (max 50 MB)');
    }

    $originalName = $f['name'];
    $stored = storage_filename(
        $f['name'],
        date('YmdHis'),
        substr(bin2hex(random_bytes(4)), 0, 6)
    );
    $dest = $sourceDir . '/' . $stored;

    if (!move_uploaded_file($f['tmp_name'], $dest)) {
        json_error('Nie udalo sie zapisac pliku', 500);
    }
    $relSourcePath = 'source/' . $stored;
}

$pdo = db();
$stmt = $pdo->prepare(
    'INSERT INTO scan_jobs (source_type, status, original_filename, source_file_path)
     VALUES (?, ?, ?, ?)'
);
// sciezka source przekazywana jest workerowi jako absolutna (latwiej dla Pythona)
$absSource = $relSourcePath ? realpath($cfg['upload_dir']) . DIRECTORY_SEPARATOR . str_replace('/', DIRECTORY_SEPARATOR, $relSourcePath) : null;
$stmt->execute([$source, 'queued', $originalName, $absSource]);

json_response([
    'ok'     => true,
    'job_id' => (int)$pdo->lastInsertId(),
    'message'=> $source === 'scanner'
        ? 'Zadanie skanowania dodane do kolejki.'
        : 'Plik dodany do kolejki.',
]);
