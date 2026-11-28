# CLAUDE.md — Panduan untuk Claude Code di Proyek Ini

Ini adalah proyek **AgriVision**: tugas akhir mata kuliah Visual Komputer Cerdas milik Argy Fawwaz Akbar (TRPL, Sekolah Vokasi IPB). **Baca file ini dulu sebelum mengubah apa pun.** Untuk detail progres, daftar yang belum selesai, dan runbook operasional, lanjut ke `docs/08-status-dan-progres.md` dan `docs/09-operasional-dan-runbook.md`.

## Status Saat Ini (diperbarui 2026-11-28)

**Seluruh sistem sudah dibangun, di-deploy, dan diuji end-to-end.** Ini BUKAN lagi proyek tahap perencanaan.

| Bagian | Status | Lokasi / URL |
|---|---|---|
| Database + Auth + Storage | ✅ Live | Supabase project `ymfcrxymizwwolikgrhq` (region ap-southeast-1) |
| ML Service (FastAPI) | ✅ Live | https://agrivision-production.up.railway.app (Railway, root `ml-service/`) |
| Web (Next.js 16) | ✅ Live | https://agrivision-blond-nine.vercel.app (Vercel, root `web/`) |
| Mobile app (Flutter) | ✅ Terpasang di HP (APK release) | `app/` (belum di Play Store — tidak perlu untuk scope TA) |
| Model ML (tomat saja) | ✅ **Diagnosis v8 + penyaring daun tomat v9.3** (branch `fitur/penyaring-v92`, belum di-push/merge): MobileNetV2 10 kelas (notebook v8, skenario gabungan) + EfficientNetB0 biner tomat/bukan (notebook v9.3 tahap B, ambang 0,32, ambang ragu/tolak 0,01); penyaring v9.2 ada di riwayat git branch ini. Branch `fitur/model-v8-penyaring-v9` masih berisi penyaring v9.1 (MobileNetV2, ambang 0,45); v2/v1 di riwayat git. Lihat docs/08 Fase 11–12 | `ml-service/models/` |
| Penyaring v9.2 + `crop_box` | ✅ v9.2 dipasang di branch lalu **diganti v9.3** (2026-11-28): daun tomat sumber baru jarang ditolak (5,2%; 2,0% bila dipotong), tapi **cabai dari sumber baru sebagian besar lolos** (ditolak 20,5%, AUC 0,62) karena model ikut mempelajari **latar foto**. Server/web/app mengirim foto asli + `crop_box` (rata-rata utuh+potongan, zona ragu, EXIF). Lihat docs/08 Fase 12 | `ml-service/results/v9_2/`, branch `fitur/penyaring-v92` |
| Penyaring v9.3 (tukar latar) | ✅ **Terpasang di branch** (2026-11-28, keputusan user). Tukar latar **tidak** menolong di sumber yang benar-benar baru (tahap A: AUC 0,56 vs v9.2 0,62). Tahap B (A + 40% dua sumber baru) di 50% sisa sumber itu: tomat dipegang tangan 0% ditolak, cabai di kertas putih 79% ditolak — tapi sumbernya ikut dilatih; cabai sumber lama sedikit lebih longgar (66% vs 73% ditolak). Lihat docs/08 Fase 12 | `ml-service/agrivision_gate_v9_3_penyaring_tomat.ipynb`, `ml-service/results/v9_3/` |
| Registrasi publik | ✅ Web + app | lihat bagian "Auth & Registrasi" |
| Setup mandiri untuk anggota kelompok | ✅ Docker Compose (web + ml-service) diuji build+jalan, SQL instalasi baru diuji di Postgres Supabase, skrip uji model tanpa akun | `docker-compose.yml`, `docker/`, `docs/10-panduan-setup-mandiri.md`, `docs/11-dataset-dan-notebook.md`, `ml-service/scripts/predict_local.py` |
| Evaluasi akurasi lapangan + laporan | ⏳ BELUM (butuh data & tulisan user) | `docs/06-roadmap.md` minggu 13–14 |

Repo: https://github.com/Argy1/AgriVision (branch `main`; Vercel & Railway auto-deploy dari push ke `main`).

## Apa yang Dibangun

Sistem web + mobile app untuk petani/PPL tomat:
1. **Upload foto daun** → 2. **Diagnosis penyakit** (CNN) + **Pemantauan kesehatan** (vegetation index ExG/VARI, classical CV) → 3. **Rekomendasi penanganan** (rule-based dari tabel `disease_reference`).

Konteks lengkap & alasan scope: `docs/01-project-brief.md`.

## Batasan yang TIDAK BOLEH Dilanggar Tanpa Konfirmasi User

