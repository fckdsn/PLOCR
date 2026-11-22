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
foreach ($rows as &$row) {
    $row['id'] = (int)$row['id'];
    $row['is_active'] = (int)$row['is_active'];
    $row['active_manual'] = (int)($row['active_manual'] ?? 0);
    $row['status'] = procedure_display_status(
        $row['is_active'],
        $row['data_obowiazywania'],
        $today
    );
}
unset($row);

json_response(['ok' => true, 'procedures' => $rows]);
