# API Contract — FastAPI (ML Service di Railway)

Ini adalah **satu-satunya kontrak** antara backend ML dan kedua frontend (web & app). Implementasikan identik di kedua sisi klien — jangan menyimpang formatnya.

Base URL: `NEXT_PUBLIC_ML_API_URL` (web) / `ML_API_URL` (app). Produksi saat ini: `https://agrivision-production.up.railway.app` (berubah jika service Railway dibuat ulang — lihat runbook). Kontrak ini sudah **terimplementasi dan teruji** di `ml-service/app/schemas.py`, `web/lib/ml-service/client.ts`, dan `app/lib/data/sources/ml_service_client.dart`.

## Autentikasi
Request dari frontend ke FastAPI menyertakan header:
```
Authorization: Bearer <supabase_access_token>
```
FastAPI memvalidasi token ini ke Supabase Auth sebelum memproses (pastikan user yang request adalah pemilik zona terkait, atau `admin_ppl`).

## `POST /api/diagnose`

Dipanggil setelah foto berhasil diunggah ke Supabase Storage dan record `uploads` dibuat di Postgres.

**Request body:**
```json
{
  "upload_id": "uuid-dari-tabel-uploads",
  "image_path": "user_id/zone_id/1695365520.jpg",
  "crop_type": "tomat",
  "crop_box": { "x": 0.12, "y": 0.20, "width": 0.55, "height": 0.55 }
}
```

`crop_box` **opsional** (sejak 2026-11-28, penyaring v9.2): web/app mengunggah **foto asli** ke Storage dan mengirim bagian yang dipilih pengguna di langkah potong, **ternormalisasi 0–1** terhadap foto asli setelah orientasi EXIF diterapkan (x, y = pojok kiri atas; width, height = ukuran; `x + width ≤ 1`, `y + height ≤ 1`; di luar itu → 422). Bila ada: penyaring menilai **rata-rata p_tomat foto utuh dan potongan**, model diagnosis merata-ratakan probabilitas foto utuh dan potongan, dan luas terdampak/skor kesehatan dihitung pada **potongan**. Tanpa `crop_box` (atau kotak = seluruh foto) = foto utuh, perilaku lama; klien lama yang mengunggah foto hasil potong tetap berjalan. Server menerapkan orientasi EXIF (`ImageOps.exif_transpose`) sebelum semua langkah.

**Proses internal (urutan wajib):**
1. Ambil foto dari Supabase Storage via `image_path` (signed URL internal, pakai service role key).
2. Preprocess gambar (resize sesuai input model, normalisasi).
3. Jalankan model CNN tomat (`crop_type` selalu `tomat` — lihat `05-ml-pipeline.md`) → `disease_label`, `confidence`.
4. Hitung `affected_area_pct` (segmentasi area bercak/lesi terhadap total area daun).
5. Mapping `confidence` + `affected_area_pct` → `severity` (`ringan`/`sedang`/`parah`) — aturan mapping di `05-ml-pipeline.md`.
6. Hitung ExG & VARI dari gambar yang sama (OpenCV) → `health_score` (0–100).
7. Lookup `disease_reference` berdasarkan `disease_label` → teks rekomendasi.
8. Simpan hasil ke `diagnoses`, `vegetation_index_readings`, `recommendations` (pakai service role key, bypass RLS).
9. Return response gabungan ke frontend.

**Response body (200 OK):**
```json
{
  "diagnosis": {
    "id": "uuid",
    "disease_label": "tomato_early_blight",
    "disease_name": "Early Blight (Bercak Daun Awal)",
    "confidence": 0.92,
    "severity": "sedang",
    "affected_area_pct": 35.0
  },
  "vegetation_index": {
    "exg_score": 0.42,
    "vari_score": 0.31,
    "health_score": 68.5
  },
  "recommendation": {
    "recommendation_text": "Gunakan fungisida berbahan aktif klorotalonil...",
    "dosage": "2 g/L air",
    "application_schedule": "Semprotkan setiap 7-10 hari hingga gejala mereda",
    "warning_note": "Menyebar cepat pada kondisi lembap — segera pantau zona sekitar."
  }
}
```

