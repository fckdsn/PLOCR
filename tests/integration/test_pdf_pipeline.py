"""Digital PDF -> production PDF reader -> metadata extractor -> output PDF."""
import fitz

from extractor import extract_all
from ocr_core import process_to_searchable_pdf
from pdf_factory import write_text_pdf


HEADER = "\n".join([
    "PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA",
    "QP-09/SZBI",
    "WYDANIE: II",
    "DATA OBOWIAZYWANIA: 2024-01-15",
    "Szpital Wojewodzki im. sw. Lukasza. Dokument testowy procedury szpitalnej.",
])


def _process(tmp_path, pages):
    source = tmp_path / "source.pdf"
    output = tmp_path / "searchable.pdf"
    write_text_pdf(source, pages)
    full_text, items = process_to_searchable_pdf(str(source), str(output))
    return full_text, items, output


def test_digital_pdf_pipeline_extracts_procedure_code(tmp_path):
    # Arrange
    full_text, items, _output = _process(tmp_path, [HEADER])

    # Act
    metadata = extract_all(full_text, items)

    # Assert
    assert metadata["code"] == "QP-09/SZBI"


def test_digital_pdf_pipeline_extracts_edition(tmp_path):
    # Arrange
    full_text, items, _output = _process(tmp_path, [HEADER])

    # Act
    metadata = extract_all(full_text, items)

    # Assert
    assert metadata["edition"] == "II"


def test_digital_pdf_pipeline_extracts_effective_date(tmp_path):
    # Arrange
    full_text, items, _output = _process(tmp_path, [HEADER])

    # Act
    metadata = extract_all(full_text, items)

    # Assert
    assert metadata["effective_date"] == "2024-01-15"


def test_digital_pdf_pipeline_keeps_a_text_layer(tmp_path):
    # Arrange
    _full_text, _items, output = _process(tmp_path, [HEADER])

    # Act
    document = fitz.open(output)
    extracted = document[0].get_text()
    document.close()

    # Assert
    assert "QP-09/SZBI" in extracted
    assert output.stat().st_size > 0


def test_digital_pdf_without_edition_label_leaves_edition_empty(tmp_path):
    # Arrange
    pages = [
        "PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA\n"
        "PJ-3/SZJ\n"
        "Szpital Wojewodzki im. sw. Lukasza. Dokument bez numeru wydania procedury."
    ]
    full_text, items, _output = _process(tmp_path, pages)

    # Act
    metadata = extract_all(full_text, items)

    # Assert
    assert metadata["code"] == "PJ-3/SZJ"
    assert metadata["edition"] is None


def test_multipage_pdf_joins_text_from_every_page(tmp_path):
    # Arrange
    pages = [
        "Strona pierwsza dokumentu testowego " + ("x" * 80),
        "\n".join([
            "PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA",
            "IO-12/BHP",
            "WYDANIE: IV",
            "DATA OBOWIAZYWANIA: 12.05.2023",
        ]),
    ]
    full_text, items, _output = _process(tmp_path, pages)

    # Act
    metadata = extract_all(full_text, items)

    # Assert
    assert "Strona pierwsza" in full_text
    assert metadata["code"] == "IO-12/BHP"
    assert metadata["edition"] == "IV"
    assert metadata["effective_date"] == "2023-05-12"


def test_pdf_layout_selects_edition_from_the_label_row(tmp_path):
    # Arrange
    source = tmp_path / "columns.pdf"
    output = tmp_path / "searchable.pdf"
    with fitz.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), "PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA QP-09/SZBI")
        page.insert_text((72, 120), "WYDANIE:")
        # Insertion order puts a different Roman number before the true edition.
        page.insert_text((72, 650), "VIII")
        page.insert_text((240, 120), "III")
        page.insert_text((72, 180), "Szpital Wojewodzki. Dokument testowy z ukladem kolumnowym.")
        document.save(source)

    # Act
    full_text, items = process_to_searchable_pdf(str(source), str(output))
    metadata = extract_all(full_text, items)

    # Assert
    assert full_text.splitlines().index("VIII") < full_text.splitlines().index("III")
    assert metadata["edition"] == "III"
    assert metadata["code"] == "QP-09/SZBI"


def test_pdf_pipeline_extracts_title_across_separate_lines(tmp_path):
    # Arrange
    source = tmp_path / "title.pdf"
    output = tmp_path / "searchable.pdf"
    write_text_pdf(source, [
        "PROCEDURA ZINTEGROWANEGO\nSzpital Wojewodzki\nSYSTEMU ZARZADZANIA\n"
        "QP-09/SZBI\nDokument testowy zawierajacy tytul rozbity na kilka wierszy."
    ])

    # Act
    full_text, items = process_to_searchable_pdf(str(source), str(output))
    metadata = extract_all(full_text, items)

    # Assert
    assert metadata["title"] == "PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA"


def test_pdf_pipeline_leaves_an_impossible_effective_date_empty(tmp_path):
    # Arrange
    source = tmp_path / "invalid-date.pdf"
    output = tmp_path / "searchable.pdf"
    write_text_pdf(source, [HEADER.replace("2024-01-15", "2024-02-31")])

    # Act
    full_text, items = process_to_searchable_pdf(str(source), str(output))
    metadata = extract_all(full_text, items)

    # Assert
    assert metadata["effective_date"] is None
    assert metadata["code"] == "QP-09/SZBI"
    assert metadata["edition"] == "II"


def test_pdf_pipeline_preserves_pages_rotation_and_original_file(tmp_path):
    # Arrange
    source = tmp_path / "original.pdf"
    output = tmp_path / "searchable.pdf"
    with fitz.open() as document:
        first = document.new_page(width=400, height=600)
        first.insert_text((40, 40), HEADER, fontsize=8)
        second = document.new_page(width=600, height=400)
        second.insert_text((40, 40), "Druga strona dokumentu")
        second.set_rotation(90)
        document.save(source)
    original_bytes = source.read_bytes()

    # Act
    process_to_searchable_pdf(str(source), str(output))

    # Assert
    assert source.read_bytes() == original_bytes
    with fitz.open(source) as original, fitz.open(output) as result:
        assert len(result) == len(original) == 2
        for before, after in zip(original, result):
            assert after.rect == before.rect
            assert after.rotation == before.rotation
            assert after.get_text() == before.get_text()
