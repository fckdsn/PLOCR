<?php
// Pobranie przeszukiwalnego pliku PDF danej procedury.
require __DIR__ . '/db.php';

$id = (int)($_GET['id'] ?? 0);
if ($id <= 0) { http_response_code(400); exit('Brak id'); }

$stmt = db()->prepare('SELECT procedure_code, wydanie, file_path FROM procedures WHERE id = ?');
$stmt->execute([$id]);
$row = $stmt->fetch();
if (!$row) { http_response_code(404); exit('Nie znaleziono'); }

$cfg = app_config();
$path = realpath($cfg['upload_dir'] . '/' . $row['file_path']);
$base = realpath($cfg['upload_dir']);

// Zabezpieczenie przed wyjsciem poza katalog uploads
if ($path === false || $base === false || strpos($path, $base) !== 0 || !is_file($path)) {
    http_response_code(404); exit('Plik niedostepny');
}

$niceName = preg_replace('/[^A-Za-z0-9._-]/', '_',
    $row['procedure_code'] . '_wyd_' . $row['wydanie']) . '.pdf';

header('Content-Type: application/pdf');
header('Content-Disposition: attachment; filename="' . $niceName . '"');
header('Content-Length: ' . filesize($path));
readfile($path);
exit;
