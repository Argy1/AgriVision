"""Pisahkan DAUN UTAMA (yang difoto) dari dedaunan lain di latar, memakai GrabCut.

Masalah yang diatasi (ditemukan 2026-11-28 pada foto kebun asli, daun early blight dengan
latar dedaunan): tanpa langkah ini, penyebut luas terdampak dan skor kesehatan adalah SEMUA
piksel hijau di foto (termasuk daun-daun lain di latar), dan bercak nekrotik yang terbuka ke
tepi daun terbuang sebagai "non-daun". Akibatnya luas terdampak 7% (aslinya ±34%, "ringan"
padahal "sedang") dan skor kesehatan 100 untuk daun yang jelas sakit.

Cara kerja: GrabCut (Rother dkk. 2004) diinisialisasi dari mask, bukan dari kotak:
- kemungkinan latar depan = piksel berwarna daun/bercak di elips tengah foto (pengguna
  diminta memotret satu daun di tengah, dan sejak fitur potong foto daun ada di tengah);
- pasti latar depan = piksel berwarna daun/bercak di inti tengah foto;
- pasti latar = strip tepi foto yang BUKAN berwarna daun (daun yang memenuhi bingkai tetap
  boleh menyentuh tepi);
lalu diambil komponen terhubung yang memuat titik tengah (atau yang terbesar).

Dijalankan pada versi kecil foto (sisi terpanjang _WORK_SIDE px) supaya cepat (< ±0,3 dtk),
lalu mask diperbesar lagi. Bila gagal/tidak meyakinkan, mengembalikan None dan pemanggil
memakai perilaku lama (semua dedaunan). Heuristik ini belum divalidasi terhadap anotasi
pakar; lihat docs/08 untuk hasil pengujiannya.
"""

from typing import Optional

import cv2
import numpy as np

_WORK_SIDE = 320
_ITERATIONS = 4
_SEED_ELLIPSE = 0.36  # setengah sumbu elips "kemungkinan daun", relatif terhadap sisi foto
_CORE_ELLIPSE = 0.12  # setengah sumbu inti "pasti daun"
_BORDER_FRACTION = 0.02
_MIN_SEED_PIXELS = 50  # di bawah ini (pada ukuran kerja) tidak ada daun di tengah -> menyerah
_MIN_MAIN_FRACTION = 0.02  # daun utama < 2% foto dianggap gagal


def _ellipse(height: int, width: int, fraction: float) -> np.ndarray:
    yy, xx = np.mgrid[:height, :width]
    return ((yy - height / 2) / (height * fraction)) ** 2 + ((xx - width / 2) / (width * fraction)) ** 2 <= 1


def main_leaf_mask(image_rgb_uint8: np.ndarray, leaf_colored: np.ndarray) -> Optional[np.ndarray]:
    """Mask boolean daun utama seukuran foto, atau None bila tidak bisa ditentukan.

    leaf_colored: piksel berwarna daun ATAU bercak (hijau | lesi, tanpa buah) seukuran foto.
    """
    height, width = leaf_colored.shape
    scale = min(1.0, _WORK_SIDE / max(height, width))
    small_h, small_w = max(8, int(round(height * scale))), max(8, int(round(width * scale)))
    small = cv2.resize(image_rgb_uint8, (small_w, small_h), interpolation=cv2.INTER_AREA)
    cand = cv2.resize(leaf_colored.astype(np.uint8), (small_w, small_h), interpolation=cv2.INTER_NEAREST) > 0

    seed = cand & _ellipse(small_h, small_w, _SEED_ELLIPSE)
    core = cand & _ellipse(small_h, small_w, _CORE_ELLIPSE)
    if seed.sum() < _MIN_SEED_PIXELS:
        return None

    mask = np.full((small_h, small_w), cv2.GC_PR_BGD, np.uint8)
    mask[seed] = cv2.GC_PR_FGD
    mask[core] = cv2.GC_FGD
    b = max(1, int(round(_BORDER_FRACTION * min(small_h, small_w))))
    border = np.zeros_like(cand)
    border[:b, :] = border[-b:, :] = True
    border[:, :b] = border[:, -b:] = True
    mask[border & ~cand] = cv2.GC_BGD

    try:
        bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
        cv2.grabCut(cv2.cvtColor(small, cv2.COLOR_RGB2BGR), mask, None, bgd, fgd, _ITERATIONS, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        return None

    fg = ((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD)).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    if count <= 1:
        return None
    chosen = labels[small_h // 2, small_w // 2]
    if chosen == 0:
        # Titik tengah jatuh di lubang/celah: pilih komponen yang paling banyak memuat inti,
        # lalu yang terbesar.
        overlap = np.bincount(labels[core], minlength=count)
        overlap[0] = 0
        chosen = int(overlap.argmax()) if overlap.max() > 0 else 1 + int(stats[1:, cv2.CC_STAT_AREA].argmax())
    main = (labels == chosen).astype(np.uint8)
    # Haluskan tepi & isi lubang kecil (urat/bercak gelap yang lolos) sebelum diperbesar.
    main = cv2.morphologyEx(main, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    full = cv2.resize(main, (width, height), interpolation=cv2.INTER_LINEAR) > 0
    if full.mean() < _MIN_MAIN_FRACTION:
        return None
    return full
