<?php
// Wspolne narzedzia: polaczenie PDO, odpowiedzi JSON, logika wydania/aktywnosci.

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

// --- Wydanie: zamiana "I/II/III..." (lub liczby) na wartosc liczbowa ---
function wydanie_to_rank(?string $w): int
{
    if ($w === null) return 1;
    $w = strtoupper(trim($w));
    if ($w === '') return 1;
    if (ctype_digit($w)) return (int)$w;

    $map = ['I' => 1, 'V' => 5, 'X' => 10, 'L' => 50,
            'C' => 100, 'D' => 500, 'M' => 1000];
    // walidacja: tylko znaki rzymskie
    if (!preg_match('/^[IVXLCDM]+$/', $w)) return 1;

    $total = 0; $prev = 0;
    for ($i = strlen($w) - 1; $i >= 0; $i--) {
        $val = $map[$w[$i]];
        if ($val < $prev) $total -= $val; else { $total += $val; $prev = $val; }
    }
    return $total > 0 ? $total : 1;
}

/**
 * Przelicza, ktora procedura o danym kodzie jest aktywna.
 * Regula: aktywna jest procedura o NAJWYZSZYM wydaniu, ktorej data
 * obowiazywania juz nadeszla (data <= dzis) lub nie ma daty.
 * Procedury z data w przyszlosci czekaja (nieaktywne) - dzieki temu
 * dodanie wydania II z przyszla data nie wylacza od razu wydania I.
 * Pozostale procedury tego kodu staja sie nieaktywne.
 */
function recompute_active(PDO $pdo, string $code): void
{
    $stmt = $pdo->prepare(
        'SELECT id, wydanie_rank, data_obowiazywania, active_manual
           FROM procedures WHERE procedure_code = ?'
    );
    $stmt->execute([$code]);
    $rows = $stmt->fetchAll();
    if (!$rows) return;

    $today = date('Y-m-d');
    $activeId = null;
    $bestRank = -1;
    foreach ($rows as $r) {
        $eligible = ($r['data_obowiazywania'] === null)
                  || ($r['data_obowiazywania'] <= $today);
        if ($eligible && (int)$r['wydanie_rank'] > $bestRank) {
            $bestRank = (int)$r['wydanie_rank'];
            $activeId = (int)$r['id'];
        }
    }

    // Jezeli zadna nie jest jeszcze "wymagalna", aktywuj najwyzsze wydanie.
    if ($activeId === null) {
        foreach ($rows as $r) {
            if ((int)$r['wydanie_rank'] > $bestRank) {
                $bestRank = (int)$r['wydanie_rank'];
                $activeId = (int)$r['id'];
            }
        }
    }

    $upd = $pdo->prepare('UPDATE procedures SET is_active = ? WHERE id = ?');
    foreach ($rows as $r) {
        // Procedury z recznym ustawieniem statusu - nie nadpisuj.
        if ((int)($r['active_manual'] ?? 0) === 1) {
            continue;
        }
        $upd->execute([((int)$r['id'] === $activeId) ? 1 : 0, (int)$r['id']]);
    }
}
