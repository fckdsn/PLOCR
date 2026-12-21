from extractor import (
    extract_all,
    extract_code,
    extract_edition,
    extract_edition_from_items,
    extract_effective_date,
    extract_title,
)


def test_code_replaces_ocr_letter_o_with_zero():
    # Arrange
    text = "Naglowek QP-O9/SZBI koniec"

    # Act
    code = extract_code(text)

    # Assert
    assert code == "QP-09/SZBI"


def test_code_returns_none_when_pattern_is_missing():
    # Arrange
    text = "To jest zwykly akapit bez kodu procedury."

    # Act
    code = extract_code(text)

    # Assert
    assert code is None


def test_code_uppercases_letters():
    # Arrange
    text = "kod qp-09/szbi w tresci"

    # Act
    code = extract_code(text)

    # Assert
    assert code == "QP-09/SZBI"


def test_extract_all_normalizes_unicode_dash_inside_code():
    # Arrange
    text = "QP\u201309/SZBI"

    # Act
    result = extract_all(text)

    # Assert
    assert result["code"] == "QP-09/SZBI"


def test_title_keeps_uppercase_words_from_column_layout():
    # Arrange
    text = "PROCEDURA ZINTEGROWANEGO\nSzpital Wojewodzki\nSYSTEMU ZARZADZANIA"

    # Act
    title = extract_title(text)

    # Assert
    assert title == "PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA"


def test_title_returns_none_when_keyword_is_missing():
    # Arrange
    text = "Umowa najmu lokalu nr 12"

    # Act
    title = extract_title(text)

    # Assert
    assert title is None


def test_edition_reads_roman_value_after_the_label():
    # Arrange
    text = "QP-09/SZBI\nWYDANIE: II\nDATA OBOWIAZYWANIA: 2024-01-15"

    # Act
    edition = extract_edition(text)

    # Assert
    assert edition == "II"


def test_edition_reads_value_placed_on_the_next_line():
    # Arrange
    text = "QP-09/SZBI\nWYDANIE:\nI\nDATA OBOWIAZYWANIA: 2024-01-15"

    # Act
    edition = extract_edition(text)

    # Assert
    assert edition == "I"


def test_edition_treats_single_ocr_letter_l_as_first_edition():
    # Arrange
    text = "QP-09/SZBI\nWYDANIE:\nl"

    # Act
    edition = extract_edition(text)

    # Assert
    assert edition == "I"


def test_edition_skips_page_number_and_reads_the_roman_value():
    # Arrange
    text = "QP-09/SZBI\nWYDANIE:\nStrona 1 z 12\nII"

    # Act
    edition = extract_edition(text)

    # Assert
    assert edition == "II"


def test_edition_returns_none_when_the_label_is_missing():
    # Arrange
    text = "QP-09/SZBI\nPROCEDURA SYSTEMU ZARZADZANIA"

    # Act
    edition = extract_edition(text)

    # Assert
    assert edition is None


def test_edition_from_layout_reads_the_value_on_the_same_row():
    # Arrange
    items = [
        {
            "page": 1,
            "text": "WYDANIE:",
            "bbox": [[10, 10], [80, 10], [80, 30], [10, 30]],
        },
        {
            "page": 1,
            "text": "III",
            "bbox": [[100, 12], [140, 12], [140, 28], [100, 28]],
        },
        {
            "page": 1,
            "text": "1 z 12",
            "bbox": [[200, 12], [260, 12], [260, 28], [200, 28]],
        },
    ]

    # Act
    edition = extract_edition_from_items(items)

    # Assert
    assert edition == "III"


def test_effective_date_reads_iso_date_after_the_label():
    # Arrange
    text = "DATA OBOWIAZYWANIA: 2024-01-15"

    # Act
    effective_date = extract_effective_date(text)

    # Assert
    assert effective_date.isoformat() == "2024-01-15"


def test_effective_date_reads_dotted_day_month_year():
    # Arrange
    text = "DATA OBOWIAZYWANIA 12.05.2023"

    # Act
    effective_date = extract_effective_date(text)

    # Assert
    assert effective_date.isoformat() == "2023-05-12"


def test_effective_date_returns_none_when_no_date_is_present():
    # Arrange
    text = "QP-09/SZBI WYDANIE: I"

    # Act
    effective_date = extract_effective_date(text)

    # Assert
    assert effective_date is None


def test_extract_all_returns_combined_metadata():
    # Arrange
    text = (
        "PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA\n"
        "QP-09/SZBI\n"
        "WYDANIE: II\n"
        "DATA OBOWIAZYWANIA: 2024-01-15"
    )

    # Act
    result = extract_all(text)

    # Assert
    assert result == {
        "code": "QP-09/SZBI",
        "title": "PROCEDURA ZINTEGROWANEGO SYSTEMU ZARZADZANIA",
        "edition": "II",
        "effective_date": "2024-01-15",
    }
