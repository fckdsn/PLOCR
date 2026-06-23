<?php
// Odrzucenie zadania z kolejki (np. blednie zeskanowany dokument).
require __DIR__ . '/db.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST') json_error('Tylko POST', 405);

$body = json_decode(file_get_contents('php://input'), true) ?: $_POST;
$id = (int)($body['id'] ?? 0);
if ($id <= 0) json_error('Brak id');

$pdo = db();
$sel = $pdo->prepare("SELECT source_file_path, processed_file_path, status FROM scan_jobs WHERE id = ?");
$sel->execute([$id]);
$job = $sel->fetch();
if (!$job) json_response(['ok' => true]);          // juz usuniete
if ($job['status'] === 'done') json_error('Nie można usunąć zatwierdzonego zadania', 409);

$pdo->prepare("DELETE FROM scan_jobs WHERE id = ? AND status <> 'done'")->execute([$id]);

// Sprzatanie plikow (oryginal + przetworzony PDF), ktore nie naleza do procedury
$cfg = app_config();
$base = realpath($cfg['upload_dir']);
$candidates = [];
if (!empty($job['source_file_path']))    $candidates[] = $job['source_file_path']; // sciezka absolutna
if (!empty($job['processed_file_path'])) $candidates[] = $cfg['upload_dir'] . '/' . $job['processed_file_path'];

foreach ($candidates as $c) {
    $real = realpath($c);
    if ($real && $base && strpos($real, $base) === 0 && is_file($real)) {
        @unlink($real);
    }
}

json_response(['ok' => true]);
