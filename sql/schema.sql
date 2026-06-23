-- =====================================================================
--  System dokumentów szpitalnych - schemat bazy danych (MySQL / MariaDB)
-- =====================================================================
--  Uruchom:  mysql -u root -p < sql/schema.sql
-- =====================================================================

CREATE DATABASE IF NOT EXISTS hospital_docs
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE hospital_docs;

-- ---------------------------------------------------------------------
--  TABELA 1: procedures
--  Gotowe, zatwierdzone dokumenty (procedura, wydanie, data, plik).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS procedures (
    id                  INT UNSIGNED NOT NULL AUTO_INCREMENT,
    procedure_code      VARCHAR(64)  NOT NULL,            -- np. QP-09/SZBI
    procedure_title     VARCHAR(512) NOT NULL,            -- np. PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA
    wydanie             VARCHAR(16)  NOT NULL DEFAULT 'I', -- np. I, II, III
    wydanie_rank        INT          NOT NULL DEFAULT 1,   -- liczbowa wartosc wydania do sortowania
    data_obowiazywania  DATE         NULL,                 -- NULL = brak daty (na stronie pokazujemy "-")
    is_active           TINYINT(1)   NOT NULL DEFAULT 1,   -- 1 = aktywna, 0 = nieaktywna
    active_manual       TINYINT(1)   NOT NULL DEFAULT 0,   -- 1 = status ustawiony recznie (nie nadpisuj auto)
    file_path           VARCHAR(512) NOT NULL,            -- sciezka do przeszukiwalnego PDF
    original_filename   VARCHAR(255) NULL,
    created_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    -- Nie moze istniec kilka identycznych procedur (ten sam kod + to samo wydanie)
    UNIQUE KEY uniq_code_wydanie (procedure_code, wydanie),
    KEY idx_code (procedure_code),
    KEY idx_active (is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
--  TABELA 2: scan_jobs
--  Kolejka skanowania + surowe dane odczytane z OCR.
--  status: queued -> processing -> pending_review -> done / error
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS scan_jobs (
    id                   INT UNSIGNED NOT NULL AUTO_INCREMENT,
    source_type          ENUM('pdf','scanner') NOT NULL DEFAULT 'pdf',
    status               ENUM('queued','processing','pending_review','done','error')
                            NOT NULL DEFAULT 'queued',
    original_filename    VARCHAR(255) NULL,
    source_file_path     VARCHAR(512) NULL,   -- wgrany plik (PDF/obraz) lub plik ze skanera
    processed_file_path  VARCHAR(512) NULL,   -- wynikowy przeszukiwalny PDF
    raw_ocr_text         MEDIUMTEXT   NULL,   -- pelny odczytany tekst (dane zeskanowane)
    -- pola odczytane automatycznie (uzytkownik moze je poprawic przed zapisem)
    extracted_code       VARCHAR(64)  NULL,
    extracted_title      VARCHAR(512) NULL,
    extracted_wydanie    VARCHAR(16)  NULL,
    extracted_data       DATE         NULL,
    error_message        TEXT         NULL,
    procedure_id         INT UNSIGNED NULL,   -- ustawiane po zatwierdzeniu (FK -> procedures.id)
    created_at           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at         DATETIME     NULL,
    PRIMARY KEY (id),
    KEY idx_status (status),
    CONSTRAINT fk_job_procedure FOREIGN KEY (procedure_id)
        REFERENCES procedures (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
