"""Tes offline untuk decode foto (orientasi EXIF) dan pemotongan crop_box."""

import io
from types import SimpleNamespace

import numpy as np
from PIL import Image

from app.imaging import crop_region, decode_image


def _jpeg_with_orientation(width, height, orientation):
    img = Image.new("RGB", (width, height), (200, 30, 30))
    img.paste((30, 200, 30), (0, 0, width // 2, height))  # kiri hijau, kanan merah
    exif = Image.Exif()
    exif[0x0112] = orientation
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


def test_exif_rotation_applied_like_browser():
    # Orientation 6 = "putar 90° searah jarum jam saat ditampilkan" (foto HP potret)
    arr = decode_image(_jpeg_with_orientation(400, 200, 6))
    assert arr.shape == (400, 200, 3)
    # setelah diputar 90° searah jarum jam, sisi kiri (hijau) jadi bagian atas
    assert arr[10, 100, 1] > 150 and arr[390, 100, 0] > 150


def test_no_exif_unchanged():
    buf = io.BytesIO()
    Image.new("RGB", (300, 100), (10, 20, 30)).save(buf, format="PNG")
    assert decode_image(buf.getvalue()).shape == (100, 300, 3)


def test_crop_region_normalized_box():
    img = np.zeros((200, 400, 3), np.uint8)
    img[50:150, 100:300] = 255
    crop = crop_region(img, SimpleNamespace(x=0.25, y=0.25, width=0.5, height=0.5))
    assert crop.shape == (100, 200, 3) and crop.min() == 255


def test_crop_region_full_box_means_no_crop():
    img = np.zeros((100, 100, 3), np.uint8)
    assert crop_region(img, SimpleNamespace(x=0.0, y=0.0, width=1.0, height=1.0)) is None


def test_crop_region_clamped_and_never_empty():
    img = np.zeros((100, 100, 3), np.uint8)
    crop = crop_region(img, SimpleNamespace(x=0.999, y=0.999, width=0.0005, height=0.0005))
    assert crop.shape[0] >= 1 and crop.shape[1] >= 1
