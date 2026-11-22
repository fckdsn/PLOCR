<?php
// Database connection and HTTP helpers. Business rules live in domain.php.
require_once __DIR__ . '/domain.php';

function app_config(): array
{
    static $cfg = null;
    if ($cfg === null) {
        $cfg = require __DIR__ . '/config.php';
    }
    return $cfg;
}

function db(): PDO
{
    static $pdo = null;
    if ($pdo === null) {
        $c = app_config();
        $dsn = sprintf(
            'mysql:host=%s;port=%s;dbname=%s;charset=utf8mb4',
            $c['db_host'], $c['db_port'], $c['db_name']
        );
        $pdo = new PDO($dsn, $c['db_user'], $c['db_pass'], [
            PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_EMULATE_PREPARES   => false,
        ]);
        ensure_schema($pdo);
    }
    return $pdo;
}

/** Dodaje brakujace kolumny (np. active_manual) bez recznej migracji. */
function ensure_schema(PDO $pdo): void
{
    static $done = false;
    if ($done) {
        return;
    }
    $chk = $pdo->prepare(
        'SELECT COUNT(*) FROM information_schema.COLUMNS
          WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = ? AND COLUMN_NAME = ?'
    );
    $chk->execute(['procedures', 'active_manual']);
    if ((int)$chk->fetchColumn() === 0) {
        $pdo->exec(
            'ALTER TABLE procedures ADD COLUMN active_manual TINYINT(1) NOT NULL DEFAULT 0
             COMMENT "1 = status ustawiony recznie" AFTER is_active'
        );
    }
    $done = true;
}

function json_response($data, int $code = 200): void
{
    http_response_code($code);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function json_error(string $msg, int $code = 400): void
{
    json_response(['ok' => false, 'error' => $msg], $code);
}

function recompute_active(PDO $pdo, string $code): void
{
    $stmt = $pdo->prepare(
        'SELECT id, wydanie_rank, data_obowiazywania, active_manual
           FROM procedures WHERE procedure_code = ?'
    );
    $stmt->execute([$code]);
    $rows = $stmt->fetchAll();
    if (!$rows) {
        return;
    }

    $mapped = [];
    foreach ($rows as $row) {
        $mapped[] = [
            'id' => (int)$row['id'],
            'edition_rank' => (int)$row['wydanie_rank'],
            'effective_date' => $row['data_obowiazywania'],
            'manual_locked' => (int)($row['active_manual'] ?? 0) === 1,
        ];
    }

    $update = $pdo->prepare('UPDATE procedures SET is_active = ? WHERE id = ?');
    foreach (active_flag_updates($mapped, date('Y-m-d')) as $change) {
        $update->execute([$change['is_active'], $change['id']]);
    }
}
