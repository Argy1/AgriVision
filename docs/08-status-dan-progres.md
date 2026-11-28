# Status & Progres Proyek (sumber kebenaran "sudah sampai mana")

> Terakhir diperbarui: **2026-11-17** (bagian 1–7 menggambarkan keadaan sistem sampai 2026-10-24; perubahan sesudahnya ada di bagian 10, Fase 1–9). Dokumen ini dibuat agar siapa pun (Claude Code, Claude Cowork, atau manusia) yang membuka proyek dengan konteks kosong bisa langsung paham: apa yang sudah jadi, bagaimana cara kerjanya, apa yang belum, dan keputusan apa yang sudah diambil. Perbarui dokumen ini setiap ada perubahan besar.

## 1. Ringkasan satu paragraf

AgriVision adalah sistem computer vision untuk diagnosis penyakit & pemantauan kesehatan tanaman **tomat** (cabai dihapus 2026-11-12, lihat bagian 5 dan 10). Pengguna memotret daun → foto diunggah ke Supabase Storage → FastAPI (Railway) menjalankan model CNN (diagnosis), menghitung ExG/VARI (kesehatan), dan mencari rekomendasi di tabel `disease_reference` → hasil disimpan di Postgres dan ditampilkan di **web (Next.js)** dan **app (Flutter)**. Semua komponen sudah dibangun, di-deploy, dan diuji end-to-end. Yang tersisa terutama **evaluasi dengan foto lapangan nyata, verifikasi konten rekomendasi, dan penulisan laporan** (pekerjaan user).

## 2. Inventaris sistem (apa yang ada & di mana)

| Komponen | Teknologi | Lokasi | Deploy |
|---|---|---|---|
| Database/Auth/Storage | Supabase Postgres 17 | project ref `ymfcrxymizwwolikgrhq`, bucket privat `plant-photos` | Supabase (ap-southeast-1) |
| ML service | FastAPI + TensorFlow-CPU (TFLite) + OpenCV | `ml-service/` | Railway, project `AgriVision`, service `AgriVision`, domain `agrivision-production.up.railway.app` |
| Web | Next.js 16, React, Tailwind v4, Supabase SSR, Recharts, zod, react-hook-form, Radix Dialog | `web/` | Vercel project `agrivision` (team `argy-fawwazs-projects`), domain `agrivision-blond-nine.vercel.app` |
| Mobile app | Flutter 3.41 / Dart 3.11, Riverpod 3 (tanpa codegen), go_router, supabase_flutter, dio, fl_chart, image_picker, google_fonts | `app/` | APK release di-sideload ke HP via `adb` |
| Model | **Diagnosis v8 + penyaring daun tomat v9.1 (2026-11-28, branch `fitur/model-v8-penyaring-v9`)**: MobileNetV2 10 kelas 224px (TFLite float16 4,5 MB) + MobileNetV2 biner tomat/bukan (4,5 MB); v2 dan v1 di riwayat git | `ml-service/models/` | ikut ter-deploy bersama ml-service setelah merge ke `main` |
| Notebook training/eksperimen | Google Colab, 9 notebook (peta: `docs/11`); model produksi dari `agrivision_production_v6_tomato.ipynb` | `ml-service/*.ipynb` | — |
| Setup mandiri | Docker Compose (web + ml-service), panduan, skrip uji model | `docker-compose.yml`, `docker/`, `docs/10`, `docs/11`, `ml-service/scripts/predict_local.py` | hanya lokal; produksi tidak memakainya |
| Desain | token + 8 mockup | `design/` | — |

Repo GitHub: `Argy1/AgriVision` (branch `main`, monorepo). Vercel & Railway melakukan auto-deploy dari push ke `main`.

## 3. Cara kerja end-to-end (alur nyata, bukan rencana)

1. Klien (web/app) mengunggah foto ke Storage: path `{user_id}/{zone_id}/{timestamp}.{ext}`.
2. Klien insert baris `uploads` (RLS: `uploaded_by = auth.uid()` DAN zona milik user).
3. Klien cek apakah `diagnoses` untuk `upload_id` itu sudah ada (idempotensi; kolom UNIQUE).
4. Klien `POST {ML_API}/api/diagnose` dengan `Authorization: Bearer <access_token user>`.
5. FastAPI memvalidasi token ke Supabase, memastikan user pemilik zona (atau admin_ppl), mengunduh foto (service role), menjalankan model sesuai `crop_type`, menghitung `affected_area_pct` (segmentasi HSV), `severity` (aturan: <15% ringan, <40% sedang, selain itu parah), ExG/VARI → `health_score`, lookup rekomendasi.
6. FastAPI insert `diagnoses` → `vegetation_index_readings` → `recommendations` (service role). Trigger DB `upsert_zone_health_daily` mengisi `zone_health_daily`.
7. Klien menampilkan hasil; dashboard/monitoring/zona/analitik membaca langsung dari Postgres (RLS).

Detail kontrak: `docs/04-api-contract.md`. Skema: `docs/03-database-schema.md` + `database/schema.sql`.

## 4. Fitur per platform

**Web (13 route):** login, register (publik), onboarding zona pertama, forgot/reset-password, upload (dropzone dengan retry idempoten), hasil diagnosis (ilustrasi daun SVG yang skalanya mengikuti `affected_area_pct`, severity meter, rekomendasi, konteks histori zona), dashboard (KPI, tren 30 hari, status zona, aktivitas), monitoring (tren multi-zona 7/30/90 hari + ranking kesehatan), detail zona (tren penuh, frekuensi penyakit, histori), analitik (frekuensi penyakit, tren severity mingguan, rata-rata confidence), riwayat (filter + paginasi), pengaturan (profil, kata sandi, kelola zona, keluar).

