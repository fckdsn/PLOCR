<?php
/**
 * Unit tests for web/api/domain.php.
 * Convention: AAA (Arrange-Act-Assert).
 *
 * Run: php tests/php/unit_test.php
 */
require_once __DIR__ . '/../../web/api/domain.php';

$failures = 0;
$passed = 0;

function check(bool $condition, string $name): void
{
    global $failures, $passed;
    if ($condition) {
        $passed++;
        echo "PASS $name\n";
        return;
    }
    $failures++;
    echo "FAIL $name\n";
}

function test_roman_four_has_rank_4(): void
{
    // Arrange
    $edition = 'IV';

    // Act
    $rank = edition_to_rank($edition);

    // Assert
    check($rank === 4, 'IV has rank 4');
}

function test_roman_nine_has_rank_9(): void
{
    // Arrange
    $edition = 'IX';

    // Act
    $rank = edition_to_rank($edition);

    // Assert
    check($rank === 9, 'IX has rank 9');
}

function test_roman_three_has_rank_3(): void
{
    // Arrange
    $edition = 'iii';

    // Act
    $rank = edition_to_rank($edition);

    // Assert
    check($rank === 3, 'iii has rank 3');
}

function test_arabic_number_is_used_as_rank(): void
{
    // Arrange
    $edition = '12';

    // Act
    $rank = edition_to_rank($edition);

    // Assert
    check($rank === 12, '12 has rank 12');
}

function test_empty_edition_defaults_to_rank_1(): void
{
    // Arrange
    $edition = '  ';

    // Act
    $rank = edition_to_rank($edition);

    // Assert
    check($rank === 1, 'blank edition has rank 1');
}

function test_null_edition_defaults_to_rank_1(): void
{
    // Arrange
    $edition = null;

    // Act
    $rank = edition_to_rank($edition);

    // Assert
    check($rank === 1, 'null edition has rank 1');
}

function test_letters_outside_roman_numerals_default_to_rank_1(): void
{
    // Arrange
    $edition = 'HELLO';

    // Act
    $rank = edition_to_rank($edition);

    // Assert
    check($rank === 1, 'HELLO has rank 1');
}

function test_future_edition_does_not_replace_the_current_one(): void
{
    // Arrange
    $rows = [
        ['id' => 1, 'edition_rank' => 1, 'effective_date' => '2020-01-01', 'manual_locked' => false],
        ['id' => 2, 'edition_rank' => 2, 'effective_date' => '2099-01-01', 'manual_locked' => false],
    ];

    // Act
    $updates = active_flag_updates($rows, '2026-11-22');
    $byId = [];
    foreach ($updates as $update) {
        $byId[$update['id']] = $update['is_active'];
    }

    // Assert
    check($byId[1] === 1 && $byId[2] === 0, 'future edition stays inactive');
}

function test_future_inactive_edition_is_shown_as_pending(): void
{
    // Arrange
    $isActive = 0;
    $effectiveDate = '2099-01-01';

    // Act
    $status = procedure_display_status($isActive, $effectiveDate, '2026-11-22');

    // Assert
    check($status === 'pending', 'future inactive edition is pending');
}

function test_active_row_is_shown_as_active(): void
{
    // Arrange
    $isActive = 1;

    // Act
    $status = procedure_display_status($isActive, '2099-01-01', '2026-11-22');

    // Assert
    check($status === 'active', 'active flag wins over a future date');
}

function test_past_inactive_row_is_shown_as_inactive(): void
{
    // Arrange
    $isActive = 0;

    // Act
    $status = procedure_display_status($isActive, '2020-01-01', '2026-11-22');

    // Assert
    check($status === 'inactive', 'past inactive edition is inactive');
}

function test_empty_date_is_eligible_and_the_higher_rank_wins(): void
{
    // Arrange
    $rows = [
        ['id' => 1, 'edition_rank' => 1, 'effective_date' => null, 'manual_locked' => false],
        ['id' => 2, 'edition_rank' => 2, 'effective_date' => null, 'manual_locked' => false],
    ];

    // Act
    $updates = active_flag_updates($rows, '2026-11-22');
    $byId = [];
    foreach ($updates as $update) {
        $byId[$update['id']] = $update['is_active'];
    }

    // Assert
    check($byId[1] === 0 && $byId[2] === 1, 'higher edition without a date is active');
}

function test_when_every_date_is_in_the_future_the_highest_rank_is_chosen(): void
{
    // Arrange
    $rows = [
        ['id' => 1, 'edition_rank' => 1, 'effective_date' => '2099-01-01', 'manual_locked' => false],
        ['id' => 2, 'edition_rank' => 3, 'effective_date' => '2099-06-01', 'manual_locked' => false],
    ];

    // Act
    $updates = active_flag_updates($rows, '2026-11-22');
    $byId = [];
    foreach ($updates as $update) {
        $byId[$update['id']] = $update['is_active'];
    }

    // Assert
    check($byId[2] === 1 && $byId[1] === 0, 'highest future edition is selected as fallback');
}

function test_manually_locked_row_is_left_unchanged(): void
{
    // Arrange
    $rows = [
        ['id' => 1, 'edition_rank' => 1, 'effective_date' => '2020-01-01', 'manual_locked' => false],
        ['id' => 2, 'edition_rank' => 2, 'effective_date' => '2020-01-01', 'manual_locked' => true],
    ];

    // Act
    $updates = active_flag_updates($rows, '2026-11-22');
    $ids = array_column($updates, 'id');

    // Assert
    check(!in_array(2, $ids, true) && $updates[0]['id'] === 1 && $updates[0]['is_active'] === 0,
        'manual row is not overwritten');
}

