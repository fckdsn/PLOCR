import fitz
from PIL import Image

import ocr_core
from job_repository import clip_error_message


def test_png_path_is_treated_as_an_image():
    # Arrange
    path = r"C:\scans\page.PNG"

    # Act
    is_image = ocr_core.is_image_file(path)

    # Assert
    assert is_image is True


def test_pdf_path_is_not_treated_as_an_image():
    # Arrange
    path = r"C:\docs\procedure.pdf"

    # Act
    is_image = ocr_core.is_image_file(path)

    # Assert
    assert is_image is False


def test_text_layer_is_detected_when_the_page_has_enough_characters():
    # Arrange
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Linia testowa dokumentu procedury.\n" * 6)

    # Act
    found = ocr_core._pdf_has_text_layer(document)

    # Assert
    assert found is True
    document.close()


def test_text_layer_is_ignored_when_the_page_is_almost_empty():
    # Arrange
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Skrot")

    # Act
    found = ocr_core._pdf_has_text_layer(document)

    # Assert
    assert found is False
    document.close()


def test_preprocess_returns_a_grayscale_array():
    # Arrange
    image = Image.new("RGB", (20, 10), (8, 16, 32))

    # Act
    pixels = ocr_core._preprocess(image)

    # Assert
    assert pixels.ndim == 2
    assert pixels.shape == (10, 20)


def test_error_message_is_clipped_to_the_database_limit():
    # Arrange
    message = "E" * 2500

    # Act
    clipped = clip_error_message(message)

    # Assert
    assert len(clipped) == 2000
    assert clipped == "E" * 2000
