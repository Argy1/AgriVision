import io
from typing import Optional

import numpy as np
from PIL import Image, ImageOps


def decode_image(image_bytes: bytes) -> np.ndarray:
    """Decode bytes foto jadi array RGB uint8 (H, W, 3) pada resolusi asli.

    Orientasi EXIF diterapkan (foto HP sering disimpan miring dengan tag "putar 90°"), supaya
    piksel yang dinilai model sama dengan yang dilihat pengguna di layar -- dan supaya koordinat
    kotak potong (crop_box) dari web/app jatuh di tempat yang benar.

    Dipakai sebagai satu-satunya titik decode per request -- hasilnya dipakai bersama oleh
    modul diagnosis (di-resize lagi sesuai input model) dan modul monitoring/affected-area
    (dihitung pada resolusi asli untuk akurasi yang lebih baik).
    """
    image = Image.open(io.BytesIO(image_bytes))
    image = ImageOps.exif_transpose(image) or image
    return np.asarray(image.convert("RGB"), dtype=np.uint8)


def crop_region(image: np.ndarray, box) -> Optional[np.ndarray]:
    """Potong foto dengan kotak ternormalisasi (x, y, width, height dalam 0-1 terhadap foto
    yang sudah diputar sesuai EXIF). Mengembalikan None bila kotak (hampir) seluruh foto."""
    height, width = image.shape[:2]
    x0 = int(round(box.x * width))
    y0 = int(round(box.y * height))
    x1 = int(round(min(1.0, box.x + box.width) * width))
    y1 = int(round(min(1.0, box.y + box.height) * height))
    x0, y0 = min(max(x0, 0), width - 1), min(max(y0, 0), height - 1)
    x1, y1 = max(x1, x0 + 1), max(y1, y0 + 1)
    if x0 == 0 and y0 == 0 and x1 >= width and y1 >= height:
        return None
    return np.ascontiguousarray(image[y0:y1, x0:x1])