**App (13 route):** login, daftar, mulai (zona pertama), lupa-password + verifikasi kode OTP, beranda (KPI, sparkline, status zona), unggah (kamera-first, retry per-langkah, auto-resume saat koneksi kembali), hasil diagnosis (setara web), riwayat (filter + infinite scroll), detail zona, panduan penyakit (10 entri tomat dari `disease_reference`), notifikasi (dihitung saat layar dibuka dari zona `perlu_tindakan` + diagnosis `parah` 7 hari), profil (profil, kata sandi, tambah zona, keluar).

## 5. Keputusan penting yang sudah diambil (jangan dibalik tanpa tanya user)

| Keputusan | Alasan |
|---|---|
| **Hanya tomat** (cabai dihapus 2026-11-12), 3 modul | arahan pembimbing: fokus deteksi daun tomat; kedalaman evaluasi lebih penting. **Jangan mengembalikan cabai tanpa tanya user** |
| `crop_type` tetap ada di API/DB, selalu `tomat`; enum Postgres tetap memuat `cabai` (tak dipakai) | menjaga kontrak API stabil; enum tidak bisa di-drop dengan rapi |
| Inference di Railway, bukan Supabase Edge | Deno tidak bisa menjalankan TF/ONNX |
| Perluasan layar di atas mockup (web 13, app 13) | user minta kedua modul ML dimanfaatkan maksimal |
| Registrasi publik, role selalu `petani`, PPL dinaikkan manual | user ingin dipakai banyak orang; mencegah eskalasi hak akses |
| **Tanpa verifikasi email** | keputusan user (kesederhanaan). Konsekuensi: salah ketik email = tidak bisa pakai "lupa kata sandi"; "Confirm email" harus OFF |
| Reset password app = OTP 6 digit | menghindari konfigurasi deep link Android/iOS |
| Riverpod tanpa codegen | `riverpod_generator` bentrok dengan pin `meta` Flutter SDK |
| Notifikasi in-app (dihitung saat dibuka), bukan push | tanpa infra FCM; cukup untuk TA |
| Tanpa antrean upload offline penuh | terlalu besar untuk TA; yang ada: retry per-langkah + auto-resume saat online |
| Zona tidak bisa dihapus/diedit (selain nama di web) | menjaga histori diagnosis utuh (tidak ada policy DELETE) |
| Warna severity Moss/Ochre/Rust dicadangkan | konsistensi makna di seluruh UI |

## 6. Riwayat kronologis ringkas

- **2026-09 (awal):** perencanaan, dokumen 01–07, mockup, `schema.sql`.
- **2026-09-21/22:** project Supabase dibuat (org "Kuliah"), skema + seed 16 baris `disease_reference`; perbaikan RLS (rekursi tak hingga `42P17` → fungsi `current_user_role()`), pengerasan fungsi (`search_path`, revoke).
- **2026-09-22/23:** model dilatih di Colab & diekspor TFLite; ml-service dibangun, diuji (bug nyata: lazy import TF, VARI meledak, mask lesi, ambang HSV), di-deploy ke Railway.
- **2026-09-22:** web Next.js dibangun (13 route), trigger `zone_health_daily` + perbaikan RLS `uploads_insert` (migrasi 002), bug zona waktu (UTC vs Jakarta), deploy ke Vercel, Supabase Auth URL diatur.
- **2026-09-22/23:** app Flutter dibangun (13 route), diverifikasi di browser pane terhadap backend nyata.
- **2026-09-24:** APK dipasang ke HP Samsung; `schema.sql` disinkronkan dengan produksi.
- **2026-10-23:** insiden — service Railway terhapus tidak sengaja & project Supabase sempat tidak merespons (pause). Supabase dipulihkan user; service Railway dibuat ulang (URL baru `agrivision-production.up.railway.app`), diuji E2E tomat & cabai (cabai kemudian dihapus dari sistem).
- **2026-10-23/24:** registrasi publik web + app, migrasi 003 (blokir ubah role dari client, batasi panjang nama), pembersihan cache per-akun di app, APK dibangun ulang dengan URL baru dan dipasang ke HP.

## 7. Bukti verifikasi yang sudah dilakukan

- ml-service: `/api/health` → `{"status":"ok","model_loaded":true}`; E2E `/api/diagnose` (saat itu tomat & cabai; kini tomat saja) lewat URL produksi (status 200, header CORS cocok domain Vercel, trigger mengisi `zone_health_daily`).
- Isolasi RLS: dua akun berbeda tidak bisa melihat data satu sama lain (404 di web).
- Registrasi: signUp langsung mengembalikan sesi; role selalu `petani` walau metadata berisi `admin_ppl`; `PATCH profiles role` ditolak 403; nama dipotong 100 karakter; email duplikat ditolak.
- Web: `npm run lint` + `npm run build` lulus; alur daftar → onboarding → upload diuji di browser.
- App: `flutter analyze` (hanya 3 info lint), `flutter test` 20 tes lulus; alur daftar → mulai → unggah diuji di Flutter web; APK release terpasang di HP.
- **Tidak bisa diuji otomatis di lingkungan pengembangan:** pemilih file/kamera native (butuh perangkat/emulator nyata). Upload dengan foto sungguhan dari HP belum diuji oleh Claude — sebaiknya user mencobanya.

