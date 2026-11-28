"""Penyaring daun tomat: menolak foto yang bukan daun tomat SEBELUM diagnosis.

Model diagnosis (10 kelas) selalu menjawab salah satu penyakit tomat, bahkan untuk daun cabai
atau foto tembok (mis. daun cabai pernah didiagnosis "Sehat 99%"). Penyaring ini adalah model
biner terpisah yang mengeluarkan peluang "daun tomat" (p_tomat, 0-1). Model, ambang, dan
aturannya dibaca dari models/gate_config.json (v9.1: satu MobileNetV2; v9.2: bisa dua model
yang dirata-ratakan = ensemble, kunci "models").

Keputusan tiga tingkat (sejak v9.2; prioritas user: daun tomat asli tidak boleh ditolak):
- p_tomat >= threshold                  -> diterima
- threshold_ragu <= p_tomat < threshold -> diterima + peringatan "kurang jelas sebagai daun tomat"
- p_tomat < threshold_ragu              -> ditolak (400), tidak disimpan
Konfigurasi tanpa "threshold_ragu" (v9.1) = tanpa zona ragu.

Potongan pengguna (sejak v9.2): bila web/app mengirim crop_box, p_tomat = rata-rata foto utuh dan
potongan. Pada 656 foto daun tomat lapangan (Mendeley), potongan saja ditolak 28%, foto utuh 19%,
rata-rata keduanya 18%; diagnosis potongan sama dengan foto utuh 59% -> 74% bila dirata-rata.

Multi-crop otomatis (OPSIONAL, bawaan mati, hanya tanpa crop_box): foto utuh + 6 potongan persegi
(app/ml/crops.py), diterima bila potongan TERBAIK >= ambang multi-crop. Pada data uji v9.1 tidak
lebih baik dari foto utuh (potongan foto cabai ikut lolos).

Env: GATE_THRESHOLD / GATE_THRESHOLD_RAGU menimpa ambang; GATE_MULTICROP=1 menyalakan multi-crop.
"""

import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image

from app.config import settings
from app.ml.crops import make_crops
from app.ml.model_loader import gate_model_keys, model_registry


@lru_cache
def gate_config() -> dict:
    path = Path(settings.model_dir) / "gate_config.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def multicrop_enabled() -> bool:
    """Bawaan MATI (gate_config.json "multicrop_default": false): pada data uji v9.1, multi-crop
    tidak lebih baik dari foto utuh (potongan foto cabai ikut lolos)."""
    cfg = gate_config()
    if "threshold_multicrop" not in cfg:
        return False
    env = os.getenv("GATE_MULTICROP", "").strip().lower()
    if env:
        return env in ("1", "true", "yes", "ya")
    return bool(cfg.get("multicrop_default", False))


def gate_threshold() -> float:
    override = os.getenv("GATE_THRESHOLD")
    if override:
        return float(override)
    cfg = gate_config()
    return float(cfg["threshold_multicrop"] if multicrop_enabled() else cfg["threshold"])


def gate_threshold_ragu() -> float:
    """Ambang tolak (batas bawah zona ragu). Tidak pernah di atas ambang utama."""
    override = os.getenv("GATE_THRESHOLD_RAGU")
    value = float(override) if override else float(gate_config().get("threshold_ragu", gate_threshold()))
    return min(value, gate_threshold())


@dataclass(frozen=True, eq=False)
class GateResult:
    p_tomat: float  # skor yang dipakai memutuskan (rata-rata utuh+potongan, atau potongan terbaik di multi-crop)
    threshold: float
    accepted_crops: tuple = field(default=())  # foto/potongan (RGB uint8) yang dipakai diagnosis
    multicrop: bool = False
    threshold_ragu: Optional[float] = None  # None = tanpa zona ragu (sama dengan threshold)
    p_full: Optional[float] = None
    p_crop: Optional[float] = None

    @property
    def reject_below(self) -> float:
        return self.threshold if self.threshold_ragu is None else min(self.threshold_ragu, self.threshold)

    @property
    def is_tomato(self) -> bool:
        """Diterima (termasuk zona ragu)."""
        return self.p_tomat >= self.reject_below

    @property
    def is_doubtful(self) -> bool:
        """Diterima tetapi kurang jelas sebagai daun tomat -> peringatan di hasil."""
        return self.is_tomato and self.p_tomat < self.threshold

    def reject_detail(self) -> str:
        return (
            "Foto ini tidak dikenali sebagai daun tomat "
            f"(kemiripan dengan daun tomat {self.p_tomat * 100:.0f}%). AgriVision hanya dapat "
            "mendiagnosis daun tomat. Pastikan yang difoto daun tomat, ambil dari dekat, lalu coba lagi."
        )


def _p_tomat(image_rgb_uint8: np.ndarray) -> float:
    """p_tomat satu gambar; rata-rata semua model penyaring yang dimuat (ensemble v9.2)."""
    width, height = gate_config()["img_size"]
    resized = Image.fromarray(np.ascontiguousarray(image_rgb_uint8)).resize((width, height), Image.BILINEAR)
    # Input mentah 0-255 float32: preprocessing sudah ada di dalam graf model -- JANGAN dibagi 255.
    batched = np.expand_dims(np.asarray(resized, dtype=np.float32), axis=0)
    keys = gate_model_keys(len(gate_config().get("models") or [None]))
    return float(np.mean([float(np.ravel(model_registry.predict(k, batched))[0]) for k in keys]))


def check_tomato(image_rgb_uint8: np.ndarray, crop_rgb_uint8: Optional[np.ndarray] = None) -> GateResult:
    """Jalankan penyaring pada foto (RGB uint8, ukuran bebas) dan, bila ada, potongan pengguna."""
    threshold = gate_threshold()
    ragu = gate_threshold_ragu()
    if crop_rgb_uint8 is not None:
        p_full = _p_tomat(image_rgb_uint8)
        p_crop = _p_tomat(crop_rgb_uint8)
        # Diagnosis juga merata-ratakan foto utuh dan potongan (inference.classify(crops=...)).
        return GateResult(p_tomat=(p_full + p_crop) / 2, threshold=threshold,
                          accepted_crops=(image_rgb_uint8, crop_rgb_uint8), threshold_ragu=ragu,
                          p_full=p_full, p_crop=p_crop)
    multicrop = multicrop_enabled()
    candidates = make_crops(image_rgb_uint8) if multicrop else [image_rgb_uint8]
    scores = [_p_tomat(c) for c in candidates]
    accepted = tuple(c for c, p in zip(candidates, scores) if p >= threshold)
    # p_tomat TIDAK dibulatkan: keputusan is_tomato harus konsisten dengan accepted_crops.
    return GateResult(p_tomat=max(scores), threshold=threshold, accepted_crops=accepted, multicrop=multicrop,
                      threshold_ragu=ragu, p_full=scores[0])
