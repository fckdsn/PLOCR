<?php
// Usuniecie procedury (i przeliczenie aktywnosci pozostalych wydan tego kodu).
require __DIR__ . '/db.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST') json_error('Tylko POST', 405);

$body = json_decode(file_get_contents('php://input'), true) ?: $_POST;
$id = (int)($body['id'] ?? 0);
if ($id <= 0) json_error('Brak id');

$pdo = db();
$stmt = $pdo->prepare('SELECT procedure_code, file_path FROM procedures WHERE id = ?');
$stmt->execute([$id]);
$row = $stmt->fetch();
if (!$row) json_error('Nie znaleziono', 404);

$pdo->prepare('DELETE FROM procedures WHERE id = ?')->execute([$id]);
recompute_active($pdo, $row['procedure_code']);

// Usun plik PDF z dysku (jezeli nie jest wspoldzielony z inna procedura)
if (!empty($row['file_path'])) {
    $shared = $pdo->prepare('SELECT COUNT(*) FROM procedures WHERE file_path = ?');
    $shared->execute([$row['file_path']]);
    if ((int)$shared->fetchColumn() === 0) {
        $cfg = app_config();
        $path = realpath($cfg['upload_dir'] . '/' . $row['file_path']);
        $base = realpath($cfg['upload_dir']);
        if ($path && $base && strpos($path, $base) === 0 && is_file($path)) {
            @unlink($path);
        }
    }
}

json_response(['ok' => true]);