- **Hanya tomat.** Fitur cabai DIHAPUS (keputusan 2026-11-12, arahan pembimbing: fokus deteksi daun tomat). Jangan menambah komoditas lain (termasuk mengembalikan cabai) atau men-generalisasi model tanpa konfirmasi user. Catatan teknis: enum Postgres `crop_type` masih memuat nilai `'cabai'` (tidak bisa di-drop dengan rapi) tapi tidak dipakai; `crop_type` tetap dikirim di API dan selalu `'tomat'`.
- **3 modul saja:** diagnosis (deep learning), monitoring (classical CV — BUKAN model DL terpisah), rekomendasi (lookup table — BUKAN model ML). Tidak ada "robotic farming".
- **Fokus naskah jurnal (arahan dosen 2026-11-14, keputusan user 2026-11-15 = opsi A):** naskah hanya membahas **klasifikasi/diagnosis penyakit daun tomat**; kata "monitoring/pemantauan kesehatan" dihapus dari judul dan pembahasan (sistem berbasis foto tunggal, bukan pemantauan kontinu). Modul skor kesehatan ExG/VARI dan tren zona **tetap ada di sistem** sebagai fitur pendukung — jangan dihapus dari kode tanpa konfirmasi. Kerangka naskah (diperbarui 2026-11-15, `Jurnal/Naskah JATI AgriVision v2.docx`, tidak di-commit): studi evaluasi empiris lab→lapangan pada MobileNetV2 (bukan modul baru). Hasil (semua fine-tuning, 3 seed; diperbarui 2026-11-17): pra-pemrosesan tidak menaikkan akurasi lapangan (hasil nol); yang menentukan akurasi lapangan adalah kecocokan domain data latih (data in-domain +30 s.d. +66 poin; data dari sumber lain tidak menaikkan secara bermakna, TIDAK merugikan); modul perhatian dan backbone lebih kuat tidak menaikkan akurasi lapangan. Klaim ketiadaan studi lain wajib berkualifikasi "sejauh pencarian kami"; detail dan asal angka di `docs/05` dan `Jurnal/Catatan revisi naskah v2.md`.
- **Supabase untuk data (Postgres/Auth/Storage), FastAPI di Railway untuk inference.** Jangan pindahkan inference ke Supabase Edge Functions (Deno tidak bisa menjalankan TF/ONNX).
- **Next.js untuk web, Flutter untuk app** — dua codebase terpisah, berbagi kontrak API & skema DB yang sama.
- **Teks UI Bahasa Indonesia.** Jangan diterjemahkan.
- **Ikuti `docs/04-api-contract.md` persis.** Perubahan field harus disinkronkan ke backend + web + app.
- **Aturan warna severity (keras):** Moss=sehat/ringan, Ochre=waspada/sedang, Rust=perlu tindakan/parah. Trio ini HANYA untuk makna severity/status — jangan dipakai untuk hal lain (chart ranking, indikator password, dsb.). Sumber tunggal: `web/components/severity/tokens.ts` dan `app/lib/core/theme/severity_tokens.dart`.
- **Service role key TIDAK PERNAH dipakai di web/app/Flutter** — hanya di `ml-service`.

### Perluasan scope yang SUDAH disetujui user (jangan dikembalikan ke rencana awal)

Rencana awal hanya 4 layar per platform sesuai mockup. User sengaja meminta lebih supaya kedua modul ML dimanfaatkan maksimal:
- **Web = 13 route:** login, register, forgot-password, reset-password, onboarding, upload, diagnosis/[id], dashboard, monitoring, zona/[id], analitik, riwayat, pengaturan (+ `/signup` lama yang kini hanya redirect ke `/register`).
- **App = 13 route** (11 layar + 2 auth OTP): login, daftar, mulai (zona pertama), lupa-password, verifikasi-kode, beranda, unggah, riwayat, profil, diagnosis/[id], zona/[id], panduan-penyakit, notifikasi.
- **Registrasi publik** (web + app): siapa pun bisa daftar sendiri; akun selalu `petani`. `admin_ppl` hanya dinaikkan manual oleh user lewat Supabase Dashboard/SQL Editor. Tanpa verifikasi email (keputusan user).

## Auth & Registrasi (penting dipahami sebelum menyentuh auth)

- Daftar: `signUp` dengan `data.full_name`. Trigger DB `handle_new_user()` membuat baris `profiles` dengan role **hardcode `petani`**.
- Trigger `prevent_profile_role_change` menolak perubahan `role` dari client (JWT user). Tanpa ini, user mana pun bisa menjadikan dirinya admin_ppl (policy `profiles_update_own` tidak membatasi kolom). Jangan hapus.
- **"Confirm email" di Supabase Dashboard HARUS OFF**; kalau ON, signUp tidak mengembalikan sesi dan UI menampilkan pesan konfigurasi.
- Reset password: web pakai link (PKCE, `/reset-password`); app pakai **OTP 6 digit** (tanpa deep link).
- Setelah daftar: web → `/onboarding`, app → `/mulai` (buat zona pertama, bisa dilewati).

