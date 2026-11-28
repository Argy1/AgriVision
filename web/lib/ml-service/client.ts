import type { Enums } from "@/types/database.types";

export interface DiagnoseResponse {
  diagnosis: {
    id: string;
    disease_label: string;
    disease_name: string;
    confidence: number;
    severity: Enums<"severity_level">;
    affected_area_pct: number;
  };
  vegetation_index: {
    exg_score: number;
    vari_score: number;
    health_score: number;
  };
  recommendation: {
    recommendation_text: string;
    dosage: string | null;
    application_schedule: string | null;
    warning_note: string | null;
  };
}

/** Kotak potong ternormalisasi 0-1 terhadap foto asli (setelah orientasi EXIF), lihat docs/04. */
export interface CropBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export class MlServiceError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/** Panggil POST /api/diagnose di ml-service (FastAPI, Railway) -- lihat docs/04-api-contract.md.
 * accessToken HARUS access_token user asli (bukan service role key -- itu tidak pernah
 * ada di web). */
export async function diagnose(params: {
  uploadId: string;
  imagePath: string;
  cropType: Enums<"crop_type">;
  accessToken: string;
  /** Bagian foto yang dipilih pengguna; null = foto utuh. */
  cropBox?: CropBox | null;
}): Promise<DiagnoseResponse> {
  let response: Response;
  try {
    response = await fetch(`${process.env.NEXT_PUBLIC_ML_API_URL}/api/diagnose`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${params.accessToken}`,
      },
      body: JSON.stringify({
        upload_id: params.uploadId,
        image_path: params.imagePath,
        crop_type: params.cropType,
        ...(params.cropBox ? { crop_box: params.cropBox } : {}),
      }),
    });
  } catch {
    // fetch hanya melempar bila permintaan tidak sampai/ditolak browser (jaringan putus,
    // alamat salah, atau CORS) -- bukan jawaban error dari server. Status 0 = tidak ada jawaban.
    throw new MlServiceError(
      0,
      "Tidak dapat menghubungi layanan diagnosis. Periksa koneksi internet, lalu coba lagi. Bila tetap gagal, hubungi admin.",
    );
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new MlServiceError(
      response.status,
      body?.detail ?? `Diagnosis gagal (${response.status})`,
    );
  }

  return response.json();
}
