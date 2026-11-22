"""Rdzen OCR: tworzenie przeszukiwalnego PDF + zwracanie pelnego tekstu.

Logika oparta na istniejacym polish_ocr_gui.py, ale bez interfejsu Tkinter
i przystosowana do pracy w kolejce (worker).
"""
import io
import os
import re
import tempfile

import numpy as np
import fitz  # PyMuPDF
from PIL import Image, ImageOps, ImageFilter

import config

# Dozwolone wartosci wydania (rzymskie I..XIII lub liczba 1-99).
_EDITION_OK_RE = re.compile(
    r"^(XIII|VIII|XII|VII|III|IX|IV|XI|VI|II|X|V|I|\d{1,2})$"
)

_reader = None


def get_reader():
    """Leniwe ladowanie modelu EasyOCR (pierwsze uruchomienie jest dlugie)."""
    global _reader
    if _reader is None:
        try:
            import easyocr
            _reader = easyocr.Reader(config.OCR_LANGS, gpu=config.OCR_GPU)
        except OSError as e:
            # Typowy WinError 126: brak Visual C++ Redistributable lub uszkodzona
            # instalacja PyTorch. Zwracamy czytelna podpowiedz dla uzytkownika.
            raise RuntimeError(
                "Nie udalo sie zaladowac modelu OCR (PyTorch). "
                "1) Zainstaluj Microsoft Visual C++ Redistributable x64: "
                "https://aka.ms/vs/17/release/vc_redist.x64.exe i zrestartuj komputer. "
                "2) Przeinstaluj torch: pip uninstall -y torch torchvision && "
                "pip install torch torchvision --index-url "
                "https://download.pytorch.org/whl/cpu . "
                f"Szczegoly: {e}"
            ) from e
    return _reader


def is_image_file(path: str) -> bool:
    return path.lower().endswith((".png", ".jpg", ".jpeg", ".bmp", ".tiff"))


def _preprocess(img: Image.Image) -> np.ndarray:
    """Poprawa czytelnosci przed detekcja (skala szarosci + kontrast + wyostrzenie).

    Zwraca tablice numpy uzywana TYLKO do OCR (nie wplywa na zapisany PDF).
    """
    g = img.convert("L")
    g = ImageOps.autocontrast(g, cutoff=1)
    g = g.filter(ImageFilter.SHARPEN)
    return np.array(g)


def _ocr_image(img: Image.Image):
    """Zwraca liste fragmentow tekstu (bbox, text, conf) dla jednego obrazu."""
    reader = get_reader()
    img_np = _preprocess(img)
    result = reader.readtext(img_np, **config.OCR_PARAMS)
    texts = []
    for bbox, text, conf in result:
        texts.append({"text": text, "confidence": conf, "bbox": bbox})
    return texts


def _bbox_bounds(bbox):
    xs = [p[0] for p in bbox]
    ys = [p[1] for p in bbox]
    return min(xs), min(ys), max(xs), max(ys)


def _recover_edition(img: Image.Image, texts: list):
    """Pricelowe doczytanie wartosci WYDANIE (cienka cyfra "I" gubiona przez OCR).

    Znajduje blok ze slowem WYDANIE, wycina waski pasek NA PRAWO w tym samym
    wierszu, mocno go powieksza i rozpoznaje tylko cyfry rzymskie/arabskie.
    Wynik dopisuje jako dodatkowy blok (na prawo od WYDANIE), aby ekstraktor
    odczytal go z ukladu.
    """
    try:
        edition_block = next((t for t in texts if re.search(r"WYD", t["text"], re.IGNORECASE)), None)
        if not edition_block:
            return

        # jezeli wartosc jest juz w bloku WYDANIE (np. "WYDANIE: I") - nic nie rob
        tail = re.sub(r".*WYD\w*\s*[:.\-;]?\s*", "", edition_block["text"], flags=re.IGNORECASE)
        if tail.strip():
            return

        x0, y0, x1, y1 = _bbox_bounds(edition_block["bbox"])
        h = max(1.0, y1 - y0)
        W, H = img.size
        cx0 = int(max(0, x1))
        cx1 = int(min(W, x1 + h * 9))
        cy0 = int(max(0, y0 - h * 0.6))
        cy1 = int(min(H, y1 + h * 0.6))
        if cx1 - cx0 < 3 or cy1 - cy0 < 3:
            return

        crop = img.crop((cx0, cy0, cx1, cy1)).convert("L")
        scale = max(2, int(150 / h))           # powieksz tak, by tekst ~150 px
        crop = crop.resize((crop.width * scale, crop.height * scale))
        crop = ImageOps.autocontrast(crop, cutoff=1)
        arr = np.array(crop)

        reader = get_reader()
        res = reader.readtext(
            arr, allowlist="IVXLCDMivxlcdm0123456789",
            detail=1, paragraph=False,
            text_threshold=0.25, low_text=0.15, min_size=1, mag_ratio=2.0,
        )
        for _bb, txt, _conf in res:
            token = re.sub(r"[^A-Za-z0-9]", "", txt).upper().replace("L", "I").replace("|", "I")
            if token and _EDITION_OK_RE.match(token):
                new_bbox = [[x1 + 5, y0], [x1 + 25, y0], [x1 + 25, y1], [x1 + 5, y1]]
                texts.append({"text": token, "confidence": _conf, "bbox": new_bbox})
                return
    except Exception:
        # rozpoznawanie metadanych nie moze blokowac glownego przetwarzania
        return