## 8. Yang BELUM selesai / perlu diperhatikan

**Pekerjaan user (tidak bisa dibuat Claude):**
1. **Foto lapangan milik sendiri yang BERLABEL** (roadmap minggu 13). 9 foto kebun yang ada tidak berlabel (5 di antaranya cabai), jadi tidak bisa menjadi tolok ukur; uji lapangan baru memakai PlantDoc dan Tomato-Village (lihat Fase 6–8).
2. **Evaluasi akurasi lab vs lapangan** (minggu 14): sudah dikerjakan dengan data publik (PlantVillage split per daun vs PlantDoc vs Tomato-Village; angka dan uji McNemar di `docs/05`, mentah di `ml-service/results/`). Yang belum: evaluasi pada foto kebun sendiri berlabel dan penulisan ke laporan.
3. **Penulisan laporan/naskah** (bab hasil & pembahasan; isian manual naskah di `Jurnal/Catatan revisi naskah v2.md`).
4. **Verifikasi isi rekomendasi:** hanya 2 dari 10 baris tomat `disease_reference` berstatus `is_verified=true`. Dosis pestisida tampil langsung ke petani → verifikasi ke dosen pembimbing/sumber agronomi sebelum demo/laporan.
5. **Rotasi service role key** Supabase (pernah ditempel di chat), lalu perbarui `ml-service/.env` + variable Railway.
6. **Set `NEXT_PUBLIC_ML_API_URL` di Vercel** ke URL Railway terbaru dan redeploy (jika belum).

**Keterbatasan teknis yang diketahui:**
- `health_score`: rentang ExG (`_EXG_MIN=-0.2`, `_EXG_MAX=0.6` di `ml-service/app/cv/vegetation_index.py`) masih **placeholder** — perlu dikalibrasi dengan foto sehat vs sakit nyata (roadmap minggu 5). Foto sintetis hijau murni menghasilkan 100.
- `affected_area_pct` berbasis ambang warna HSV; pada daun sehat yang berbayang/berwarna tidak merata nilainya bisa > 0 sehingga `severity` tidak nol walau diagnosis "Sehat". Validasi dengan foto nyata; pertimbangkan memaksa severity `ringan`/`0%` bila label `*_healthy` dengan confidence tinggi.
- **Akurasi lapangan model tomat jauh di bawah lab** (model v2 produksi: lab 95,8%, PlantDoc 51,4%, Tomato-Village 94,0% dalam-sumber yang kemungkinan terinflasi; model hanya-lab ±24% di PlantDoc). Angka 94,33% milik model v1 hanya berlaku untuk foto lab dan optimistis (validasi bocor). Sejak 2026-11-28 foto bukan daun tomat ditolak penyaring v9.1 (tidak sempurna: ±8% cabai lolos di data uji); model diagnosis kini v8 (Fase 11). Detail: `docs/05`, Fase 6–8.
- Tanpa verifikasi email & tanpa CAPTCHA: rawan akun spam. Mitigasi cadangan: rate limit Supabase, Cloudflare Turnstile, atau menyalakan lagi Confirm email + SMTP sendiri (email bawaan Supabase hanya beberapa email/jam).
- iOS belum pernah dibangun/diuji (tidak ada Mac).
- Cakupan tes otomatis tipis (unit test fungsi murni di app; 1 tes E2E ml-service). Tidak ada tes integrasi web.
- Belum ada admin UI untuk menaikkan akun menjadi `admin_ppl` (manual via SQL: `update profiles set role='admin_ppl' where id='<uuid>'` di SQL Editor).
- Fitur ditunda sengaja: antrean upload offline penuh, push notification (FCM), custom domain Vercel.

**Housekeeping:**
- Lint info di app: `use_null_aware_elements` (auth_repository), `anonKey` deprecated (main.dart) — kosmetik.
- Peringatan LF/CRLF saat `git add` di Windows tidak berbahaya.

## 9. Langkah berikutnya yang disarankan (urutan; diperbarui 2026-11-17)

1. Bangun ulang APK dan pasang ke HP supaya app menampilkan peringatan "Hanya untuk daun tomat" (web sudah live); coba alur daftar → zona → foto → hasil dengan foto daun tomat asli dan catat bug.
2. Kumpulkan foto kebun **tomat** berlabel (tanya penyuluh/pakar untuk labelnya) → evaluasi model v2 pada foto itu; bandingkan dengan angka PlantDoc/Tomato-Village.
3. Verifikasi `disease_reference` dengan pembimbing → set `is_verified=true` (kini 2 dari 10).
4. Kalibrasi `health_score` dengan foto sehat vs sakit nyata.
5. Rotasi service role key Supabase; lengkapi isian manual naskah (`Jurnal/Catatan revisi naskah v2.md`) dan cek sitasi.
6. Tulis laporan; ambil screenshot dari web & app (bisa dibuat Claude via browser pane).
7. ~~Gerbang biner tomat/bukan-tomat~~ — selesai (penyaring v9.1, Fase 11). Sisa opsional: kelas ke-11, tes integrasi, CAPTCHA, custom domain.

## 10. Perubahan scope: fokus tomat saja (2026-11-12)