## Struktur Folder

```
CLAUDE.md                ← file ini
README.md                ← ringkasan + cara menjalankan
docker-compose.yml       ← web + ml-service lokal (Dockerfile ada di docker/, BUKAN di ml-service/ atau web/)
.env.example             ← variabel untuk docker compose (salin ke .env, di-gitignore)
docs/                    ← 01–07 desain & keputusan, 08 status/progres, 09 runbook produksi,
                           10 setup mandiri (lokal/Docker/Supabase sendiri), 11 dataset + notebook + melatih ulang
design/                  ← design-system.md + screens/ (8 mockup HTML/PNG)
database/
  schema.sql             ← sumber kebenaran skema (harus selalu sinkron dengan produksi; sudah memuat 003)
  migrations/            ← 003 = pengerasan registrasi publik, 004 = hapus data cabai (sudah dijalankan),
                           005 = bucket + kebijakan Storage untuk instalasi BARU (jangan dijalankan di produksi)
ml-service/              ← FastAPI + model TFLite + 9 notebook training + hasil mentah + tes
  app/{routers,cv,ml}    ← endpoint, classical CV (ExG/VARI, segmentasi), inferensi
  models/                ← tomato_classifier.tflite (v8), label_map.json, tomato_gate.tflite (penyaring v9.1), gate_config.json
  results/, scripts/     ← hasil mentah eksperimen; predict_local.py (uji model tanpa Supabase)
web/                     ← Next.js 16 (App Router, Tailwind v4, Supabase SSR)
app/                     ← Flutter (Riverpod, go_router, supabase_flutter)
```

## Gotcha yang Sering Membuat Salah (baca!)

**Umum**
- Tanggal "hari ini" untuk `zone_health_daily` = **kalender Asia/Jakarta**, bukan UTC. Web: `toJakartaDateString()` di `web/lib/data/zone-health.ts`; app: `app/lib/core/utils/jakarta_date.dart`. Jangan pakai `toISOString().slice(0,10)`.
- `diagnoses.upload_id` UNIQUE → memanggil `/api/diagnose` dua kali untuk upload yang sama = 500. Selalu cek `diagnoses` by `upload_id` sebelum retry (lihat `web/components/upload/Dropzone.tsx` dan `app/lib/providers/upload_flow_controller.dart`).
- Trigger `upsert_zone_health_daily` mengisi `zone_health_daily` dan **bergantung pada urutan insert di `ml-service/app/routers/diagnose.py`** (diagnoses sebelum vegetation_index_readings). Jangan ubah urutannya.
- Supabase menolak domain email palsu (`.test`, `example.com`) untuk signup publik. Untuk membuat user uji, pakai Admin API (`auth.admin.create_user`, `email_confirm=True`) dan hapus lagi setelah tes.

**Web (Next.js 16)** — ini BUKAN Next.js versi lama:
- `middleware.ts` diganti nama menjadi **`proxy.ts`** (export `proxy`). Baca `web/AGENTS.md` dan `node_modules/next/dist/docs/` sebelum menulis kode Next.
- Tailwind v4: token ada di `web/app/globals.css` (`@theme`), tidak ada `tailwind.config.ts`.
- Next 16 + React Compiler lint: jangan `setState` sinkron di dalam `useEffect`; deklarasikan fungsi sebelum dipakai.
- Recharts v3: tipe `formatter`/`labelFormatter` lebih ketat — pakai `String(x)` di dalam.

**App (Flutter)**
- Riverpod 3 **tanpa codegen** (`riverpod_generator` bentrok dengan pin `meta` Flutter SDK). `StateProvider` ada di `package:flutter_riverpod/legacy.dart`; `AsyncValue.valueOrNull` sudah diganti `.value`.
- Pagination Riwayat memakai "ambil pageSize+1" (tanpa `count: exact`).
- Saat akun berganti, `app/lib/app.dart` meng-invalidate semua provider per-akun (banyak orang bisa memakai satu HP). Provider baru yang menyimpan data per-akun harus ditambahkan ke daftar itu.
- Layar daftar dibuka dengan `context.go` (bukan `push`) supaya redirect ke `/mulai` bekerja saat sesi terbentuk.
- Di Windows, `flutter run` di background bisa menggantung tanpa output. Pasang ke HP dengan `flutter build apk --release --dart-define=...` lalu `adb install -r` (adb: `%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe`; di Samsung pakai `pm list packages --user 0`).
- Menguji Flutter web di browser pane: render canvas, tidak ada accessibility tree; klik koordinat, beri jeda ±1 detik sebelum mengetik; deep link `#/rute` di cold start bisa tampil kosong — mulai dari `/`.

