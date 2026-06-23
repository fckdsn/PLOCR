# System dokumentów szpitalnych (OCR + Web)

Aplikacja webowa do zarządzania procedurami szpitalnymi. Dokumenty (PDF/obraz
lub bezpośrednio ze skanera) trafiają do **kolejki**, są przetwarzane przez
**OCR (Python/EasyOCR)**, z dokumentu odczytywane są metadane:

- **Kod procedury** – np. `QP-09/SZBI`
- **Nazwa procedury** – np. `PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZĄDZANIA`
- **Wydanie** – np. `WYDANIE: I`
- **Data obowiązywania** – `DATA OBOWIĄZYWANIA` (jeśli brak → na stronie `—`)

Następnie użytkownik widzi **okno z odczytanymi danymi**, może je **poprawić**
i kliknąć **Zapisz**. Procedury wyświetlane są w **widoku kolumnowym** z
możliwością **pobrania przeszukiwalnego PDF**.

## Architektura

```
Przeglądarka  ──►  PHP (web/)  ──►  MySQL  ◄──  Worker Python (worker/)
   widok          API + upload      2 tabele       kolejka + OCR + ekstrakcja
```

- **PHP** (`web/`) – strona, API, upload plików, zapis procedur.
- **Python** (`worker/`) – worker kolejki: OCR, tworzenie przeszukiwalnego PDF,
  odczyt metadanych, opcjonalnie skanowanie (WIA/Windows).
- **MySQL** (`sql/schema.sql`) – 2 tabele:
  - `procedures` – zatwierdzone dokumenty (procedura, wydanie, data, plik, flaga `is_active`).
  - `scan_jobs` – kolejka + surowe dane odczytane przez OCR.

## Logika aktywności wydań

- Nie można dodać dwóch identycznych procedur (ten sam **kod + wydanie**) – blokada w bazie i API.
- Dla danego kodu **aktywne** jest **najwyższe wydanie**, którego data obowiązywania
  już nadeszła (`data <= dziś`) lub które nie ma daty.
- Starsze wydania automatycznie stają się **nieaktywne** (przekreślone, plakietka „Nieaktywna”).
- Wydanie z **przyszłą datą** ma status **„Oczekuje”** i nie wyłącza jeszcze poprzedniego.

## Instalacja

### 1. Baza danych (MySQL / MariaDB, np. z XAMPP)

```bash
mysql -u root -p < sql/schema.sql
```

### 2. Worker Python

```bash
cd worker
python -m venv ../ocr_env
../ocr_env/Scripts/activate      # Windows
pip install -r requirements.txt
python ocr_worker.py             # uruchom workera (zostaw działający)
```

> Pierwsze uruchomienie pobiera modele EasyOCR (`pl`, `en`) – chwilę trwa.
> Opcja „ze skanera” wymaga `pywin32` i podłączonego skanera (Windows/WIA).

### 3. Serwer PHP

```bash
cd web
php -S localhost:8000        # wymaga PHP z rozszerzeniem pdo_mysql
```

Otwórz: <http://localhost:8000>

### Konfiguracja

Dane dostępu do bazy ustaw w `web/api/config.php` i `worker/config.py`
(lub przez zmienne środowiskowe – patrz `.env.example`). Domyślnie pasują do
XAMPP (`root`, bez hasła).

## Przepływ użytkownika

1. **+ Dodaj nową procedurę** → wybór: **Wczytaj PDF** lub **Ze skanera**.
2. Plik trafia do **kolejki** (panel w prawym dolnym rogu) – można od razu dodawać kolejne.
3. Worker przetwarza dokument → status **„Do sprawdzenia”**.
4. Otwiera się **okno podglądu** z odczytanymi danymi – popraw → **Zapisz**.
5. Procedura pojawia się w tabeli; starsze wydania tego samego kodu są dezaktywowane.

## Pliki

| Ścieżka | Opis |
|---|---|
| `sql/schema.sql` | Schemat bazy (2 tabele) |
| `web/index.php` | Strona główna (widok kolumnowy) |
| `web/api/*.php` | API: upload, jobs, save, procedures, download |
| `web/assets/` | `style.css`, `app.js` |
| `worker/ocr_worker.py` | Worker kolejki |
| `worker/ocr_core.py` | OCR → przeszukiwalny PDF |
| `worker/extractor.py` | Odczyt metadanych (kod/tytuł/wydanie/data) |
| `worker/scanner.py` | Pobranie obrazu ze skanera (WIA) |
| `polish_ocr_gui.py` | Wcześniejsza wersja desktop (zachowana) |
