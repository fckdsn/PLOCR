<?php
// Reczna zmiana flagi aktywnosci (checkbox w tabeli).
//   is_active: 0|1  -> ustawia status i blokuje auto-przeliczanie (active_manual=1)
//   reset_auto: true -> przywraca automatyczne przeliczanie dla tego kodu
require __DIR__ . '/db.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    json_error('Tylko POST', 405);
}

$body = json_decode(file_get_contents('php://input'), true);
if (!is_array($body)) {
    $body = $_POST;
}

$id = (int)($body['id'] ?? 0);
if ($id <= 0) {
    json_error('Brak id');
}

$pdo = db();
$stmt = $pdo->prepare('SELECT id, procedure_code FROM procedures WHERE id = ?');
$stmt->execute([$id]);
$row = $stmt->fetch();
if (!$row) {
    json_error('Nie znaleziono', 404);
}

if (!empty($body['reset_auto'])) {
    $pdo->prepare('UPDATE procedures SET active_manual = 0 WHERE id = ?')->execute([$id]);
    recompute_active($pdo, $row['procedure_code']);
    $chk = $pdo->prepare('SELECT is_active, active_manual FROM procedures WHERE id = ?');
    $chk->execute([$id]);
    $cur = $chk->fetch();
    json_response([
        'ok' => true,
        'is_active' => (int)$cur['is_active'],
        'active_manual' => (int)$cur['active_manual'],
    ]);
}

$active = isset($body['is_active']) ? (int)$body['is_active'] : null;
if ($active !== 0 && $active !== 1) {
    json_error('is_active musi byc 0 lub 1');
}

$pdo->prepare(
    'UPDATE procedures SET is_active = ?, active_manual = 1 WHERE id = ?'
)->execute([$active, $id]);

json_response([
    'ok' => true,
    'is_active' => $active,
    'active_manual' => 1,
]);