def _add_invisible_text(doc, page_results):
    """Nakłada niewidoczna warstwe tekstowa na strony (PDF przeszukiwalny)."""
    for page_data in page_results:
        page_num = page_data["page"] - 1
        if page_num >= len(doc):
            continue
        page = doc[page_num]
        for item in page_data["texts"]:
            bbox = item["bbox"]
            text = item["text"]
            if not bbox or len(bbox) < 4:
                continue
            xs = [p[0] for p in bbox]
            ys = [p[1] for p in bbox]
            rect = fitz.Rect(min(xs), min(ys), max(xs), max(ys))
            try:
                annot = page.add_freetext_annot(
                    rect, text,
                    fontsize=max(8, min(14, (max(ys) - min(ys)) * 0.8)),
                    fontname="helv", text_color=(0, 0, 0, 0),
                )
                annot.set_border(width=0)
                annot.set_opacity(0)
            except Exception:
                pass


def _pdf_has_text_layer(doc) -> bool:
    """Czy PDF zawiera juz warstwe tekstowa (dokument cyfrowy, nie skan)."""
    chars = 0
    for page in doc:
        chars += len(page.get_text().strip())
        if chars > 80:
            return True
    return False


def _read_pdf_text_layer(doc):
    """Czyta gotowy tekst i pozycje slow bezposrednio z PDF (bez OCR).

    Zwraca (full_text, items) - identyczny format jak po OCR, ale dokladny.
    """
    full_parts = []
    items = []
    for i, page in enumerate(doc):
        full_parts.append(page.get_text())
        for w in page.get_text("words"):
            x0, y0, x1, y1, word = w[0], w[1], w[2], w[3], w[4]
            if word and word.strip():
                items.append({
                    "page": i + 1,
                    "text": word,
                    "bbox": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]],
                })
    return "\n".join(full_parts), items


def process_to_searchable_pdf(source_path: str, output_path: str):
    """Przetwarza PDF/obraz na przeszukiwalny PDF.

    Zwraca krotke (full_text, items):
      * full_text - pelny odczytany tekst (wszystkie strony polaczone),
      * items     - lista blokow {page, text, bbox} z polozeniem (do analizy
                    ukladu, np. odczytania wartosci w tym samym wierszu).
    """
    full_text_parts = []
    items = []

    def _collect(page_no, texts):
        for t in texts:
            items.append({"page": page_no, "text": t["text"], "bbox": t["bbox"]})
            full_text_parts.append(t["text"])

    if is_image_file(source_path):
        img = Image.open(source_path)
        if img.mode in ("RGBA", "LA", "P"):
            rgb = Image.new("RGB", img.size, (255, 255, 255))
            rgb.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)
            img = rgb
        tmp_pdf = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False).name
        img.save(tmp_pdf, "PDF", resolution=150.0)
        texts = _ocr_image(img)
        _recover_edition(img, texts)
        _collect(1, texts)
        doc = fitz.open(tmp_pdf)
        _add_invisible_text(doc, [{"page": 1, "texts": texts}])
        doc.save(output_path, garbage=4, deflate=True, clean=True)
        doc.close()
        os.unlink(tmp_pdf)
    else:
        doc = fitz.open(source_path)

        # PDF cyfrowy (ma juz tekst) - czytamy go wprost, bez OCR (dokladnie i szybko).
        if _pdf_has_text_layer(doc):
            full_text, items = _read_pdf_text_layer(doc)
            doc.save(output_path, garbage=4, deflate=True, clean=True)
            doc.close()
            return full_text, items

        # PDF skanowany (brak tekstu) - klasyczny OCR.
        page_results = []
        zoom = config.OCR_ZOOM_DPI / 72
        mat = fitz.Matrix(zoom, zoom)
        for page_num in range(len(doc)):
            pix = doc[page_num].get_pixmap(matrix=mat)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            texts = _ocr_image(img)
            _recover_edition(img, texts)
            _collect(page_num + 1, texts)
            page_results.append({"page": page_num + 1, "texts": texts})
        _add_invisible_text(doc, page_results)
        doc.save(output_path, garbage=4, deflate=True, clean=True)
        doc.close()

    return "\n".join(full_text_parts), items
