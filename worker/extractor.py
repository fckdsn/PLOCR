"""Wyciaganie metadanych dokumentu z tekstu OCR.

Rozpoznaje:
  * procedure_code   -> np. "QP-09/SZBI"
  * procedure_title  -> np. "PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA"
  * wydanie          -> np. "I" (WYDANIE: I)
  * data             -> DATA OBOWIAZYWANIA (jezeli brak -> None)

Uwzglednia typowe bledy OCR (np. litera O zamiast cyfry 0, uklad kolumnowy).
"""
import re
import datetime

# Ujednolicenie roznych myslnikow uzywanych w OCR (–, —, −) do zwyklego "-".
_DASHES = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"

# Litery, ktore OCR czesto myli z cyframi (uzywane TYLKO w czesci numerycznej kodu).
_LETTER_TO_DIGIT = {
    "O": "0", "Q": "0", "D": "0",
    "I": "1", "L": "1", "|": "1",
    "Z": "2",
    "S": "5",
    "G": "6",
    "T": "7",
    "B": "8",
}


def _normalize(text: str) -> str:
    for d in _DASHES:
        text = text.replace(d, "-")
    text = re.sub(r"[ \t]+", " ", text)
    return text


def _digits_from_ocr(segment: str) -> str:
    """Zamienia litery pomylone przez OCR na cyfry w segmencie numerycznym."""
    out = []
    for ch in segment.upper():
        if ch.isdigit():
            out.append(ch)
        elif ch in _LETTER_TO_DIGIT:
            out.append(_LETTER_TO_DIGIT[ch])
        # inne znaki (spacje) pomijamy
    return "".join(out)


# --------------------------------------------------------------------------
#  KOD PROCEDURY  np. QP-09/SZBI , PJ-3/SZJ , IO-12/BHP
#  Czesc srodkowa (numer) bywa odczytana jako "O9" zamiast "09".
# --------------------------------------------------------------------------
_CODE_RE = re.compile(
    r"\b([A-Z]{1,4})\s*-\s*([A-Z0-9|]{1,4})\s*/\s*([A-Z0-9]{2,12})\b",
    re.IGNORECASE,
)


def extract_code(text: str):
    m = _CODE_RE.search(text)
    if not m:
        return None
    prefix = m.group(1).upper()
    number = _digits_from_ocr(m.group(2))
    suffix = m.group(3).upper()
    if not number:
        number = m.group(2).upper()
    return f"{prefix}-{number}/{suffix}"


# --------------------------------------------------------------------------
#  TYTUL PROCEDURY  np. PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA
#  W ukladzie kolumnowym OCR wplata nazwe szpitala - bierzemy tylko slowa
#  pisane WIELKIMI literami (tak jest zapisany tytul procedury).
# --------------------------------------------------------------------------
_TITLE_RE = re.compile(
    r"(PROCEDUR[A-Z]*\b[\s\S]{0,160}?ZARZ[AĄ]DZANIA)",
    re.IGNORECASE,
)
_UPPER_WORD_RE = re.compile(r"[A-ZĄĆĘŁŃÓŚŹŻ]{3,}")


def extract_title(text: str):
    m = _TITLE_RE.search(text)
    if m:
        span = m.group(1)
        words = _UPPER_WORD_RE.findall(span)
        if words:
            return " ".join(words)
        return re.sub(r"\s+", " ", span).strip().upper()
    # fallback: pierwsza linia zawierajaca slowo PROCEDURA
    for line in text.splitlines():
        if "PROCEDUR" in line.upper():
            return re.sub(r"\s+", " ", line).strip().upper()
    return None


# --------------------------------------------------------------------------
#  WYDANIE  np. "WYDANIE: I", "WYD. II", "WYDANIE NR 3"
#  Wartosc moze byc oddzielona spacja/nowa linia (uklad dokumentu).
# --------------------------------------------------------------------------
# Rzymskie I..XIII (dluzsze warianty pierwsze, by dopasowac poprawnie).
_ROMAN = r"XIII|VIII|XII|VII|III|IX|IV|XI|VI|II|X|V|I"

_WYD_RE = re.compile(
    r"WYD(?:ANIE)?\s*\.?\s*(?:NR\s*\.?\s*)?[:;.\-]?\s*"
    r"(" + _ROMAN + r"|\d{1,3})"
    r"(?![A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż])",
    re.IGNORECASE,
)


# Token rzymski WIELKIMI literami (bez IGNORECASE, by nie zlapac np. polskiego
# spojnika "i"). Wydanie w naglowku jest zawsze pisane wielka litera.
_ROMAN_TOKEN_RE = re.compile(
    r"(?<![A-Za-zĄĆĘŁŃÓŚŹŻ0-9])(" + _ROMAN + r")"
    r"(?![A-Za-zĄĆĘŁŃÓŚŹŻ0-9])"
)
# Pojedyncza cyfra/liczba wydania (1-99) - tylko blisko etykiety.
_NUM_TOKEN_RE = re.compile(r"(?<!\d)(\d{1,2})(?!\d)")


