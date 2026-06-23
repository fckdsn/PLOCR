<?php
// Zapis zatwierdzonych danych (przycisk "Zapisz" w oknie podgladu).
// Tworzy rekord w tabeli `procedures`, laczy zadanie i przelicza aktywnosc.
require __DIR__ . '/db.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    json_error('Tylko POST', 405);
}

$body = json_decode(file_get_contents('php://input'), true);
if (!is_array($body)) $body = $_POST;

$jobId   = (int)($body['job_id'] ?? 0);
$code    = trim((string)($body['code'] ?? ''));
$title   = trim((string)($body['title'] ?? ''));
$wydanie = trim((string)($body['wydanie'] ?? ''));
$data    = trim((string)($body['data'] ?? ''));  // '' lub 'YYYY-MM-DD'

if ($jobId <= 0)       json_error('Brak job_id');
if ($code === '')      json_error('Kod procedury jest wymagany');
if ($title === '')     json_error('Tytul procedury jest wymagany');
if ($wydanie === '')   $wydanie = 'I';

// Walidacja daty (jezeli podana)
$dataDb = null;
if ($data !== '' && $data !== '-') {
    $d = DateTime::createFromFormat('Y-m-d', $data);
    if (!$d || $d->format('Y-m-d') !== $data) {
        json_error('Data musi byc w formacie YYYY-MM-DD (lub pusta)');
    }
    $dataDb = $data;
}

$code = strtoupper($code);
$rank = wydanie_to_rank($wydanie);

$pdo = db();

// Pobierz zadanie
$stmt = $pdo->prepare('SELECT * FROM scan_jobs WHERE id = ?');
$stmt->execute([$jobId]);
$job = $stmt->fetch();
if (!$job) json_error('Nie znaleziono zadania', 404);
if (!$job['processed_file_path']) json_error('Zadanie nie ma gotowego pliku PDF');

// Zabezpieczenie: nie moze byc dwoch identycznych procedur (kod + wydanie)
$chk = $pdo->prepare(
    'SELECT id FROM procedures WHERE procedure_code = ? AND wydanie = ?'
);
$chk->execute([$code, strtoupper($wydanie)]);
if ($chk->fetch()) {
    json_error("Procedura $code, wydanie $wydanie juz istnieje.", 409);
}

try {
    $pdo->beginTransaction();

    $ins = $pdo->prepare(
        'INSERT INTO procedures
            (procedure_code, procedure_title, wydanie, wydanie_rank,
             data_obowiazywania, is_active, file_path, original_filename)
         VALUES (?, ?, ?, ?, ?, 1, ?, ?)'
    );
    $ins->execute([
        $code, $title, strtoupper($wydanie), $rank, $dataDb,
        $job['processed_file_path'], $job['original_filename'],
    ]);
    $procId = (int)$pdo->lastInsertId();

    // Przelicz, ktore wydanie jest aktywne (deaktywuj starsze)
    recompute_active($pdo, $code);

    // Zamknij zadanie
    $upd = $pdo->prepare(
        "UPDATE scan_jobs SET status='done', procedure_id=? WHERE id=?"
    );
    $upd->execute([$procId, $jobId]);

    $pdo->commit();
} catch (Throwable $e) {
    $pdo->rollBack();
    json_error('Blad zapisu: ' . $e->getMessage(), 500);
}

json_response(['ok' => true, 'procedure_id' => $procId]);
