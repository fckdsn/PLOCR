"""Konfiguracja workera OCR.

Wartosci mozna nadpisac przez zmienne srodowiskowe (np. w pliku .env
lub w systemie). Domyslne ustawienia pasuja do XAMPP / lokalnego MySQL.
"""
import os

# --- Baza danych (taka sama jak w web/api/config.php) ---
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME", "hospital_docs")
DB_USER = os.getenv("DB_USER", "root")
DB_PASS = os.getenv("DB_PASS", "D@rk2125")

# --- Katalogi plikow ---
# Folder na wgrane pliki (musi byc ten sam co w PHP: web/uploads).
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