# Znaki, ktore OCR czesto myli z cyfra rzymska "I".
_I_LOOKALIKES = set("Iil1|!jJ[]")
_ROMAN_FULL_RE = re.compile(r"^(" + _ROMAN + r")$", re.IGNORECASE)


def _clean_edition(token: str):
    """Sprowadza pojedynczy token (np. ':I.', 'l', '1)', 'II') do wartosci wydania."""
    if not token:
        return None
    # zostaw tylko znaki istotne dla wydania
    core = re.sub(r"[^A-Za-z0-9|!\[\]]", "", token)
    if not core:
        return None
    up = core.upper()
    # pelna cyfra rzymska (I, II, ..., XIII)
    if _ROMAN_FULL_RE.match(up):
        return up
    # pojedynczy znak mylony z "I"
    if len(core) == 1 and core in _I_LOOKALIKES:
        return "I"
    # liczba arabska (1-99)
    if up.isdigit() and 1 <= int(up) <= 99:
        return up
    # token zaczyna sie od cyfry rzymskiej, dalej smieci (np. "I/12") -> wez prefiks
    mpref = re.match(r"^(XIII|VIII|XII|VII|III|IX|IV|XI|VI|II|X|V|I)", up)
    if mpref:
        return mpref.group(1)
    return None


def extract_wydanie(text: str):
    """Algorytm prosty i tolerancyjny:
    znajdz slowo WYDANIE -> wez tekst po nim -> usun ': ' itp. -> pierwszy token.
    """
    labels = list(re.finditer(r"WYD(?:ANIE)?", text, re.IGNORECASE))
    if not labels:
        return None

    # 1) Pierwszy token zaraz po "WYDANIE[:][spacja]" - dokladnie tak, jak w "WYDANIE: I"
    for label in labels:
        rest = text[label.end(): label.end() + 40]
        rest = re.sub(r"^[\s:;.\-)]+", "", rest)         # usun dwukropek/spacje na poczatku
        rest = re.sub(r"^(NR|NO)\b[\s:.\-]*", "", rest, flags=re.IGNORECASE)
        first = re.split(r"\s+", rest, maxsplit=1)[0] if rest else ""
        val = _clean_edition(first)
        if val:
            return val

    # 2) Wartosc oddzielona innymi blokami: pierwsza samodzielna cyfra rzymska
    #    w oknie po etykiecie (rzymska nie myli sie z numerem strony "1 z 12").
    for label in labels:
        window = text[label.end(): label.end() + 60]
        mr = _ROMAN_TOKEN_RE.search(window)
        if mr:
            return mr.group(1).upper()
        ml = re.search(r"(?<![A-Za-z0-9])([Iil1|!jJ])(?![A-Za-z0-9])", window[:8])
        if ml:
            return "I"
        mn = _NUM_TOKEN_RE.search(window[:6])
        if mn:
            return mn.group(1)

    # 3) Cala szata naglowka (przed DATA OBOWIAZYWANIA).
    start = labels[0].end()
    header = re.split(r"DATA\s+OBOWI", text[start: start + 500], flags=re.IGNORECASE)[0]
    mr = _ROMAN_TOKEN_RE.search(header)
    if mr:
        return mr.group(1).upper()

    # 4) Wartosc wykryta PRZED podpisem (uklad pionowy).
    before = text[max(0, labels[0].start() - 40): labels[0].start()]
    mr = _ROMAN_TOKEN_RE.search(before)
    if mr:
        return mr.group(1).upper()

    return None


def _scan_edition(s: str):
    """Znajduje wartosc wydania w dowolnym kawalku tekstu (rzymska -> token -> 'I')."""
    if not s:
        return None
    mr = _ROMAN_TOKEN_RE.search(s)
    if mr:
        return mr.group(1).upper()
    s2 = re.sub(r"^[\s:;.\-)]+", "", s)
    s2 = re.sub(r"^(NR|NO)\b[\s:.\-]*", "", s2, flags=re.IGNORECASE)
    first = re.split(r"\s+", s2, maxsplit=1)[0] if s2 else ""
    v = _clean_edition(first)
    if v:
        return v
    # pojedynczy znak mylony z "I" (bez samotnej "1", by nie zlapac numeru strony)
    ml = re.search(r"(?<![A-Za-z0-9])([lIijJ|!])(?![A-Za-z0-9])", s)
    if ml:
        return "I"
    return None


def _bounds(bbox):
    xs = [p[0] for p in bbox]
    ys = [p[1] for p in bbox]
    return min(xs), min(ys), max(xs), max(ys)