Arahan pembimbing: fitur deteksi cabai dihapus, fokus ke daun tomat. Keputusan user: hapus UI + kode + model cabai (skema DB/enum tetap); data cabai di produksi dihapus; training ulang model tomat dengan dataset tambahan (hanya dataset publik, tanpa foto lapangan milik sendiri); naskah jurnal dan pptx direvisi setelah training.

**Fase 1 — pembersihan cabai (selesai di kode):**
- ml-service: `crop_type` hanya `Literal["tomat"]` (selain itu 422), model/label cabai dihapus (`chili_classifier.tflite`, kunci `chili` di `label_map.json`, `confusion_matrix_cabai.png`), tes offline `tests/test_schemas.py`.
- Web: pemilih jenis tanaman dihapus (form onboarding & modal zona), filter tanaman di Analitik/Riwayat dihapus, label zona hanya nama; insert zona selalu `crop_type = 'tomat'` (`ZONE_CROP_TYPE` di `web/lib/validation/zone.ts`).
- App: `CropType` hanya `tomat` dengan `fromJson` toleran; pemilih tanaman, chip filter tanaman, dan tab Panduan Penyakit cabai dihapus; Panduan hanya menampilkan label `tomato_*`.
- DB: seed `disease_reference` cabai dihapus dari `schema.sql`; `migrations/004_remove_chili_data.sql` dan `ml-service/scripts/purge_chili_data.py` (dry-run default; `--execute` menghapus Storage + zona + referensi cabai). Pra-cek produksi (2026-11-12): 0 zona cabai, 0 upload, 0 diagnosis, 6 baris `disease_reference` cabai. **Purge dijalankan 2026-11-12** (`--execute`): 6 baris `disease_reference` cabai dihapus; pasca-cek 0 zona cabai, `disease_reference` = 10 baris.

**Fase 2 — training ulang tomat v2:** notebook `ml-service/agrivision_training_tomato_v2.ipynb` sudah dibuat (split per daun, PlantVillage + PlantDoc, uji lab dan lapangan terpisah); **sudah dijalankan di Colab (T4) pada 2026-11-12**. Hasil: field_test (PlantDoc, n=216) v1 = 25,93% → v2 (EfficientNetB0) = 45,37%; lab_test v1 94,45% (tidak bersih) vs v2 85,90%. v2 belum di-deploy: akurasi lapangan masih rendah dan v2 kemungkinan under-trained; keputusan deploy/iterasi berikutnya ada di user. Detail dan caveat: `05-ml-pipeline.md`. **Fase 3 — revisi naskah & pptx:** setelah Fase 2.

**Fase 4 — foto lapangan nyata (2026-11-12):** folder `Foto daun real/` (lokal, tidak di-commit; berisi 5 foto cabai dan 4 foto tomat dari kebun, belum berlabel). Model v1 memberi early/late blight 87–98% pada foto tomat yang tampak hampir sehat, dan menebak foto cabai sebagai penyakit tomat. Perbaikan di ml-service (`leaf_region.py`, `photo_quality.py`, ExG minimum): lihat `05-ml-pipeline.md`. Foto yang kurang layak mendapat catatan di `recommendation.warning_note`; foto tanpa daun ditolak (400). Belum ada label ground truth untuk foto-foto itu.

**Fase 5 — arahan dosen 14 Nov 2026 (keputusan user 15 Nov):** naskah fokus klasifikasi/diagnosis tomat; istilah "monitoring/pemantauan kesehatan" dihapus dari judul dan pembahasan (opsi A: sistem tidak diubah, modul ExG/VARI tetap sebagai fitur pendukung). Kebaruan = ablasi pra-pemrosesan citra pada MobileNetV2 (lab→lapangan), dengan tabel dataset per kelas, skema split, metrik akurasi/P/R/F1, dan model summary. Tenggat LoA > 1 bulan. Data lapangan: PlantDoc + 4 foto tomat user (belum berlabel). Naskah/pptx: hapus "D4", tanda afiliasi berbeda untuk dosen pembimbing, alamat kampus (menunggu nama/afiliasi dari user).

**Dataset lapangan tambahan (2026-11-15, disimpan lokal di `Dataset lapangan/`, di-gitignore, tidak didistribusikan):**
- **Tomato-Village** (Gehlot, Saxena & Gandhi 2023, Multimedia Systems; github.com/mamta-joshi-gehlot/Tomato-Village, repo tanpa lisensi tertulis → hanya riset + sitasi): foto kebun asli (Rajasthan). Varian-a multiclass; hanya 3 kelas yang bisa dipetakan ke 10 kelas kita: Early_blight (496), Late_blight (904), Healthy (216) = 1.616 gambar. Dipakai **hanya sebagai uji eksternal** (`ml-service/agrivision_experiment_external_v3b.ipynb`), tidak untuk melatih.
- **Mendeley "Tomato Leaf Dataset"** (Imtiaz dkk. 2025, CC BY 4.0, doi 10.17632/bpfd9cns5g.2): 731 foto mentah + anotasi gaya YOLO (kotak per bercak). Zip tidak menyertakan `data.yaml`, jadi id kelas tidak bisa dipetakan dengan pasti dan satu foto sering memuat beberapa kelas → **belum dipakai**; perlu pemetaan kelas yang diverifikasi (mis. dari makalah/penulis atau pakar).

