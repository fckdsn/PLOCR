<?php
// Pobranie pojedynczego zadania (dane do okna podgladu/edycji).
require __DIR__ . '/db.php';

$id = (int)($_GET['id'] ?? 0);
if ($id <= 0) json_error('Brak id');

$stmt = db()->prepare('SELECT * FROM scan_jobs WHERE id = ?');
$stmt->execute([$id]);
$job = $stmt->fetch();
if (!$job) json_error('Nie znaleziono zadania', 404);

json_response(['ok' => true, 'job' => $job]);