**Error responses:**
- `400` — `image_path` tidak ditemukan di Storage, `upload_id` tidak ditemukan, file bukan gambar valid, atau foto ditolak (tidak disimpan; web/app menampilkan `detail` apa adanya dan menawarkan pilih foto lain): **(a) bukan daun tomat** — penyaring daun tomat (`app/ml/gate.py`, model & ambang di `models/gate_config.json`) memberi peluang daun tomat di bawah **ambang ragu** (`threshold_ragu`; env `GATE_THRESHOLD_RAGU`; konfigurasi tanpa `threshold_ragu` = ambang utama `threshold`, env `GATE_THRESHOLD`); `detail`: "Foto ini tidak dikenali sebagai daun tomat (kemiripan …%)…". Peluang di antara ambang ragu dan ambang utama **tidak ditolak**: hasil disimpan dengan peringatan "foto kurang jelas dikenali sebagai daun tomat" di `warning_note`; **(b) tidak memuat daun yang dapat dikenali** (wilayah daun < 3% foto); **(c) model belum cukup yakin menentukan penyakit** (keyakinan tertinggi < 30%, env `REJECT_CONFIDENCE`). Keyakinan 30–60% TIDAK ditolak: hasil disimpan dengan peringatan "model ragu" di `recommendation.warning_note`. Penyaring tidak sempurna (data uji v9.1: tomat 98,2% diterima, cabai 91,9% ditolak). Tidak ada perubahan field kontrak.
- `422` — body tidak valid, termasuk `crop_type` selain `tomat` (divalidasi sebagai `Literal["tomat"]`).
- `401` — token tidak valid/kedaluwarsa.
- `403` — user bukan pemilik zona terkait dan bukan `admin_ppl`.
- `500` — model gagal memuat / inference error (log detail di server, jangan expose stack trace ke client).

## `GET /api/health`

Health check untuk Railway (dipanggil otomatis oleh platform, bukan oleh frontend).

**Response:**
```json
{ "status": "ok", "model_loaded": true, "model_version": "v8" }
```
`model_loaded` = model diagnosis (`tomato_classifier.tflite`) **dan** penyaring daun tomat (`tomato_gate.tflite`) termuat; `model_version` = versi model diagnosis dari `label_map.json`.

## Catatan Implementasi
- **Idempotensi:** `diagnoses.upload_id` UNIQUE. Memanggil endpoint ini dua kali untuk `upload_id` yang sama menghasilkan `500`. Klien WAJIB mengecek `diagnoses` by `upload_id` sebelum memanggil/mengulang.
- **CORS:** hanya origin di `ALLOWED_ORIGINS` yang diizinkan (aplikasi mobile native tidak terkena CORS).
- **Error body:** `{"detail": "pesan"}` (FastAPI `HTTPException`).
- **Penulisan DB dilakukan oleh FastAPI**; klien tidak meng-insert `diagnoses`/`vegetation_index_readings`/`recommendations`.
- Endpoint ini **tidak** menerima file upload langsung — foto sudah ada di Supabase Storage sebelum endpoint ini dipanggil (alur: upload ke Storage dulu dari client → baru panggil `/api/diagnose` dengan referensinya). Ini menghindari FastAPI menjadi bottleneck untuk transfer file besar.
- Response harus selalu berisi ketiga bagian (`diagnosis`, `vegetation_index`, `recommendation`) dalam satu request — sesuai keputusan "satu kali unggah foto = diagnosis + monitoring + rekomendasi sekaligus", bukan tiga endpoint terpisah.
- `disease_label` yang dikembalikan model **harus** match persis dengan key di tabel `disease_reference` — jaga konsistensi penamaan antara training label, kode inference, dan seed data SQL.

**Catatan kualitas foto (sejak 2026-11-12):** bila foto kurang layak untuk diagnosis, ml-service menambahkan kalimat "Perhatian kualitas foto: …" ke **`recommendation.warning_note`** (digabung dengan `warning_note` dari `disease_reference`, dipisah ` | `) dan ikut tersimpan di tabel `recommendations`. Tidak ada field baru; web dan app menampilkannya lewat kartu rekomendasi yang sudah ada. Penyebabnya: foto dipenuhi dedaunan/latar ramai (bukan close-up satu daun), ≥ 8% foto berupa objek non-daun (tangan, ajir, buah), daun terlalu kecil, keyakinan model < 60%, foto/potongan yang dinilai lebih kecil dari 224 px ("foto terlalu kecil [setelah dipotong]…"), atau penyaring ragu (zona ragu, lihat error 400 (a)).
