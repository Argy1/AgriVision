"""Tes offline (tanpa jaringan/.env) untuk analisis CV dan kelayakan foto, memakai gambar sintetis."""

import cv2
import numpy as np
import pytest

from app.cv.analyzer import analyze_image
from app.cv.photo_quality import assess_photo


def _closeup_leaf(spots: bool = True) -> np.ndarray:
    """Daun hijau elips di latar abu-abu polos; opsional 2 bercak cokelat."""
    img = np.full((400, 400, 3), 200, np.uint8)
    cv2.ellipse(img, (200, 200), (150, 110), 20, 0, 360, (40, 150, 40), -1)
    if spots:
        cv2.circle(img, (170, 190), 25, (130, 80, 30), -1)
        cv2.circle(img, (240, 220), 20, (130, 80, 30), -1)
    return img


def _quality(image: np.ndarray, confidence: float = 0.9):
    result = analyze_image(image)
    masks = result["masks"]
    return result, assess_photo(
        masks["green"], masks["lesion"], masks["nonleaf"], result["scene_fraction"], confidence
    )


def test_closeup_leaf_has_no_issues_and_spots_are_measured():
    result, quality = _quality(_closeup_leaf())
    assert quality.issues == []
    assert not quality.rejected
    # dua bercak (~1963 + ~1257 px) dari luas daun (~51.8k px) = sekitar 6%
    assert 3.0 < result["affected_area_pct"] < 10.0
    assert result["severity"] == "ringan"


def test_healthy_closeup_leaf_has_near_zero_affected_area():
    result, _ = _quality(_closeup_leaf(spots=False))
    assert result["affected_area_pct"] < 1.0


def test_health_score_orders_green_above_spotted_above_brown():
    # Skor kesehatan (VARI terkalibrasi): daun hijau > daun berbercak > daun hampir cokelat.
    # Warna daun mendekati foto asli (VARI ±0,16), bukan hijau murni yang selalu mentok di 100.
    def leaf(spot_radius):
        img = np.full((400, 400, 3), 200, np.uint8)
        cv2.ellipse(img, (200, 200), (150, 110), 20, 0, 360, (95, 120, 60), -1)
        if spot_radius:
            cv2.circle(img, (200, 200), spot_radius, (130, 85, 35), -1)
        return _quality(img)[0]["vegetation_index"]["health_score"]

    green, spotted, brown = leaf(0), leaf(45), leaf(100)
    assert green > spotted > brown
    assert green >= 75


def _leaf_with_edge_necrosis_in_foliage() -> np.ndarray:
    """Daun utama di tengah dengan nekrosis besar yang terbuka ke tepi daun, dikelilingi
    dedaunan lain (latar hijau gelap bertekstur) -- kasus foto kebun 2026-11-28."""
    rng = np.random.default_rng(0)
    img = np.zeros((480, 480, 3), np.uint8)
    img[:] = (30, 70, 25)
    for _ in range(60):  # daun-daun latar
        c = (int(rng.integers(0, 480)), int(rng.integers(0, 480)))
        cv2.ellipse(img, c, (int(rng.integers(30, 70)), int(rng.integers(15, 35))), int(rng.integers(0, 180)), 0, 360,
                    (int(rng.integers(25, 50)), int(rng.integers(80, 120)), int(rng.integers(20, 40))), -1)
    leaf = np.zeros((480, 480), np.uint8)
    cv2.ellipse(leaf, (240, 240), (110, 170), 0, 0, 360, 1, -1)
    img[leaf > 0] = (110, 170, 80)
    # nekrosis cokelat menempel tepi bawah daun (sekitar sepertiga daun)
    necro = np.zeros_like(leaf)
    cv2.ellipse(necro, (240, 360), (95, 90), 0, 0, 360, 1, -1)
    img[(necro > 0) & (leaf > 0)] = (115, 90, 55)
    return img


def test_main_leaf_isolated_from_foliage_and_edge_necrosis_counted():
    img = _leaf_with_edge_necrosis_in_foliage()
    result, _ = _quality(img)
    assert result["masks"]["main_leaf"] is not None
    # Luas nekrosis ±25-30% daun utama; dulu terhitung jauh lebih kecil karena penyebutnya
    # seluruh dedaunan di foto dan nekrosis tepi dianggap "non-daun".
    assert 18.0 < result["affected_area_pct"] < 40.0
    assert result["severity"] == "sedang"
    assert result["masks"]["nonleaf"].mean() < 0.02


