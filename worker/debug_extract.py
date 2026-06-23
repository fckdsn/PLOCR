"""Narzedzie diagnostyczne dla rozpoznawania metadanych.

Tryby uzycia:
    python debug_extract.py                 # ostatnie zadanie z bazy (tylko tekst)
    python debug_extract.py 5               # zadanie o id=5 z bazy (tylko tekst)
    python debug_extract.py plik.txt        # tekst z pliku
    python debug_extract.py skan.pdf        # PELNY test: OCR + bloki + ekstrakcja
    python debug_extract.py obraz.png       #   (pokazuje uklad blokow przy WYDANIE)
"""
import os
import sys
import json
import re

import extractor

_IMG_EXT = (".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tiff")


def from_db(job_id=None):
    import db
    conn = db.get_connection()
    with conn.cursor() as cur:
        if job_id:
            cur.execute("SELECT id, raw_ocr_text FROM scan_jobs WHERE id=%s", (job_id,))
        else:
            cur.execute(
                "SELECT id, raw_ocr_text FROM scan_jobs "
                "WHERE raw_ocr_text IS NOT NULL ORDER BY id DESC LIMIT 1"
            )
        row = cur.fetchone()
    if not row:
        print("Brak zadan z tekstem OCR w bazie.")
        sys.exit(1)
    return row["id"], row["raw_ocr_text"]


def _bounds(bbox):
    xs = [p[0] for p in bbox]
    ys = [p[1] for p in bbox]
    return min(xs), min(ys), max(xs), max(ys)


def run_on_file(path):
    """Pelny test na realnym pliku: OCR -> bloki -> ekstrakcja."""
    import tempfile
    import ocr_core

    out = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False).name
    print("Uruchamiam OCR (moze chwile potrwac)...")
    text, items = ocr_core.process_to_searchable_pdf(path, out)
    try:
        os.unlink(out)
    except OSError:
        pass

    print("=" * 70)
    print("--- SUROWY TEKST OCR ---")
    print(text)

    print("=" * 70)
    print("--- BLOKI PRZY 'WYDANIE' (uklad wiersza) ---")
    for it in items:
        if re.search(r"WYD", it["text"], re.IGNORECASE):
            x0, y0, x1, y1 = _bounds(it["bbox"])
            cy = (y0 + y1) / 2.0
            h = max(1.0, y1 - y0)
            print(f"\n[WYDANIE] '{it['text']}'  (x:{x0:.0f}-{x1:.0f} y:{y0:.0f}-{y1:.0f})")
            print("  w tym samym wierszu, na prawo:")
            row = []
            for o in items:
                if o is it or o.get("page") != it.get("page"):
                    continue
                ox0, oy0, ox1, oy1 = _bounds(o["bbox"])
                if abs((oy0 + oy1) / 2.0 - cy) <= max(h, oy1 - oy0) * 0.6 and ox1 > x0:
                    row.append((ox0, o["text"]))
            for ox0, t in sorted(row):
                print(f"    x:{ox0:.0f}  '{t}'")

    print("=" * 70)
    print("--- WYNIK EKSTRAKCJI (z analiza ukladu) ---")
    print(json.dumps(extractor.extract_all(text, items), indent=2, ensure_ascii=False))
    print("=" * 70)


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else None

    if arg and arg.lower().endswith(_IMG_EXT) and os.path.isfile(arg):
        run_on_file(arg)
        return

    if arg and arg.endswith(".txt"):
        with open(arg, encoding="utf-8") as f:
            text = f.read()
        job_id = arg
    elif arg and arg.isdigit():
        job_id, text = from_db(int(arg))
    else:
        job_id, text = from_db()

    print("=" * 70)
    print(f"ZADANIE: {job_id}")
    print("--- SUROWY TEKST OCR ---")
    print(text)
    print("=" * 70)
    print("--- WYNIK EKSTRAKCJI (tylko tekst) ---")
    print(json.dumps(extractor.extract_all(text), indent=2, ensure_ascii=False))
    print("=" * 70)


if __name__ == "__main__":
    main()
