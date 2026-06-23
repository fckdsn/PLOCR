<?php
// Konfiguracja bazy danych (taka sama jak w worker/config.py).
// Wartosci mozna nadpisac zmiennymi srodowiskowymi.

return [
    'db_host' => getenv('DB_HOST') ?: '127.0.0.1',
    'db_port' => getenv('DB_PORT') ?: '3306',
    'db_name' => getenv('DB_NAME') ?: 'hospital_docs',
    'db_user' => getenv('DB_USER') ?: 'root',
    'db_pass' => getenv('DB_PASS') !== false ? getenv('DB_PASS') : 'D@rk2125',

    // Folder z plikami (wspoldzielony z workerem Pythona).
    'upload_dir' => __DIR__ . '/../uploads',
];
