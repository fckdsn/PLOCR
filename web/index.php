<!DOCTYPE html>
<html lang="pl">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>System dokumentów szpitalnych - Procedury</title>
    <link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="topbar">
    <div class="brand">
        <span class="logo">SZ</span>
        <div>
            <h1>System Zarządzania - Procedury</h1>
            <p>Repozytorium dokumentów szpitalnych (OCR)</p>
        </div>
    </div>
    <button id="btnAdd" class="btn btn-primary">+ Dodaj nową procedurę</button>
</header>

<main class="container">
    <section class="toolbar">
        <input type="search" id="search" placeholder="Szukaj po kodzie lub tytule...">
        <label class="chk">
            <input type="checkbox" id="onlyActive"> Tylko aktywne
        </label>
        <button id="btnRefresh" class="btn btn-ghost">Odśwież</button>
    </section>

    <section class="table-wrap">
        <table class="grid">
            <thead>
                <tr>
                    <th>Kod procedury</th>
                    <th>Nazwa procedury</th>
                    <th>Wydanie</th>
                    <th>Data obowiązywania</th>
                    <th>Status</th>
                    <th>Plik</th>
                    <th>Akcje</th>
                </tr>
            </thead>
            <tbody id="procBody">
                <tr><td colspan="7" class="empty">Ładowanie...</td></tr>
            </tbody>
        </table>
    </section>
</main>

<!-- Panel kolejki -->
<aside id="queuePanel" class="queue-panel">
    <div class="queue-head">
        <h3>Kolejka przetwarzania</h3>
        <button id="queueToggle" class="btn btn-ghost btn-sm">_</button>
    </div>
    <div id="queueList" class="queue-list">
        <p class="queue-empty">Kolejka jest pusta.</p>
    </div>
</aside>

<!-- MODAL: wybor sposobu dodania -->
<div id="addModal" class="modal hidden">
    <div class="modal-box">
        <div class="modal-head">
            <h2>Dodaj nową procedurę</h2>
            <button class="modal-close" data-close>&times;</button>
        </div>
        <div class="modal-body add-choice">
            <button class="choice-card" id="choicePdf">
                <span class="choice-icon">PDF</span>
                <span class="choice-title">Wczytaj PDF / obraz</span>
                <span class="choice-desc">Wybierz plik z dysku</span>
            </button>
            <button class="choice-card" id="choiceScanner">
                <span class="choice-icon">SKAN</span>
                <span class="choice-title">Ze skanera</span>
                <span class="choice-desc">Pobierz bezpośrednio ze skanera</span>
            </button>
        </div>
        <input type="file" id="fileInput" accept=".pdf,.png,.jpg,.jpeg,.bmp,.tiff" hidden>
    </div>
</div>

<!-- MODAL: podglad i edycja odczytanych danych -->
<div id="reviewModal" class="modal hidden">
    <div class="modal-box">
        <div class="modal-head">
            <h2>Sprawdź odczytane dane</h2>
            <button class="modal-close" data-close>&times;</button>
        </div>
        <div class="modal-body">
            <p class="hint">Dane odczytano automatycznie z dokumentu. Popraw je w razie potrzeby i kliknij <b>Zapisz</b>.</p>
            <input type="hidden" id="rvJobId">
            <div class="form-row">
                <label>Kod procedury</label>
                <input type="text" id="rvCode" placeholder="np. QP-09/SZBI">
            </div>
            <div class="form-row">
                <label>Nazwa procedury</label>
                <input type="text" id="rvTitle" placeholder="np. PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZĄDZANIA">
            </div>
            <div class="form-grid">
                <div class="form-row">
                    <label>Wydanie</label>
                    <input type="text" id="rvWydanie" placeholder="np. I">
                </div>
                <div class="form-row">
                    <label>Data obowiązywania <small>(pusta = brak)</small></label>
                    <input type="date" id="rvData">
                </div>
            </div>
            <details class="raw">
                <summary>Pełny odczytany tekst (OCR)</summary>
                <pre id="rvRaw"></pre>
            </details>
            <div id="rvError" class="form-error hidden"></div>
        </div>
        <div class="modal-foot">
            <a id="rvPreview" class="btn btn-ghost" target="_blank">Podgląd PDF</a>
            <span class="spacer"></span>
            <button class="btn btn-ghost" data-close>Anuluj</button>
            <button id="rvSave" class="btn btn-primary">Zapisz</button>
        </div>
    </div>
</div>

<div id="toast" class="toast hidden"></div>

<script src="assets/app.js"></script>
</body>
</html>
