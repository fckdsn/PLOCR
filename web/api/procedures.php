<?php
// Lista zatwierdzonych procedur (widok kolumnowy na stronie).
require __DIR__ . '/db.php';

$onlyActive = isset($_GET['active']) && $_GET['active'] === '1';

$sql = "SELECT id, procedure_code, procedure_title, wydanie, wydanie_rank,
               data_obowiazywania, is_active, active_manual, original_filename, created_at
          FROM procedures";
if ($onlyActive) {
    $sql .= " WHERE is_active = 1";
}
$sql .= " ORDER BY procedure_code ASC, wydanie_rank DESC";

$rows = db()->query($sql)->fetchAll();

$today = date('Y-m-d');
foreach ($rows as &$r) {
    $r['id']            = (int)$r['id'];
    $r['is_active']     = (int)$r['is_active'];
    $r['active_manual'] = (int)($r['active_manual'] ?? 0);
    // Status do wyswietlenia: aktywna / nieaktywna / oczekuje (data w przyszlosci)
    if ($r['is_active'] === 1) {
        $r['status'] = 'active';
    } elseif ($r['data_obowiazywania'] !== null && $r['data_obowiazywania'] > $today) {
        $r['status'] = 'pending';   // jeszcze nie obowiazuje
    } else {
        $r['status'] = 'inactive';
    }
}
unset($r);

json_response(['ok' => true, 'procedures' => $rows]);