**Fase 6 — eksperimen lanjutan dan naskah v2 (2026-11-15):**
- **Hasil** (detail dan angka: `05-ml-pipeline.md`): (1) pra-pemrosesan (CLAHE, Shades-of-Gray, unsharp, penekanan latar) tidak menaikkan akurasi lapangan di atas variasi antarseed (v3); (2) uji eksternal Tomato-Village (v3b, parsial karena kuota GPU Colab habis): model fine-tuning 41,17 ± 4,66%, di bawah tebakan mayoritas 55,9%; (3) komposisi data latih (v5/v5b, **backbone beku** karena tanpa GPU, MobileNetV2 dan EfficientNetB0, 5 seed): data dari domain yang sama dengan set uji menaikkan akurasi sumbernya 15–23 poin (PlantDoc) dan 45–48 poin (Tomato-Village), data lapangan dari sumber lain tidak menolong dan dapat menurunkan akurasi; (4) SE, CBAM, MobileNetV3-Large, EfficientNetB0 menaikkan akurasi lab 2–5 poin tetapi tidak akurasi lapangan. Notebook v4 (`agrivision_experiment_v4_data_arch.ipynb`, fine-tuning penuh, ±24 model GPU) sudah ada tetapi **belum dijalankan** (kuota GPU habis); versi mini yang disarankan: MobileNetV2 × 4 komposisi × 3 seed.
- **Telaah literatur:** `reports/Telaah literatur penyakit daun tomat.md` (35 butir dengan status verifikasi; pencarian lewat web terbuka). Klaim kebaruan harus berkualifikasi "sejauh pencarian kami"; split per daun sudah dipakai Mohanty 2016; modul perhatian pada MobileNetV2 tomat sudah ramai.
- **Naskah:** `Jurnal/Naskah JATI AgriVision v2.docx` (dibuat dari naskah lama, yang asli tetap utuh; tidak di-commit karena memuat nomor WA). Dibingkai ulang sebagai studi evaluasi empiris tomat (bukan modul baru), tanpa cabai dan tanpa kata monitoring. Isian yang masih kosong, asal tiap angka, dan sitasi yang harus dicek manual: `Jurnal/Catatan revisi naskah v2.md`. PPT belum diubah.
- **Belum dikerjakan:** pilih/latih model produksi baru (butuh GPU + izin mengunduh berkas model), kalibrasi ambang confidence (tanpa mengubah kontrak API; peringatan confidence < 60% sudah ada di `warning_note`), foto lapangan berlabel, revisi PPT, pengisian nama/afiliasi pada naskah.

**Fase 7 — eksperimen arsitektur selesai dan model produksi v2 (2026-11-16):**
- v4b Part 2 (SE, CBAM, MobileNetV3-Large, EfficientNetB0 × 3 seed, fine-tuning, komposisi B) selesai; tidak ada arsitektur yang unggul konsisten di data lapangan, hanya akurasi lab yang naik (detail dan McNemar: `05-ml-pipeline.md`; mentah: `ml-service/results/v4b_results.csv`).
- Model produksi v2 = MobileNetV2 komposisi D (lab + PlantDoc + Tomato-Village), notebook `ml-service/agrivision_production_v6_tomato.ipynb`. Run 2026-11-16 (seed 42): val 91,3%, lab 95,8%, PlantDoc 51,4%, Tomato-Village test 94,0% (dalam-sumber), TFLite float16 4,5 MB, kesepakatan argmax dengan Keras ≥ 99,5%; `label_map.json` v2 lolos cek 10 label. **Berkas TFLite hilang** karena runtime Colab terputus sebelum diunduh (hanya `label_map.json` terunduh) dan kuota GPU kedua akun habis. Keputusan user: tunggu kuota reset lalu jalankan ulang notebook (kini 1 seed, hasil diunduh sebagai satu zip). **Produksi masih v1** sampai model v2 dipasang.

