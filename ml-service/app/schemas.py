from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CropBox(BaseModel):
    """Kotak potong pilihan pengguna, TERNORMALISASI 0-1 terhadap foto asli di Storage (setelah
    orientasi EXIF diterapkan): x, y = pojok kiri atas; width, height = ukuran."""

    x: float = Field(ge=0.0, lt=1.0)
    y: float = Field(ge=0.0, lt=1.0)
    width: float = Field(gt=0.0, le=1.0)
    height: float = Field(gt=0.0, le=1.0)

    @model_validator(mode="after")
    def _inside_photo(self):
        if self.x + self.width > 1.001 or self.y + self.height > 1.001:
            raise ValueError("crop_box keluar dari batas foto")
        return self


class DiagnoseRequest(BaseModel):
    upload_id: UUID
    image_path: str
    # Proyek fokus ke tomat saja. Field tetap ada demi kompatibilitas kontrak API
    # dengan web & app (keduanya selalu mengirim "tomat").
    crop_type: Literal["tomat"]
    # Opsional (sejak penyaring v9.2): foto di image_path adalah foto ASLI dan ini bagian yang
    # dipilih pengguna. Penyaring & diagnosis menilai rata-rata foto utuh + potongan; luas
    # terdampak & skor kesehatan dihitung pada potongan. Tanpa crop_box = foto utuh (perilaku lama).
    crop_box: Optional[CropBox] = None


class DiagnosisResult(BaseModel):
    id: UUID
    disease_label: str
    disease_name: str
    confidence: float
    severity: Literal["ringan", "sedang", "parah"]
    affected_area_pct: float


class VegetationIndexResult(BaseModel):
    exg_score: float
    vari_score: float
    health_score: float


class RecommendationResult(BaseModel):
    recommendation_text: str
    dosage: Optional[str] = None
    application_schedule: Optional[str] = None
    warning_note: Optional[str] = None


class DiagnoseResponse(BaseModel):
    diagnosis: DiagnosisResult
    vegetation_index: VegetationIndexResult
    recommendation: RecommendationResult


class HealthResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    status: str
    model_loaded: bool
    model_version: str
