<?php
// Pure business rules. No database and no HTTP.
// Database column names stay in the SQL layer; this file uses English names.

const ALLOWED_UPLOAD_EXTENSIONS = ['pdf', 'png', 'jpg', 'jpeg', 'bmp', 'tiff'];
const MAX_UPLOAD_BYTES = 52428800;

function edition_to_rank(?string $edition): int
{
    if ($edition === null) {
        return 1;
    }
    $edition = strtoupper(trim($edition));
    if ($edition === '') {
        return 1;
    }
    if (ctype_digit($edition)) {
        return (int)$edition;
    }

    $values = [
        'I' => 1, 'V' => 5, 'X' => 10, 'L' => 50,
        'C' => 100, 'D' => 500, 'M' => 1000,
    ];
    if (!preg_match('/^[IVXLCDM]+$/', $edition)) {
        return 1;
    }

    $total = 0;
    $previous = 0;
    for ($index = strlen($edition) - 1; $index >= 0; $index--) {
        $value = $values[$edition[$index]];
        if ($value < $previous) {
            $total -= $value;
        } else {
            $total += $value;
            $previous = $value;
        }
    }
    return $total > 0 ? $total : 1;
}

/**
 * Rows use: id, edition_rank, effective_date, manual_locked.
 * The active row is the highest rank whose date is today or earlier, or empty.
 * A future date does not replace the current edition.
 * If every date is still in the future, the highest rank is chosen.
 * Rows locked manually are not included in the returned updates.
 */
function active_flag_updates(array $rows, string $today): array
{
    $activeId = null;
    $bestRank = -1;

    foreach ($rows as $row) {
        $effectiveDate = $row['effective_date'];
        $eligible = ($effectiveDate === null || $effectiveDate === '')
            || ($effectiveDate <= $today);
        $rank = (int)$row['edition_rank'];
        if ($eligible && $rank > $bestRank) {
            $bestRank = $rank;
            $activeId = (int)$row['id'];
        }
    }

    if ($activeId === null) {
        foreach ($rows as $row) {
            $rank = (int)$row['edition_rank'];
            if ($rank > $bestRank) {
                $bestRank = $rank;
                $activeId = (int)$row['id'];
            }
        }
    }

    $updates = [];
    foreach ($rows as $row) {
        if (!empty($row['manual_locked'])) {
            continue;
        }
        $updates[] = [
            'id' => (int)$row['id'],
            'is_active' => ((int)$row['id'] === $activeId) ? 1 : 0,
        ];
    }
    return $updates;
}

function procedure_display_status(int $isActive, ?string $effectiveDate, string $today): string
{
    if ($isActive === 1) {
        return 'active';
    }
    if ($effectiveDate !== null && $effectiveDate !== '' && $effectiveDate > $today) {
        return 'pending';
    }
    return 'inactive';
}

function validate_save_request(array $body): array
{
    $jobId = (int)($body['job_id'] ?? 0);
    $code = trim((string)($body['code'] ?? ''));
    $title = trim((string)($body['title'] ?? ''));
    $edition = trim((string)($body['wydanie'] ?? ''));
    $rawDate = trim((string)($body['data'] ?? ''));

    if ($jobId <= 0) {
        return ['ok' => false, 'error' => 'Brak job_id'];
    }
    if ($code === '') {
        return ['ok' => false, 'error' => 'Kod procedury jest wymagany'];
    }
    if ($title === '') {
        return ['ok' => false, 'error' => 'Tytul procedury jest wymagany'];
    }
    if ($edition === '') {
        $edition = 'I';
    }

    $effectiveDate = null;
    if ($rawDate !== '' && $rawDate !== '-') {
        $parsed = DateTime::createFromFormat('Y-m-d', $rawDate);
        $parseError = DateTime::getLastErrors();
        $hasError = is_array($parseError)
            && (($parseError['warning_count'] ?? 0) > 0 || ($parseError['error_count'] ?? 0) > 0);
        if (!$parsed || $hasError || $parsed->format('Y-m-d') !== $rawDate) {
            return ['ok' => false, 'error' => 'Data musi byc w formacie YYYY-MM-DD (lub pusta)'];
        }
        $effectiveDate = $rawDate;
    }

    $code = strtoupper($code);
    $edition = strtoupper($edition);

    return [
        'ok' => true,
        'job_id' => $jobId,
        'code' => $code,
        'title' => $title,
        'edition' => $edition,
        'edition_rank' => edition_to_rank($edition),
        'effective_date' => $effectiveDate,
    ];
}

function is_allowed_upload_extension(string $extension): bool
{
    return in_array(strtolower($extension), ALLOWED_UPLOAD_EXTENSIONS, true);
}

function upload_is_too_large(int $sizeBytes): bool
{
    return $sizeBytes > MAX_UPLOAD_BYTES;
}

function storage_filename(string $originalName, string $stamp, string $randomSuffix): string
{
    $extension = strtolower(pathinfo($originalName, PATHINFO_EXTENSION));
    $stem = pathinfo($originalName, PATHINFO_FILENAME);
    $safeStem = preg_replace('/[^A-Za-z0-9._-]/', '_', $stem);
    return $safeStem . '_' . $stamp . '_' . $randomSuffix . '.' . $extension;
}

function download_filename(string $procedureCode, string $edition): string
{
    $raw = $procedureCode . '_wyd_' . $edition;
    $safe = preg_replace('/[^A-Za-z0-9._-]/', '_', $raw);
    return $safe . '.pdf';
}
