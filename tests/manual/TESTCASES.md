# Przypadki testowe dla testera manualnego

Konwencja: **GWT (Given–When–Then)**.

Aplikacja: http://localhost:8000  
Przed testami muszą działać MySQL, `php -S localhost:8000` w katalogu `web` oraz `ocr_worker.py`.

| ID | Tytuł |
|---|---|
| TC-01 | Dodanie poprawnego PDF do kolejki |
| TC-02 | Odrzucenie niedozwolonego typu pliku |
| TC-03 | Kilka plików trafia do kolejki bez czekania |
| TC-04 | Okno sprawdzenia danych po OCR |
| TC-05 | Poprawa odczytu i zapis procedury |
| TC-06 | Zapis bez kodu procedury |
| TC-07 | Blokada dwóch takich samych wydań |
| TC-08 | Nowsze obowiązujące wydanie wyłącza starsze |
| TC-09 | Wydanie z przyszłą datą dostaje status Oczekuje |
| TC-10 | Pobranie przeszukiwalnego PDF |
| TC-11 | Usunięcie zadania z kolejki |
| TC-12 | Ręczna zmiana aktywności i powrót do trybu Auto |

---

## TC-01 Dodanie poprawnego PDF do kolejki

**Priorytet:** wysoki

**Given** lista procedur jest otwarta, a worker OCR działa.  
**When** użytkownik klika **+ Dodaj nową procedurę**, wybiera **Wczytaj PDF / obraz** i wskazuje plik `.pdf` mniejszy niż 50 MB.  
**Then** pojawia się komunikat „Dodano do kolejki”, a w panelu kolejki widać plik ze statusem „W kolejce”, potem „Przetwarzanie”.

## TC-02 Odrzucenie niedozwolonego typu pliku

**Priorytet:** wysoki

**Given** okno dodawania jest dostępne.  
**When** użytkownik próbuje wgrać plik `.exe` albo `.docx`.  
**Then** plik nie pojawia się jako zadanie w kolejce, a na ekranie widać komunikat o dozwolonych typach: pdf, png, jpg, jpeg, bmp, tiff.

## TC-03 Kilka plików trafia do kolejki bez czekania

**Priorytet:** średni

**Given** worker może być zajęty poprzednim dokumentem.  
**When** użytkownik od razu wybiera dwa lub trzy pliki PDF.  
**Then** każdy plik ma osobną pozycję w kolejce. Nie trzeba czekać, aż pierwszy dokument skończy OCR.

## TC-04 Okno sprawdzenia danych po OCR

**Priorytet:** wysoki

**Given** zadanie doszło do statusu „Do sprawdzenia”.  
**When** użytkownik klika **Sprawdź dane** (albo okno otwiera się samo).  
**Then** widać pola Kod procedury, Nazwa procedury, Wydanie i Data obowiązywania, podgląd PDF oraz pełny tekst OCR. Puste pola można uzupełnić ręcznie.

## TC-05 Poprawa odczytu i zapis procedury

**Priorytet:** wysoki

**Given** okno „Sprawdź odczytane dane” jest otwarte, a kod albo wydanie jest błędne.  
**When** użytkownik poprawia pola i klika **Zapisz**.  
**Then** okno się zamyka, a w tabeli pojawia się wiersz z poprawionym kodem, nazwą, wydaniem i datą. Zadanie znika z kolejki.

## TC-06 Zapis bez kodu procedury

**Priorytet:** wysoki

**Given** okno sprawdzenia jest otwarte.  
**When** użytkownik czyści pole **Kod procedury** i klika **Zapisz**.  
**Then** rekord nie powstaje. Pod formularzem widać komunikat, że kod procedury jest wymagany.

## TC-07 Blokada dwóch takich samych wydań

**Priorytet:** wysoki

**Given** w tabeli jest już procedura `QP-09/SZBI`, wydanie `I`.  
**When** użytkownik zapisuje drugie zadanie z tym samym kodem i tym samym wydaniem.  
**Then** zapis kończy się błędem, że taka procedura już istnieje. Pierwszy wiersz zostaje bez zmian.

## TC-08 Nowsze obowiązujące wydanie wyłącza starsze

**Priorytet:** wysoki

**Given** aktywna jest `QP-09/SZBI`, wydanie `I`, z datą dzisiejszą albo wcześniejszą.  
**When** użytkownik zapisuje ten sam kod, wydanie `II`, z datą dzisiejszą albo wcześniejszą.  
**Then** wydanie `II` ma plakietkę **Aktywna**. Wydanie `I` ma plakietkę **Nieaktywna** i jest wizualnie przekreślone.

## TC-09 Wydanie z przyszłą datą dostaje status Oczekuje

**Priorytet:** wysoki

**Given** aktywna jest `QP-09/SZBI`, wydanie `I`, z datą, która już obowiązuje.  
**When** użytkownik zapisuje wydanie `II` tego samego kodu z datą późniejszą niż dzisiaj.  
**Then** wydanie `I` zostaje **Aktywna**. Wydanie `II` ma status **Oczekuje** i nie wyłącza poprzedniego.

## TC-10 Pobranie przeszukiwalnego PDF

**Priorytet:** średni

**Given** w tabeli jest zapisana procedura.  
**When** użytkownik klika **Pobierz PDF**.  
**Then** przeglądarka pobiera plik PDF. W czytniku PDF da się zaznaczyć i wyszukać tekst (nie jest to sam obraz bez warstwy tekstowej).

## TC-11 Usunięcie zadania z kolejki

**Priorytet:** średni

**Given** w kolejce jest zadanie „W kolejce”, „Do sprawdzenia” albo „Błąd”.  
**When** użytkownik klika **Anuluj** albo **Usuń** przy tym zadaniu.  
**Then** pozycja znika z kolejki i nie tworzy wiersza w tabeli procedur.

## TC-12 Ręczna zmiana aktywności i powrót do trybu Auto

**Priorytet:** średni

**Given** w tabeli są dwa wydania tego samego kodu, a wyższe jest aktywne automatycznie.  
**When** użytkownik odznacza checkbox aktywności przy aktywnym wierszu, a potem klika **Auto**.  
**Then** po odznaczeniu status zmienia się ręcznie i pojawia się przycisk **Auto**. Po **Auto** wraca automatyczny wybór: aktywne jest najwyższe wydanie, którego data już nadeszła albo którego daty nie ma.