**Fase 8 — model produksi v2 dipasang (2026-11-17):**
- Kuota GPU pulih (akun authuser=0, T4). Notebook v6 dijalankan ulang (seed 42, run kedua): val 90,9%, lab 94,7%, PlantDoc 44,4%, Tomato-Village test 90,5%; berkas run pertama (16 Nov) ternyata ikut terunduh ke Downloads (TFLite 4,54 MB, metrik di `ml-service/results/metrics_v6_prod_v2.json`). Selisih antar-run = varian pelatihan (GPU nondeterministik, satu seed).
- **Dipasang di produksi: run pertama** (val 91,3% lebih tinggi; dipilih berdasar validasi, bukan set uji): lab 95,8%, PlantDoc 51,4%, Tomato-Village 94,0% (dalam-sumber, terinflasi), kesepakatan argmax dengan Keras ≥ 99,5%. `label_map.json` v2: 10 label urutan sama dengan v1. `pytest` 26 lulus.
- **Peringatan jujur:** 9 foto asli milik user tidak bisa menjadi tolok ukur. 5 foto (3 Nov) adalah tanaman **cabai** (di luar cakupan model; v1 sempat menjawab yellow_leaf_curl 90%), 4 foto (10 Nov) tomat lapangan berdaun hijau dengan lubang bekas hama tanpa bercak jelas; v1 menjawab early/late blight 87–98%, v2 menjawab leaf_mold dengan keyakinan lebih rendah. Tidak ada label sebenarnya, jadi tidak diketahui model mana yang lebih benar. Bukti berlabel satu-satunya: PlantDoc (v2 51% vs sekitar 22% untuk model hanya-lab pada protokol sama).
- **Temuan:** model tidak punya penolakan "bukan daun tomat"; foto cabai tetap mendapat label penyakit tomat. Perlu ambang confidence atau kelas "bukan tomat" (butuh persetujuan karena mengubah kontrak). Rollback v1: `git revert` commit pemasangan v2.
- **Penolakan keyakinan rendah (2026-11-17, disetujui user):** `/api/diagnose` kini menolak (400) bila keyakinan tertinggi < 50% (`REJECT_CONFIDENCE`, `ml-service/app/cv/photo_quality.py`); tanpa perubahan field kontrak (web/app sudah menampilkan `detail`). Uji pada 164 foto Tomato-Village (tak dipakai training): 0 tertolak, akurasi 93,3%. Pada 9 foto milik user: menolak sebagian kecil saja (foto cabai berkeyakinan tinggi, mis. 99%, tetap lolos). Jadi ini penolakan "tidak yakin", bukan detektor non-tomat. Solusi penuh = kelas ke-11 "bukan tomat" (butuh retraining, mengubah label_map dan `disease_reference`).
- **Naskah dan PPT direvisi ke hasil fine-tuning (2026-11-17, disetujui user):** `Jurnal/Naskah JATI AgriVision v2.docx` dan `AgriVision_Kelompok19_v2.pptx` (tidak di-commit) kini memakai fine-tuning untuk E1–E3 (Tabel 5: A 23,9 / B 53,9 / C 22,1 / D 49,4% di PlantDoc; Tomato-Village uji 31,0 / 34,8 / 97,4 / 89,4%; Tabel 6 arsitektur 3 seed; Gambar 3 baru). Klaim "sumber lain dapat merugikan" dihapus. Versi lama (backbone beku) diarsipkan dengan akhiran "(arsip, hasil backbone beku)". Sisa isian manual penulis tetap di `Jurnal/Catatan revisi naskah v2.md`.

**Fase 9 — peringatan "hanya daun tomat" dan setup mandiri (2026-11-17):**
- Web (`web/app/(app)/upload/page.tsx`) dan app (`app/lib/features/upload/widgets/upload_tips_card.dart`) menampilkan peringatan netral (tanpa warna severity) di kartu tips unggah: hanya daun tomat, tanaman lain tidak didukung, foto berkeyakinan < 50% ditolak (commit `64d0d35`). Web otomatis ter-deploy; **APK di HP belum dibangun ulang**.
- Agar anggota kelompok bisa mencoba sendiri: `docker-compose.yml` + `docker/` (web dan ml-service; Dockerfile sengaja di luar `ml-service/` dan `web/` supaya Railway tidak beralih ke Dockerfile), `.env.example` di root, `ml-service/scripts/predict_local.py` (uji model tanpa Supabase), `database/migrations/005_storage_bucket_and_policies.sql` (bucket + kebijakan Storage untuk project baru), `docs/10-panduan-setup-mandiri.md`, `docs/11-dataset-dan-notebook.md`, serta pembaruan README dan `CLAUDE.md`. Build debug Flutter kini mengizinkan HTTP (`app/android/app/src/debug/AndroidManifest.xml`) agar bisa memanggil ml-service lokal; build release tetap HTTPS-only.
- **Yang diverifikasi (2026-11-17):** image ml-service dan web berhasil dibangun dan berjalan (`/api/health` → v2, CORS dari `http://localhost:3000` diizinkan, healthcheck "healthy", `/login` web 200); `schema.sql` + `005` dijalankan di Postgres Supabase kosong (`supabase/postgres:17.6.1.003`), aman diulang; perilaku diuji (profil otomatis `petani` walau metadata `admin_ppl`, ubah role dari client ditolak, unggah ke folder sendiri lolos dan ke folder orang lain ditolak, baca hanya milik sendiri); 28 tes offline lulus pada salinan tanpa `.env`; `flutter build apk --debug` berhasil dan manifest hasil gabungan memuat `usesCleartextTraffic`.
- **Belum diverifikasi:** alur penuh `docker compose up` terhadap project Supabase *sungguhan* milik orang lain (Auth/Storage cloud tidak bisa diuji di sini; SQL-nya sudah diuji pada Postgres lokal), serta aplikasi Flutter menembak ml-service lokal di emulator/HP. Isi `005` diturunkan dari kode dan aturan di docs/09, bukan disalin dari kebijakan produksi.

**Fase 10b — revisi dataset sesuai arahan dosen, notebook v8 (2026-11-27):**
- Arahan dosen: gabungkan PlantVillage, PlantDoc, Tomato-Village **per kelas** (kelas tanpa data tambahan tetap), tiap sumber punya porsi latih/uji, bandingkan skenario **lab saja vs gabungan**. Notebook `ml-service/agrivision_experiment_v8_skenario_dataset.ipynb`: 10 kelas, pembagian 70/10/20 per kelas per dataset (PlantVillage per daun), near-duplicate dibuang, gabung polos, 3 seed, resep Tabel 2 naskah.
- Hasil (rata-rata 3 seed, uji): lab saja — lab 95,53 / PlantDoc 26,29 / Tomato-Village 42,46; gabungan — 95,50 / 42,02 / 91,40. McNemar: Tomato-Village dan uji gabungan signifikan di 3/3 seed, PlantDoc 2/3, lab tidak konsisten. Model lab saja menolak semua daun sehat lapangan (recall Healthy 0%). Tabel lengkap di `hasil_v8.zip` (Downloads user, tidak di-commit). Angka ini menggantikan Tabel 1/5 naskah lama.

