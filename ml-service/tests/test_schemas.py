"""Tes offline (tanpa jaringan/.env) untuk kontrak request /api/diagnose."""

import pytest
from pydantic import ValidationError

from app.schemas import DiagnoseRequest

_VALID = {
    "upload_id": "00000000-0000-0000-0000-000000000001",
    "image_path": "user/zone/foto.jpg",
}


def test_crop_type_tomat_diterima():
    assert DiagnoseRequest(**_VALID, crop_type="tomat").crop_type == "tomat"


@pytest.mark.parametrize("crop", ["cabai", "chili", "padi", ""])
def test_crop_type_selain_tomat_ditolak(crop):
    # Proyek fokus ke tomat saja; FastAPI memetakan ValidationError ini ke HTTP 422.
    with pytest.raises(ValidationError):
        DiagnoseRequest(**_VALID, crop_type=crop)


def test_crop_box_opsional_dan_valid():
    assert DiagnoseRequest(**_VALID, crop_type="tomat").crop_box is None
    r = DiagnoseRequest(**_VALID, crop_type="tomat", crop_box={"x": 0.1, "y": 0.2, "width": 0.5, "height": 0.6})
    assert r.crop_box.width == 0.5


@pytest.mark.parametrize(
    "box",
    [
        {"x": -0.1, "y": 0, "width": 0.5, "height": 0.5},
        {"x": 0.6, "y": 0, "width": 0.5, "height": 0.5},  # keluar kanan
        {"x": 0, "y": 0, "width": 0, "height": 0.5},
        {"x": 0, "y": 0, "width": 1.2, "height": 0.5},
    ],
)
def test_crop_box_tidak_valid_ditolak(box):
    with pytest.raises(ValidationError):
        DiagnoseRequest(**_VALID, crop_type="tomat", crop_box=box)
