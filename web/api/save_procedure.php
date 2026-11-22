<?php
// Zapis zatwierdzonych danych (przycisk "Zapisz" w oknie podgladu).
// Tworzy rekord w tabeli `procedures`, laczy zadanie i przelicza aktywnosc.
require __DIR__ . '/db.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    json_error('Tylko POST', 405);
}

$body = json_decode(file_get_contents('php://input'), true);
if (!is_array($body)) $body = $_POST;

$validated = validate_save_request(is_array($body) ? $body : []);
if (!$validated['ok']) {
    json_error($validated['error']);
}

$jobId = $validated['job_id'];
$code = $validated['code'];
$title = $validated['title'];
$edition = $validated['edition'];
$rank = $validated['edition_rank'];
$dataDb = $validated['effective_date'];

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
$chk->execute([$code, $edition]);
if ($chk->fetch()) {
    json_error("Procedura $code, wydanie $edition juz istnieje.", 409);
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
        $code, $title, $edition, $rank, $dataDb,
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