**Fase 11 — model diagnosis v8 + penyaring daun tomat v9.1 + potong foto (2026-11-27/28, branch `fitur/model-v8-penyaring-v9`, keputusan user):**
- **Diagnosis v8** menggantikan v2 (model gabungan seed 2, dipilih dari validasi) supaya aplikasi = naskah. `model_version` "v8".
- **Penyaring v9.1** (`app/ml/gate.py`): MobileNetV2 biner sebelum diagnosis; bukan daun tomat → 400. Run v9 pertama gagal syarat (tomat PlantDoc 47% diterima, 4 foto tomat asli ditolak: model belajar "foto kebun = bukan tomat"); v9.1 menambah `Voxel51/tomato-map` + 4 proyek Roboflow daun tomat dan bobot seimbang per sumber. Ambang notebook (0,04) meloloskan banyak cabai, jadi dipilih ulang dari skor validasi: **0,45** (uji: tomat 98,2%, cabai ditolak 91,9%, semua bukan-tomat 96,8%). Pada 9 foto asli user: 4/4 tomat diterima, 4/5 cabai ditolak.
- **Multi-crop** (`app/ml/crops.py`, foto utuh + 6 potongan) diuji: membantu foto tomat ramai tapi meloloskan potongan foto cabai (uji: cabai 86,7%) → ada di kode, **bawaan mati** (`GATE_MULTICROP=1` untuk menyalakan).
- **Potong foto** di web (`web/components/upload/CropPanel.tsx`) dan app (`app/lib/features/upload/crop_photo_screen.dart`, dart:ui tanpa paket baru): pengguna menggeser kotak ke satu daun atau memakai foto utuh. Web diuji di browser (tomat → halaman hasil, cabai → ditolak). **App belum di-build/diuji** (Flutter SDK tidak ada di mesin pengerjaan).
- **`REJECT_CONFIDENCE` 0,50 → 0,30** (keputusan user 2026-11-28): tugas menyaring bukan-tomat kini milik penyaring, jadi daun tomat yang membuat model ragu tetap didiagnosis dengan peringatan "model ragu … verifikasi ke PPL"; pesan penolakan diubah menjadi soal penyakit, bukan "daun tomat". App: foto yang ditolak (4xx) menawarkan "Pilih Foto Lain", bukan mengirim ulang.
- Tes: 42 tes offline (`test_gate.py` baru) + E2E terhadap Supabase lolos; lint/tsc web bersih.
- **CI 95% (2026-11-28, `ml-service/scripts/ci_hasil.py`; hasil mentah di `ml-service/results/v8/` dan `results/v9_1/`):** v8 bootstrap 10.000× atas foto uji, rata-rata 3 seed — PlantDoc lab saja 26,3% [20,0–32,9] vs gabungan 42,0% [35,7–48,4], selisih +15,7 [9,2–22,3]; Tomato-Village 42,5% [37,0–48,0] vs 91,4% [88,4–94,2], selisih +48,9 [43,0–54,8]; lab 95,5% vs 95,5%, selisih −0,03 [−0,5–0,4]. Penyaring v9.1 (Wilson): tomat diterima 98,2% [97,7–98,7] (PlantDoc 77,3% [69,7–83,4]); cabai ditolak 91,9% [89,8–93,6]; semua bukan-tomat 96,8% [96,1–97,4].
- **Kalibrasi skor kesehatan (2026-11-28, `scripts/kalibrasi_cv.py`, hasil per foto di `ml-service/results/kalibrasi_cv/`):** dengan 1.616 foto kebun berlabel Tomato-Village, ExG (dasar `health_score` lama) lemah memisahkan sehat vs sakit (AUC 0,799; median sehat 64 vs early blight 63), VARI kuat (AUC 0,947). `health_score` kini dari VARI dengan batas -0,13..0,22 (train+val) → data uji: sehat 88, early blight 72, late blight 29. Luas terdampak sudah baik (AUC 0,945; 95,5% sehat = ringan), batas severity 15/40% dipertahankan. Grafik tren lama di produksi memakai skala ExG, jadi bisa ada lompatan sekali saat model baru dipasang.
- **Uji foto sendiri:** `scripts/uji_foto_sendiri.py <folder>` — foto disusun per folder label (sehat, early_blight, …, tomat_lain, bukan_…); mencetak penerimaan penyaring, akurasi diagnosis per kelas (CI95 Wilson), dan skor kesehatan median.
- **Rekomendasi penanganan bersumber (2026-11-28, disetujui user, sudah di produksi):** 10 baris `disease_reference` ditulis ulang dari panduan teknis tomat Kementan–JICA (2024), UC IPM Tomato (Pub. 3470), UF/IFAS EDIS PP351 (target spot), dan penyuluhan universitas (leaf mold, septoria, tungau); tanpa angka dosis ("Sesuai label produk"); semua baris penyakit `is_verified=false` sampai dicek ahli (rencana: Klinik Tanaman, Dept. Proteksi Tanaman IPB). Sumber per baris: `docs/12-sumber-rekomendasi.md`. Diterapkan lewat API (`scripts/terapkan_rekomendasi.py`, cadangan JSON untuk rollback); `schema.sql` disamakan (termasuk deskripsi penyakit yang sebelumnya sudah berbeda di produksi). Berlaku untuk diagnosis baru; diagnosis lama menyimpan snapshot rekomendasinya sendiri.
- **Daun utama untuk luas terdampak & skor kesehatan (2026-11-28, disetujui user, `ml-service/app/cv/main_leaf.py`):** uji foto kebun asli (daun early blight, latar dedaunan) menghasilkan luas terdampak 7,5% "ringan" dan skor kesehatan 100, padahal bercaknya ±1/3 daun. Dua sebab: (1) penyebutnya semua piksel hijau di foto, termasuk daun-daun latar; (2) nekrosis yang terbuka ke tepi daun dibuang sebagai "non-daun" (keterbatasan yang sudah tercatat di `leaf_region.py`). Kini GrabCut (diinisialisasi dari piksel daun/bercak di tengah foto, tepi foto non-daun = latar, dijalankan pada ukuran 320 px) memisahkan daun utama; bercak dan skor kesehatan dihitung di daun itu saja, peringatan "objek non-daun" tidak lagi menghitung bagian daun utama. Bila gagal (mis. foto hitam-putih, tidak ada daun di tengah) → perilaku lama. Hasil: foto tadi 6,9% → 33,1% "sedang", skor kesehatan 100 → 75; Tomato-Village uji (maks. 60/kelas) AUC skor kesehatan 0,898 → 0,913, luas terdampak 0,920 → 0,925, daun sehat tetap ±3% (21/22 ringan); Mendeley lapangan: daun utama terpisah pada 36/40 (4 sisanya foto hitam-putih); waktu ±0,1–0,3 dtk/foto. Batas VARI kalibrasi tidak diubah (masker pada foto latar polos hampir sama). Tes baru `test_main_leaf_isolated_from_foliage_and_edge_necrosis_counted` (cara lama: 0,06%). Keterbatasan: tetap heuristik, belum dibandingkan dengan anotasi luas bercak oleh pakar; bercak kecil gelap (bacterial spot) masih sering tidak terdeteksi ambang HSV; foto satu tanaman penuh tetap diberi peringatan "bukan close-up".
- **Kulit tangan bukan bercak (2026-11-28, `skin_like_mask` di `app/cv/leaf_region.py`):** pada 3 foto kebun user (daun dipegang tangan), jari yang terjepit di antara anak daun terhitung bercak (dikelilingi daun, jadi lolos aturan "di luar wilayah daun"): luas terdampak daun yang tampak sehat 31,7% "sedang". Kulit jauh lebih kemerahan daripada bercak (Cr median 163–167, hue merah; bercak foto user + Tomato-Village Cr p95 ≤ 148, hue ≥ 17) → piksel Cr ≥ 150 + hue merah + V ≥ 80 dikeluarkan dari bercak dan dari bibit GrabCut. Foto itu: 13,2% → 4,8% (potongan daun), 21,5% → 8,7% (foto utuh); Tomato-Village tidak berubah (AUC luas terdampak 0,928). Tes `test_finger_enclosed_by_leaf_is_not_counted_as_lesion`. Masih terbuka: daun yang tersinar terik dan tangkai hijau-kekuningan (hue ±30–35) kadang ikut terhitung bercak karena batas atas hue lesi 35.

