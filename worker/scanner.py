"""Pobieranie obrazu bezposrednio ze skanera (Windows / WIA).

Uzywa Windows Image Acquisition (WIA) przez COM. Wymaga zainstalowanego
pakietu pywin32 oraz podlaczonego skanera. Jezeli skaner jest niedostepny,
funkcja zglasza wyjatek RuntimeError z czytelnym komunikatem.
"""
import os
import time


def acquire_from_scanner(dest_dir: str) -> str:
    """Skanuje jedna strone i zapisuje ja jako plik JPG. Zwraca sciezke."""
    try:
        import win32com.client  # type: ignore
    except ImportError as e:
        raise RuntimeError(
            "Brak biblioteki pywin32 - zainstaluj: pip install pywin32"
        ) from e

    try:
        wia = win32com.client.Dispatch("WIA.DeviceManager")
    except Exception as e:
        raise RuntimeError("Nie mozna uruchomic WIA (Windows Image Acquisition).") from e

    scanner_info = None
    for i in range(1, wia.DeviceInfos.Count + 1):
        info = wia.DeviceInfos.Item(i)
        if info.Type == 1:  # 1 = Scanner
            scanner_info = info
            break

    if scanner_info is None:
        raise RuntimeError("Nie znaleziono podlaczonego skanera.")

    device = scanner_info.Connect()
    item = device.Items.Item(1)

    # WIA format JPEG
    wia_format_jpeg = "{B96B3CAE-0728-11D3-9D7B-0000F81EF32E}"
    image = item.Transfer(wia_format_jpeg)

    os.makedirs(dest_dir, exist_ok=True)
    filename = f"scan_{int(time.time() * 1000)}.jpg"
    dest_path = os.path.join(dest_dir, filename)
    if os.path.exists(dest_path):
        os.remove(dest_path)
    image.SaveFile(dest_path)
    return dest_path