function test_save_request_requires_a_procedure_code(): void
{
    // Arrange
    $body = ['job_id' => 5, 'code' => '  ', 'title' => 'Tytul', 'wydanie' => 'I'];

    // Act
    $result = validate_save_request($body);

    // Assert
    check($result['ok'] === false && $result['error'] === 'Kod procedury jest wymagany',
        'missing code is rejected');
}

function test_save_request_requires_a_title(): void
{
    // Arrange
    $body = ['job_id' => 5, 'code' => 'QP-09/SZBI', 'title' => '', 'wydanie' => 'I'];

    // Act
    $result = validate_save_request($body);

    // Assert
    check($result['ok'] === false, 'missing title is rejected');
}

function test_save_request_rejects_an_impossible_date(): void
{
    // Arrange
    $body = [
        'job_id' => 5,
        'code' => 'QP-09/SZBI',
        'title' => 'Procedura',
        'wydanie' => 'I',
        'data' => '2024-02-31',
    ];

    // Act
    $result = validate_save_request($body);

    // Assert
    check($result['ok'] === false, 'impossible date is rejected');
}

function test_save_request_normalizes_code_and_defaults_edition(): void
{
    // Arrange
    $body = [
        'job_id' => '8',
        'code' => ' qp-09/szbi ',
        'title' => 'Procedura',
        'wydanie' => '',
        'data' => '',
    ];

    // Act
    $result = validate_save_request($body);

    // Assert
    check(
        $result['ok'] === true
        && $result['code'] === 'QP-09/SZBI'
        && $result['edition'] === 'I'
        && $result['edition_rank'] === 1
        && $result['effective_date'] === null,
        'code is uppercased and empty edition becomes I'
    );
}

function test_save_request_accepts_an_iso_date(): void
{
    // Arrange
    $body = [
        'job_id' => 8,
        'code' => 'QP-09/SZBI',
        'title' => 'Procedura',
        'wydanie' => 'iv',
        'data' => '2024-01-15',
    ];

    // Act
    $result = validate_save_request($body);

    // Assert
    check(
        $result['ok'] === true
        && $result['edition'] === 'IV'
        && $result['edition_rank'] === 4
        && $result['effective_date'] === '2024-01-15',
        'ISO date and roman edition are accepted'
    );
}

function test_pdf_extension_is_allowed(): void
{
    // Arrange
    $extension = 'PDF';

    // Act
    $allowed = is_allowed_upload_extension($extension);

    // Assert
    check($allowed === true, 'PDF extension is allowed');
}

function test_executable_extension_is_rejected(): void
{
    // Arrange
    $extension = 'exe';

    // Act
    $allowed = is_allowed_upload_extension($extension);

    // Assert
    check($allowed === false, 'exe extension is rejected');
}

function test_file_over_fifty_megabytes_is_rejected(): void
{
    // Arrange
    $size = MAX_UPLOAD_BYTES + 1;

    // Act
    $tooLarge = upload_is_too_large($size);

    // Assert
    check($tooLarge === true, 'file above 50 MB is rejected');
}

function test_file_of_exactly_fifty_megabytes_is_accepted(): void
{
    // Arrange
    $size = MAX_UPLOAD_BYTES;

    // Act
    $tooLarge = upload_is_too_large($size);

    // Assert
    check($tooLarge === false, 'file of exactly 50 MB is accepted');
}

function test_storage_filename_replaces_unsafe_characters(): void
{
    // Arrange
    $original = 'Raport QP (1).pdf';

    // Act
    $stored = storage_filename($original, '20261122', 'ab12cd');

    // Assert
    check($stored === 'Raport_QP__1__20261122_ab12cd.pdf', 'unsafe characters are replaced');
}

function test_download_filename_removes_a_slash_from_the_code(): void
{
    // Arrange
    $code = 'QP-09/SZBI';
    $edition = 'II';

    // Act
    $filename = download_filename($code, $edition);

    // Assert
    check($filename === 'QP-09_SZBI_wyd_II.pdf', 'slash in the code becomes an underscore');
}

$tests = [
    'test_roman_four_has_rank_4',
    'test_roman_nine_has_rank_9',
    'test_roman_three_has_rank_3',
    'test_arabic_number_is_used_as_rank',
    'test_empty_edition_defaults_to_rank_1',
    'test_null_edition_defaults_to_rank_1',
    'test_letters_outside_roman_numerals_default_to_rank_1',
    'test_future_edition_does_not_replace_the_current_one',
    'test_future_inactive_edition_is_shown_as_pending',
    'test_active_row_is_shown_as_active',
    'test_past_inactive_row_is_shown_as_inactive',
    'test_empty_date_is_eligible_and_the_higher_rank_wins',
    'test_when_every_date_is_in_the_future_the_highest_rank_is_chosen',
    'test_manually_locked_row_is_left_unchanged',
    'test_save_request_requires_a_procedure_code',
    'test_save_request_requires_a_title',
    'test_save_request_rejects_an_impossible_date',
    'test_save_request_normalizes_code_and_defaults_edition',
    'test_save_request_accepts_an_iso_date',
    'test_pdf_extension_is_allowed',
    'test_executable_extension_is_rejected',
    'test_file_over_fifty_megabytes_is_rejected',
    'test_file_of_exactly_fifty_megabytes_is_accepted',
    'test_storage_filename_replaces_unsafe_characters',
    'test_download_filename_removes_a_slash_from_the_code',
];

foreach ($tests as $test) {
    $test();
}

echo "\n$passed passed, $failures failed\n";
exit($failures === 0 ? 0 : 1);