**Fase 12 — penyaring v9.2 + potongan dinilai di server (2026-11-29, branch `fitur/penyaring-v92`, disetujui user):**
- **Masalah:** foto daun tomat asli user ditolak penyaring pada 77% potongan acak (pucuk muda yang mirip daun cabai). Uji 656 foto daun tomat lapangan Mendeley (bukan data latih v9.1): v9.1 menolak **19%** foto utuh dan **28%** potongan, padahal di data ujinya sendiri menerima 98% — data uji v9.1 sesumber dengan data latih. Menurunkan ambang tidak cukup (95% tomat diterima → cabai ditolak tinggal 66%).
- **Keputusan user:** tidak ada tombol "saya yakin ini daun tomat" — model yang harus memutuskan; boleh menambah dataset publik; Mendeley `bpfd9cns5g` boleh separuh untuk latih; tidak bisa memotret sendiri; perubahan kontrak API boleh.
- **Notebook `agrivision_gate_v9_2_penyaring_tomat.ipynb`** (lihat docs/11): + 9 dataset Mendeley (CC BY 4.0), uji sumber baru, augmentasi meniru pengguna, MobileNetV2 + EfficientNetB0 + ensemble, ambang utama + ambang ragu. **Belum dijalankan** (menunggu user di Colab).
- **Server (sudah bisa dipakai dengan penyaring v9.1):** `crop_box` opsional di `/api/diagnose` — web/app mengunggah foto asli + kotak; penyaring = rata-rata foto utuh + potongan (Mendeley: potongan 28% → 18% ditolak), diagnosis = rata-rata probabilitas keduanya (kesamaan label potongan vs foto utuh 59% → 74%), CV pada potongan; zona ragu (`threshold_ragu`) diterima + peringatan; peringatan foto/potongan < 224 px; orientasi EXIF diterapkan (dulu foto utuh dari HP bisa dinilai terputar 90°). Ensemble dibaca dari `gate_config.json` ("models"). 68 tes offline + E2E (foto utuh & crop_box) lolos.
- **Web:** CropPanel mengirim kotak (bukan memotong di browser) + peringatan potongan/foto kecil. **App:** `CropPhotoScreen` mengembalikan foto asli + `CropBox`, diteruskan sampai `ml_service_client.dart` — **belum di-build/diuji** (Flutter SDK tidak ada di mesin pengerjaan).