def test_finger_enclosed_by_leaf_is_not_counted_as_lesion():
    # Jari terjepit di antara anak daun (foto kebun 2026-11-28): dikelilingi daun, jadi lolos
    # dari aturan "di luar wilayah daun"; harus dikenali dari warnanya (kulit lebih kemerahan).
    img = _closeup_leaf(spots=False)
    cv2.rectangle(img, (185, 150), (215, 250), (215, 165, 140), -1)
    result, _ = _quality(img)
    assert result["affected_area_pct"] < 1.0


def test_hand_next_to_leaf_is_not_counted_as_lesion():
    img = _closeup_leaf(spots=False)
    # "tangan": blok kulit besar menempel tepi bawah, di luar daun
    cv2.rectangle(img, (0, 330), (400, 400), (190, 140, 110), -1)
    result, _ = _quality(img)
    assert result["affected_area_pct"] < 2.0


def test_no_leaf_is_rejected():
    _, quality = _quality(np.full((300, 300, 3), 128, np.uint8))
    assert quality.rejected


def test_foliage_filled_frame_gets_busy_scene_warning():
    rng = np.random.default_rng(0)
    img = np.zeros((400, 400, 3), np.uint8)
    img[..., 1] = rng.integers(110, 190, (400, 400))  # hijau bertekstur memenuhi frame
    img[..., 0] = rng.integers(20, 60, (400, 400))
    img[..., 2] = rng.integers(20, 60, (400, 400))
    _, quality = _quality(img)
    assert any("dedaunan" in issue for issue in quality.issues)
    assert quality.warning_text() is not None


def test_busy_scene_wording_depends_on_main_leaf():
    masks = np.zeros((10, 10), bool)
    found = assess_photo(masks, masks, masks, 0.9, 0.9, main_leaf_found=True)
    not_found = assess_photo(masks, masks, masks, 0.9, 0.9, main_leaf_found=False)
    assert any("daun di tengah foto" in i for i in found.issues)
    assert not any("kurang andal" in i for i in found.issues)
    assert any("kurang andal" in i for i in not_found.issues)


def test_low_confidence_is_flagged():
    _, quality = _quality(_closeup_leaf(), confidence=0.4)
    assert any("ragu" in issue for issue in quality.issues)


def test_confidence_below_reject_threshold_is_rejected():
    _, quality = _quality(_closeup_leaf(), confidence=0.25)
    assert quality.rejected
    assert quality.reject_reason == "low_confidence"
    # Pesan soal penyakit, bukan soal "daun tomat" (itu tugas penyaring app/ml/gate.py).
    assert "belum cukup yakin menentukan penyakit" in quality.reject_detail()
    assert "daun tomat" not in quality.reject_detail()


@pytest.mark.parametrize("confidence", [0.35, 0.45, 0.55])
def test_confidence_between_reject_and_low_is_warned_not_rejected(confidence):
    # Sejak penyaring daun tomat ada, keyakinan 30-60% tetap didiagnosis + peringatan "ragu".
    _, quality = _quality(_closeup_leaf(), confidence=confidence)
    assert not quality.rejected
    assert any("ragu" in issue for issue in quality.issues)


def test_no_leaf_reason_and_message():
    _, quality = _quality(np.full((300, 300, 3), 128, np.uint8), confidence=0.95)
    assert quality.reject_reason == "no_leaf"
    assert "tidak memuat daun" in quality.reject_detail()


def test_small_crop_gets_warning():
    masks = np.zeros((10, 10), bool)
    q = assess_photo(masks, masks, masks, 0.5, 0.9, analyzed_size=(150, 180), cropped=True)
    assert any("terlalu kecil setelah dipotong" in i and "180×150" in i for i in q.issues)
    big = assess_photo(masks, masks, masks, 0.5, 0.9, analyzed_size=(600, 800), cropped=True)
    assert not any("terlalu kecil" in i for i in big.issues)


def test_gate_doubt_gets_warning_but_not_rejected():
    masks = np.zeros((10, 10), bool)
    q = assess_photo(masks, masks, masks, 0.5, 0.9, gate_doubt_p=0.31)
    assert not q.rejected
    assert any("kurang jelas dikenali sebagai daun tomat" in i and "31%" in i for i in q.issues)