def extract_wydanie_from_items(items):
    """Odczyt wydania na podstawie UKLADU blokow OCR.

    Znajduje blok ze slowem WYDANIE i czyta wartosc w tym samym wierszu (na prawo)
    - dokladnie tak, jak czyta czlowiek: "WYDANIE:" ... idziemy w prawo do konca rzedu.
    """
    if not items:
        return None

    for it in items:
        if not re.search(r"WYD(?:ANIE)?", it["text"], re.IGNORECASE):
            continue
        try:
            x0, y0, x1, y1 = _bounds(it["bbox"])
        except Exception:
            continue
        cy = (y0 + y1) / 2.0
        h = max(1.0, y1 - y0)

        # 1) wartosc w tym samym bloku, np. "WYDANIE: I"
        m = re.search(r"WYD(?:ANIE)?\s*[:;.\-]?\s*(.+)$", it["text"], re.IGNORECASE)
        if m:
            v = _scan_edition(m.group(1))
            if v:
                return v

        # 2) bloki w tym samym wierszu, na prawo od "WYDANIE" (po x rosnaco)
        row = []
        for o in items:
            if o is it or o.get("page") != it.get("page"):
                continue
            try:
                ox0, oy0, ox1, oy1 = _bounds(o["bbox"])
            except Exception:
                continue
            ocy = (oy0 + oy1) / 2.0
            same_row = abs(ocy - cy) <= max(h, oy1 - oy0) * 0.6
            if same_row and ox1 > x0:
                row.append((ox0, o["text"]))
        row.sort(key=lambda r: r[0])

        # najpierw cyfra rzymska w polaczonym wierszu (pomija numery stron)
        joined = " ".join(t for _, t in row)
        mr = _ROMAN_TOKEN_RE.search(joined)
        if mr:
            return mr.group(1).upper()
        # potem kolejne bloki od lewej do prawej
        for _, txt in row:
            v = _scan_edition(txt)
            if v:
                return v

    return None


# --------------------------------------------------------------------------
#  DATA OBOWIAZYWANIA  -> zwraca obiekt date albo None
# --------------------------------------------------------------------------
_DATE_LABEL_RE = re.compile(
    r"DATA\s+OBOWI[AĄ]ZYWANIA\s*[:\-\.]?\s*"
    r"(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4})",
    re.IGNORECASE,
)

_DATE_ANY_RE = re.compile(
    r"(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4})"
)


def _parse_date(raw: str):
    raw = raw.strip()
    fmts = ("%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y", "%d/%m/%Y",
            "%d.%m.%y", "%d-%m-%y", "%d/%m/%y")
    for fmt in fmts:
        try:
            return datetime.datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def extract_data(text: str):
    m = _DATE_LABEL_RE.search(text)
    if m:
        d = _parse_date(m.group(1))
        if d:
            return d
    idx = text.upper().find("OBOWI")
    if idx != -1:
        window = text[idx: idx + 60]
        m2 = _DATE_ANY_RE.search(window)
        if m2:
            return _parse_date(m2.group(1))
    return None


# --------------------------------------------------------------------------
def extract_all(text: str, items=None) -> dict:
    text = _normalize(text)
    d = extract_data(text)

    # Wydanie: najpierw analiza ukladu (ten sam wiersz co "WYDANIE"),
    # potem analiza samego tekstu.
    wyd = extract_wydanie_from_items(items) if items else None
    if not wyd:
        wyd = extract_wydanie(text)

    return {
        "code": extract_code(text),
        "title": extract_title(text),
        "wydanie": wyd,
        "data": d.isoformat() if d else None,
    }


if __name__ == "__main__":
    import json
    samples = [
        # idealny
        "PROCEDURA ZINTEGROWANEGO\nSYSTEMU ZARZADZANIA\nQP-09/SZBI\n"
        "WYDANIE: I\nDATA OBOWIAZYWANIA: 2024-01-15",
        # realny OCR (uklad kolumnowy, O zamiast 0, wydanie w nowej linii)
        "W\nStrona\n1 z 12\nPROCEDURA ZINTEGROWANEGO\nSzpital Wojewodzki\n"
        "SYSTEMU ZARZADZANIA\nim. sw. Lukasza\nQP-O9/SZBI\nWYDANIE:\nI",
        # wydanie odczytane jako samotne "l" (czesty blad OCR)
        "QP-09/SZBI\nWYDANIE:\nl\nDATA OBOWIAZYWANIA: 12.05.2023",
        # wydanie oddzielone numerem strony
        "QP-09/SZBI\nWYDANIE:\nStrona 1 z 12\nII",
        # brak wydania i daty
        "PROCEDURA OPERACYJNA\nSYSTEMU ZARZADZANIA\nPJ-3/SZJ\nWYDANIE:",
    ]
    for s in samples:
        print(json.dumps(extract_all(s), indent=2, ensure_ascii=False))
        print("-" * 40)
