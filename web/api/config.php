<?php
// Konfiguracja bazy danych (taka sama jak w worker/config.py).
// Wartosci mozna nadpisac zmiennymi srodowiskowymi.
// Lokalny DB_PASS: config.local.json w katalogu projektu (poza web/).

$localConfigPath = dirname(__DIR__, 2) . '/config.local.json';
$localConfig = is_file($localConfigPath)
    ? json_decode(file_get_contents($localConfigPath), true, 512, JSON_THROW_ON_ERROR)
    : [];

return [
    'db_host' => getenv('DB_HOST') ?: '127.0.0.1',
    'db_port' => getenv('DB_PORT') ?: '3306',
    'db_name' => getenv('DB_NAME') ?: 'hospital_docs',
    'db_user' => getenv('DB_USER') ?: 'root',
    'db_pass' => getenv('DB_PASS') !== false ? getenv('DB_PASS') : ($localConfig['DB_PASS'] ?? ''),

    // Folder z plikami (wspoldzielony z workerem Pythona).
    'upload_dir' => __DIR__ . '/../uploads',
];