**Infra**
- Konektor MCP Supabase di sesi Claude kadang terikat ke akun/org lain (tidak melihat project AgriVision). Jika begitu, jalankan SQL lewat Supabase SQL Editor oleh user.
- Supabase free tier bisa **pause** saat tidak aktif (gejala: 521/502 dari `*.supabase.co`) → Restore di dashboard.
- **Jangan menaruh `Dockerfile` di `ml-service/` atau `web/`.** Railway otomatis memakai Dockerfile bila ada (menggantikan `Procfile`/`.python-version`) dan itu akan mengubah build produksi. Berkas Docker lokal sengaja di `docker/`. Berkas SQL `005_storage_bucket_and_policies.sql` hanya untuk project Supabase baru (di produksi kebijakan setara sudah ada lewat Dashboard).
- Kunci/URL di `web/.env.example`, `ml-service/.env.example`, dan `app/run_web.bat` menunjuk project PRODUKSI; anggota kelompok yang mencoba sendiri harus membuat project Supabase sendiri (jangan berbagi service role key).
- Railway: service pernah terhapus tidak sengaja (2026-10-23) dan dibuat ulang. Setelan wajib: root directory `ml-service`, healthcheck `/api/health`, env var di `docs/09-operasional-dan-runbook.md`. URL berubah tiap service dibuat ulang → update `NEXT_PUBLIC_ML_API_URL` (Vercel), `ML_API_URL` (build app), `ALLOWED_ORIGINS` (Railway).

## Cara Menjalankan Tiap Bagian

Lihat `docs/09-operasional-dan-runbook.md` (perintah lengkap, env var, deploy, tes). Singkat:
- Web: `cd web && npm install && npm run dev` (butuh `web/.env.local`, contoh di `web/.env.example`).
- ML service: `cd ml-service && python -m venv .venv && pip install -r requirements-dev.txt && uvicorn app.main:app` (butuh `ml-service/.env`).
- App: `cd app && flutter pub get && flutter run --dart-define=SUPABASE_URL=... --dart-define=SUPABASE_ANON_KEY=... --dart-define=ML_API_URL=...` (atau `app/run_web.bat` untuk Flutter web).
- Docker (lokal): `cp .env.example .env` (isi kunci project Supabase SENDIRI) lalu `docker compose up --build` → web :3000, ml-service :8000. Panduan lengkap, termasuk membuat project Supabase sendiri: `docs/10-panduan-setup-mandiri.md`.
- Uji model tanpa akun: `cd ml-service && python scripts/predict_local.py foto.jpg`.
- Tes: `flutter test` (app), `npm run lint && npm run build` (web), `pytest tests/test_schemas.py tests/test_cv_quality.py tests/test_enhance.py` (ml-service, offline tanpa `.env`); `pytest tests/test_e2e_diagnose.py` butuh `.env` asli.

## Keamanan & Rahasia

- `ml-service/.env` (berisi `SUPABASE_SERVICE_ROLE_KEY`), `web/.env.local`, `kaggle.json`, `roboflow_key.txt` **tidak boleh di-commit** (sudah di `.gitignore`). Anon key Supabase bukan rahasia (aman ada di `run_web.bat`/`.env.example`).
- Service role key pernah ditempel di chat; user disarankan **merotasinya** (Supabase → Settings → API) lalu memperbarui `ml-service/.env` dan variable Railway.
- Jangan menaruh nilai rahasia di dokumen markdown.

## Hal yang Masih Perlu Dikerjakan

Daftar lengkap & terkini ada di `docs/08-status-dan-progres.md`. Ringkasnya: evaluasi akurasi lapangan vs lab, verifikasi isi `disease_reference` (hanya 2 dari 10 baris tomat `is_verified=true`), kalibrasi `health_score` (ExG min/max masih placeholder), uji app di berbagai HP, **penyaring daun tomat belum teruji di sumber yang benar-benar baru (v9.3: tukar latar tidak menolong; perlu foto lapangan tomat & cabai dari sumber lain), foto lapangan berlabel** (lihat `docs/08` Fase 12), revisi naskah/pptx ke versi tomat saja, dan penulisan laporan.

## Kalau Ragu

Jika instruksi user tampak bertentangan dengan dokumen ini (mis. menambah komoditas ketiga), **tanyakan dulu** — kemungkinan itu perubahan sadar yang perlu dikonfirmasi. Jangan diam-diam mengikuti dokumen lama jika user jelas meminta hal berbeda hari ini, tapi jangan juga diam-diam mengubah keputusan besar. Setelah ada keputusan baru, **perbarui dokumen ini dan `docs/08`**.
