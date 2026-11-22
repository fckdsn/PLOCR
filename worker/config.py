"""Konfiguracja workera OCR.

Wartosci mozna nadpisac przez zmienne srodowiskowe.
Lokalny DB_PASS mozna zapisac w config.local.json w katalogu projektu.
"""
import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_local_config_path = os.path.join(BASE_DIR, "config.local.json")
_local_config = {}
if os.path.isfile(_local_config_path):
    with open(_local_config_path, encoding="utf-8-sig") as _config_file:
        _local_config = json.load(_config_file)

# --- Baza danych (taka sama jak w web/api/config.php) ---
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME", "hospital_docs")
DB_USER = os.getenv("DB_USER", "root")
DB_PASS = os.getenv("DB_PASS", _local_config.get("DB_PASS", ""))

# --- Katalogi plikow ---
# Folder na wgrane pliki (musi byc ten sam co w PHP: web/uploads).
UPLOAD_DIR = os.getenv("UPLOAD_DIR", os.path.join(BASE_DIR, "web", "uploads"))
SOURCE_DIR = os.path.join(UPLOAD_DIR, "source")        # oryginaly
PROCESSED_DIR = os.path.join(UPLOAD_DIR, "processed")  # przeszukiwalne PDF

# --- OCR ---
OCR_LANGS = ["pl", "en"]
OCR_GPU = os.getenv("OCR_GPU", "0") == "1"
OCR_ZOOM_DPI = int(os.getenv("OCR_ZOOM_DPI", "300"))   # wyzsze DPI = lepszy maly tekst

# Parametry detekcji EasyOCR dostrojone pod maly/cienki tekst (np. wydanie "I").
# Nizsze progi + wieksze mag_ratio = wieksza czulosc na drobne znaki.
OCR_PARAMS = dict(
    paragraph=False,
    detail=1,
    text_threshold=0.5,    # domyslnie 0.7
    low_text=0.3,          # domyslnie 0.4
    link_threshold=0.4,
    mag_ratio=2.0,         # powieksza obraz wewnetrznie (drobny tekst)
    contrast_ths=0.05,
    adjust_contrast=0.7,
    min_size=1,            # nie odrzucaj malutkich pol (cienkie "I")
)

# --- Worker ---
POLL_INTERVAL_SEC = float(os.getenv("POLL_INTERVAL_SEC", "3"))

for _d in (UPLOAD_DIR, SOURCE_DIR, PROCESSED_DIR):
    os.makedirs(_d, exist_ok=True)
