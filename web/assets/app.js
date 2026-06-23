// ---- Front-end logiki: lista procedur, kolejka, dodawanie, podglad/edycja ----
const API = 'api';
const $ = (s) => document.querySelector(s);

let procedures = [];
let reviewedJobs = new Set();   // zadania, ktorych okno juz pokazano

// ----------------------------------------------------------------------------
//  Pomocnicze
// ----------------------------------------------------------------------------
function toast(msg, type = '') {
    const t = $('#toast');
    t.textContent = msg;
    t.className = 'toast ' + type;
    setTimeout(() => t.classList.add('hidden'), 3200);
}

async function apiGet(path) {
    const r = await fetch(`${API}/${path}`);
    return r.json();
}
async function apiPost(path, body, isForm = false) {
    const opts = { method: 'POST' };
    if (isForm) { opts.body = body; }
    else { opts.headers = { 'Content-Type': 'application/json' }; opts.body = JSON.stringify(body); }
    const r = await fetch(`${API}/${path}`, opts);
    return r.json();
}

function esc(s) {
    return (s ?? '').toString()
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

// ----------------------------------------------------------------------------
//  Lista procedur (widok kolumnowy)
// ----------------------------------------------------------------------------
async function loadProcedures() {
    const res = await apiGet('procedures.php');
    if (!res.ok) { toast('Blad ladowania procedur', 'error'); return; }
    procedures = res.procedures;
    renderProcedures();
}

function renderProcedures() {
    const q = $('#search').value.trim().toLowerCase();
    const onlyActive = $('#onlyActive').checked;
    const body = $('#procBody');

    let rows = procedures.filter(p => {
        if (onlyActive && p.is_active !== 1) return false;
        if (!q) return true;
        return (p.procedure_code || '').toLowerCase().includes(q)
            || (p.procedure_title || '').toLowerCase().includes(q);
    });

    if (rows.length === 0) {
        body.innerHTML = '<tr><td colspan="7" class="empty">Brak procedur.</td></tr>';
        return;
    }

    const badge = { active: ['active', 'Aktywna'], inactive: ['inactive', 'Nieaktywna'], pending: ['pending', 'Oczekuje'] };
    body.innerHTML = rows.map(p => {
        const [cls, label] = badge[p.status] || badge.inactive;
        const data = p.data_obowiazywania ? esc(p.data_obowiazywania) : '<span style="color:#98a2b3">—</span>';
        const manual = p.active_manual === 1;
        const manualHint = manual
            ? ' <button type="button" class="link-btn" data-reset-auto="' + p.id + '" title="Przywróć automatyczny status">Auto</button>'
            : '';
        return `<tr class="${p.is_active === 1 ? '' : 'inactive'}">
            <td><span class="code">${esc(p.procedure_code)}</span></td>
            <td>${esc(p.procedure_title)}</td>
            <td>${esc(p.wydanie)}</td>
            <td>${data}</td>
            <td class="status-cell">
                <label class="active-toggle" title="Ustaw aktywność ręcznie">
                    <input type="checkbox" data-toggle-active="${p.id}" ${p.is_active === 1 ? 'checked' : ''}>
                    <span class="badge ${cls}">${label}</span>
                </label>${manualHint}
            </td>
            <td><a class="link" href="${API}/download.php?id=${p.id}">Pobierz PDF</a></td>
            <td><button class="btn btn-ghost btn-sm btn-danger" data-delproc="${p.id}"
                        data-code="${esc(p.procedure_code)}" data-wyd="${esc(p.wydanie)}">Usuń</button></td>
        </tr>`;
    }).join('');
}

// ----------------------------------------------------------------------------
//  Kolejka przetwarzania (odpytywanie)
// ----------------------------------------------------------------------------
async function pollJobs() {
    let res;
    try { res = await apiGet('jobs.php'); } catch (e) { return; }
    if (!res.ok) return;

    const list = $('#queueList');
    const active = res.jobs.filter(j => j.status !== 'done');

    if (active.length === 0) {
        list.innerHTML = '<p class="queue-empty">Kolejka jest pusta.</p>';
    } else {
        const labels = { queued: 'W kolejce', processing: 'Przetwarzanie', pending_review: 'Do sprawdzenia', error: 'Błąd' };
        list.innerHTML = active.map(j => {
            const name = esc(j.original_filename || (j.source_type === 'scanner' ? 'Skan' : 'Dokument'));
            const spin = j.status === 'processing' ? '<span class="spinner"></span>' : '';
            let action = '';
            if (j.status === 'pending_review') {
                action = `<button class="btn btn-primary btn-sm" data-review="${j.id}">Sprawdź dane</button>
                          <button class="btn btn-ghost btn-sm btn-danger" data-deljob="${j.id}">Usuń</button>`;
            } else if (j.status === 'error') {
                action = `<button class="btn btn-ghost btn-sm btn-danger" data-deljob="${j.id}">Usuń</button>`;
            } else {
                action = `<button class="btn btn-ghost btn-sm" data-deljob="${j.id}">Anuluj</button>`;
            }
            const err = j.status === 'error' && j.error_message
                ? `<div style="color:#d23c3c;font-size:12px;margin-top:4px">${esc(j.error_message)}</div>` : '';
            return `<div class="queue-item">
                <div class="qi-name">${name}</div>
                <div class="qi-row">
                    <span class="qi-status ${j.status}">${spin}${labels[j.status] || j.status}</span>
                    ${action}
                </div>${err}
            </div>`;
        }).join('');
    }

    // Automatyczne otwarcie okna podgladu dla pierwszego nowego zadania
    const ready = active.find(j => j.status === 'pending_review' && !reviewedJobs.has(String(j.id)));
    if (ready && $('#reviewModal').classList.contains('hidden')) {
        openReview(ready.id);
    }
}

// ----------------------------------------------------------------------------
//  Dodawanie - wybor sposobu
// ----------------------------------------------------------------------------
function openAddModal()  { $('#addModal').classList.remove('hidden'); }
function closeModals()   { document.querySelectorAll('.modal').forEach(m => m.classList.add('hidden')); }

$('#btnAdd').onclick = openAddModal;
$('#choicePdf').onclick = () => $('#fileInput').click();
$('#choiceScanner').onclick = async () => {
    closeModals();
    const res = await apiPost('upload.php', new URLSearchParams({ source: 'scanner' }), true);
    if (res.ok) { toast('Dodano zadanie skanowania do kolejki', 'ok'); pollJobs(); }
    else { toast(res.error || 'Blad', 'error'); }
};

$('#fileInput').onchange = async (e) => {
    const files = [...e.target.files];
    e.target.value = '';
    closeModals();
    // Kolejka: kazdy plik dodawany jest osobno, mozna od razu dodawac kolejne
    for (const file of files) {
        const fd = new FormData();
        fd.append('source', 'pdf');
        fd.append('file', file);
        const res = await apiPost('upload.php', fd, true);
        if (res.ok) toast(`Dodano do kolejki: ${file.name}`, 'ok');
        else toast(`${file.name}: ${res.error || 'blad'}`, 'error');
    }
    pollJobs();
};

// ----------------------------------------------------------------------------
//  Okno podgladu / edycji odczytanych danych
// ----------------------------------------------------------------------------
async function openReview(jobId) {
    const res = await apiGet(`job_get.php?id=${jobId}`);
    if (!res.ok) { toast(res.error || 'Blad', 'error'); return; }
    const j = res.job;
    reviewedJobs.add(String(jobId));

    $('#rvJobId').value = j.id;
    $('#rvCode').value = j.extracted_code || '';
    $('#rvTitle').value = j.extracted_title || '';
    $('#rvWydanie').value = j.extracted_wydanie || '';
    $('#rvData').value = j.extracted_data || '';
    $('#rvRaw').textContent = j.raw_ocr_text || '(brak tekstu)';
    $('#rvError').classList.add('hidden');
    $('#rvPreview').href = `uploads/${j.processed_file_path}`;

    $('#reviewModal').classList.remove('hidden');
}

$('#rvSave').onclick = async () => {
    const payload = {
        job_id: parseInt($('#rvJobId').value, 10),
        code: $('#rvCode').value.trim(),
        title: $('#rvTitle').value.trim(),
        wydanie: $('#rvWydanie').value.trim(),
        data: $('#rvData').value.trim(),
    };
    const err = $('#rvError');
    err.classList.add('hidden');

    $('#rvSave').disabled = true;
    const res = await apiPost('save_procedure.php', payload);
    $('#rvSave').disabled = false;

    if (res.ok) {
        closeModals();
        toast('Procedura zapisana', 'ok');
        loadProcedures();
        pollJobs();
    } else {
        err.textContent = res.error || 'Blad zapisu';
        err.classList.remove('hidden');
    }
};

// ----------------------------------------------------------------------------
//  Zdarzenia globalne
// ----------------------------------------------------------------------------
document.addEventListener('click', async (e) => {
    if (e.target.matches('[data-close]')) closeModals();
    if (e.target.classList.contains('modal')) closeModals();

    const reviewBtn = e.target.closest('[data-review]');
    if (reviewBtn) openReview(reviewBtn.dataset.review);

    const delBtn = e.target.closest('[data-deljob]');
    if (delBtn) {
        if (!confirm('Usunąć dokument z kolejki?')) return;
        // jezeli usuwamy zadanie ktore mialo otwarte okno podgladu - zamknij je
        if ($('#rvJobId').value === delBtn.dataset.deljob) closeModals();
        await apiPost('job_delete.php', { id: parseInt(delBtn.dataset.deljob, 10) });
        pollJobs();
    }

    const delProc = e.target.closest('[data-delproc]');
    if (delProc) {
        const info = `${delProc.dataset.code} (wydanie ${delProc.dataset.wyd})`;
        if (!confirm(`Usunąć procedurę ${info}?\nPlik zostanie usunięty z listy.`)) return;
        const res = await apiPost('procedure_delete.php', { id: parseInt(delProc.dataset.delproc, 10) });
        if (res.ok) { toast('Procedura usunięta', 'ok'); loadProcedures(); }
        else { toast(res.error || 'Błąd usuwania', 'error'); }
    }

    const resetAuto = e.target.closest('[data-reset-auto]');
    if (resetAuto) {
        const id = parseInt(resetAuto.dataset.resetAuto, 10);
        const res = await apiPost('procedure_set_active.php', { id, reset_auto: true });
        if (res.ok) { toast('Przywrócono automatyczny status', 'ok'); loadProcedures(); }
        else { toast(res.error || 'Błąd', 'error'); }
    }
});

document.addEventListener('change', async (e) => {
    const cb = e.target.closest('[data-toggle-active]');
    if (!cb) return;
    const id = parseInt(cb.dataset.toggleActive, 10);
    const isActive = cb.checked ? 1 : 0;
    const res = await apiPost('procedure_set_active.php', { id, is_active: isActive });
    if (res.ok) {
        toast(isActive ? 'Oznaczono jako aktywną (ręcznie)' : 'Oznaczono jako nieaktywną (ręcznie)', 'ok');
        loadProcedures();
    } else {
        cb.checked = !cb.checked;
        toast(res.error || 'Błąd zapisu', 'error');
    }
});

$('#search').oninput = renderProcedures;
$('#onlyActive').onchange = renderProcedures;
$('#btnRefresh').onclick = () => { loadProcedures(); pollJobs(); };
$('#queueToggle').onclick = () => $('#queuePanel').classList.toggle('collapsed');

// ----------------------------------------------------------------------------
//  Start
// ----------------------------------------------------------------------------
loadProcedures();
pollJobs();
setInterval(pollJobs, 3000);
