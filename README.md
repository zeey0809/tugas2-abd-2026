# Tugas 2: Data Product — Dashboard Analitik Interaktif

Template repositori tim untuk **Tugas 2** mata kuliah **Analisis Big Data** (S1 Teknik Informatika / Sistem Informasi).

---

## Informasi Umum

| Parameter | Keterangan |
|-----------|------------|
| **Tipe Tugas** | Kelompok (2–3 Mahasiswa) |
| **Diumumkan** | Pertemuan 8 (Phase 1); repositori dibagikan Pertemuan 9 |
| **Platform Pengumpulan** | GitHub (fork dari [`UMM-GURU/tugas2-abd-2026`](https://github.com/UMM-GURU/tugas2-abd-2026)) & Streamlit Community Cloud |
| **Bobot Penilaian** | 30% dari Nilai Akhir Mata Kuliah (Sub-CPMK 3 dan 4) |
| **Deadline Final** | Minggu 14 |

---

## Jenis Data

- Data **tabular** (CSV/Parquet), minimal >1 juta baris atau >500 MB, dengan kolom waktu dan kategori/wilayah.
- Data **teks** (ulasan, tweet, berita) boleh, asalkan tiap baris punya metadata (waktu, kategori/wilayah) dan dihitung per dokumen.
- Pemrosesan NLP (sentimen, topik, kata kunci) dilakukan **offline**; dashboard hanya membaca hasilnya dalam Parquet.
- Korpus teks murni tanpa metadata **tidak diterima**.

---

## Tahapan Milestone Pengerjaan (Incremental Milestones)

| Fase | Diberikan | Target Check-in | Deliverable Utama |
|------|:---------:|:---------------:|-------------------|
| **Phase 1: Pitch dan Architecture** | Pertemuan 8 | Pertemuan 10 | Pembentukan tim, fork repositori dan pengisian `identitas.md`, pengajuan proposal topik dan skema arsitektur data di `docs/architecture.md`. |
| **Phase 2: Data Pipeline dan Query Engine** | Pertemuan 10 | Pertemuan 11 | Integrasi DuckDB/Polars backend, skrip ekstraksi data dan caching efisien siap dihubungkan ke Streamlit. |
| **Phase 3: Streamlit UI dan Deploy** | Pertemuan 11 | Pertemuan 12 | Prototype dashboard live di Streamlit Community Cloud, CI hijau di GitHub Actions, pengujian interaktivitas widget dan chart Plotly. |
| **Final Release dan Presentasi** | Pertemuan 12 | Minggu 14 | Final deployment production, video presentasi 3–4 menit, penyelesaian laporan `README.md`. Tautan video dan dashboard di README paling lambat Minggu 14 (lihat **Video Presentasi**). Tidak ada presentasi di kelas. |

---

## Persiapan GitHub

### 1. Fork Repositori Tugas (oleh satu anggota)

Anggota yang berperan **Repo & Deploy Maintainer** melakukan fork repositori berikut ke akun GitHub-nya. Di repo milik akun pribadi, hanya pemilik yang bisa mengatur *Settings* (branch protection, GitHub Actions), jadi pemilik fork sebaiknya sekaligus Maintainer:

https://github.com/UMM-GURU/tugas2-abd-2026

1. Login ke GitHub dan buka repositori di atas.
2. Klik tombol **Fork** di pojok kanan atas.
3. Hasil fork akan berada di `https://github.com/USERNAME-MAINTAINER/tugas2-abd-2026`.

### 2. Tambahkan Anggota Lain sebagai Collaborator

Pada repositori hasil fork, buka **Settings → Collaborators → Add people**, lalu undang akun GitHub anggota lain. Setiap anggota wajib menerima undangan tersebut agar dapat melakukan push.

### 3. Clone Repositori

Setiap anggota melakukan clone repositori hasil fork milik ketua:

```bash
git clone https://github.com/USERNAME-MAINTAINER/tugas2-abd-2026.git
cd tugas2-abd-2026
```

### 4. Isi `identitas.md`

Isi nama, NIM, dan akun GitHub seluruh anggota pada file [`identitas.md`](identitas.md), lalu commit dan push sebagai commit pertama kelompok:

```bash
git add identitas.md
git commit -m "Isi identitas kelompok"
git push origin main
```

Kontribusi setiap anggota dinilai dari riwayat commit, jadi pastikan akun GitHub yang dicantumkan sama dengan akun yang digunakan untuk commit.

---

## Anggota Kelompok dan Peran

Identitas lengkap (nama, NIM, akun GitHub, peran) dicantumkan di [`identitas.md`](identitas.md). Setiap anggota memegang **satu peran**, dan peran itulah dasar nilai perorangan (lihat [Penilaian](#penilaian)).

| No | Nama | Peran | Wilayah Kerja Utama |
|:--:|------|-------|---------------------|
| 1 | Nurul Istiqomah ([@zeey0809](https://github.com/zeey0809)) | **Repo & Deploy Maintainer** | `.github/`, `Dockerfile`, `requirements.txt`, `README.md`, pengaturan repo dan Streamlit Community Cloud |
| 2 | Elvira Dwi Irianty Woretma ([@Elviradwi110](https://github.com/Elviradwi110)) | **Data Backend** | `src/`, `tests/`, `data/README.md`, dataset di HuggingFace Datasets |
| 3 | Anisa Nabila Zahwa ([@anisanabilazh](https://github.com/anisanabilazh)) | **Aplikasi Frontend** | `app.py`, `pages/` (jika ada), `.streamlit/config.toml` |

Kelompok 2 orang: salah satu anggota merangkap **Repo & Deploy Maintainer**.

---

## Tautan Produk Data

- **Live Dashboard (Streamlit Community Cloud):** https://cuaca-indonesia-abd.streamlit.app/
- **Dataset Olahan (HuggingFace Datasets):** https://huggingface.co/datasets/nurul2604/cuaca-indonesia
- **Video Presentasi (3–4 Menit):** https://drive.google.com/drive/folders/1iab5HYim0qUY0Q2u57sXeXZldMUvdVJS?usp=sharing

---

## Prasyarat dan Menjalankan Dashboard Secara Lokal

### 1. Menjalankan Langsung dengan Python (Lokal)
```bash
pip install -r requirements.txt
streamlit run app.py
```
Akses dashboard di browser melalui: `http://localhost:8501`

### 2. Menjalankan di Lingkungan Docker (bukti reprodusibilitas)
```bash
docker build -t bigdata-dashboard .
docker run -p 8501:8501 bigdata-dashboard
```

---

## Deploy dan CI/CD

Langkah lengkap ada di **[`docs/tutorial_deploy.md`](docs/tutorial_deploy.md)**. Ringkasnya:

```text
branch fitur ──PR──▶ GitHub Actions (lint + test) ──lolos + review──▶ merge ke main ──▶ Streamlit Community Cloud deploy otomatis
                                                                                          │
                                         dataset olahan (Parquet) di HuggingFace Datasets ┘  dibaca lewat hf://
```

Streamlit Community Cloud **tidak memakai Docker**: environment dibangun dari `requirements.txt` (dan `packages.txt` untuk paket sistem). `Dockerfile` tetap dipertahankan untuk menjalankan dashboard secara lokal dan dinilai sebagai bukti reprodusibilitas.

---

## Struktur Folder Repositori

```text
.
├── .github/
│   ├── scripts/
│   │   └── bangunkan_app.py     # Membuka dashboard agar tidak tidur (dipakai jaga_app_aktif.yml)
│   └── workflows/
│       ├── lint_check.yml       # CI GitHub Actions: compile, lint, test
│       └── jaga_app_aktif.yml   # Cron setiap 6 jam: jaga dashboard Streamlit tetap aktif
├── data/
│   └── README.md                # Petunjuk pengunduhan dataset besar
├── docs/
│   ├── architecture.md          # Dokumen Pitch & Arsitektur Data Product (Phase 1)
│   └── tutorial_deploy.md       # Tutorial deploy & CI/CD (Phase 3)
├── src/
│   └── queries.py               # Modul kueri DuckDB dan transformasi Polars
├── tests/
│   └── test_queries.py          # Test otomatis (pytest), dijalankan CI
├── app.py                       # Skrip utama aplikasi Streamlit
├── Dockerfile                   # Container untuk menjalankan lokal (bukan untuk deploy)
├── identitas.md                 # Nama, NIM, akun GitHub, dan peran anggota
├── requirements.txt             # Daftar pustaka Python (juga dipakai Streamlit Community Cloud)
└── README.md                    # Laporan utama proyek tim
```

---

## Query Engine & Optimasi

Penanggung jawab: Elvira Dwi Irianty Woretma (Data Backend). Kode: [`src/queries.py`](src/queries.py),
[`src/utils.py`](src/utils.py). Daftar fungsi untuk `app.py`: [`docs/queries.md`](docs/queries.md).

### Cara kerja

- **DuckDB membaca file Parquet langsung** lewat view `cuaca`, tanpa memuat 1,66 juta baris ke memori.
  Hanya kolom yang disebut di kueri yang dibaca (*column pruning*), dan filter tahun diterapkan saat membaca
  (*predicate pushdown*).
- **Hanya hasil agregasi yang dikirim ke dashboard.** Contohnya, tren bulanan berisi 60 baris dan peta berisi
  38 baris. Tabel detail dibatasi maksimal 10.000 baris.
- **Semua filter sidebar** (wilayah, kota, rentang tanggal, kategori cuaca) dikumpulkan dalam satu objek
  `FilterCuaca` dan dikirim ke DuckDB sebagai **parameter (`?`)**, bukan ditempel ke teks SQL.
- **Teknik SQL analitik** yang dipakai: `SUMMARIZE` (profil data), agregasi per hari/bulan/tahun,
  window function `RANK() OVER` (peringkat kota per bulan) dan `SUM() OVER` (hujan kumulatif),
  `quantile_cont` (ambang persentil ke-99), serta z-score terhadap kondisi normal per kota, bulan, dan jam.
- **Transformasi Polars** pada hasil kueri: moving average, *lag* (perbandingan dengan tahun lalu),
  dan *pivot* untuk heatmap jam × bulan.
- **Data dibatasi ke 2021–2025 waktu lokal.** Data diambil per jam dalam UTC, sehingga 294 baris terakhir
  jatuh ke 1 Januari 2026 waktu lokal. Baris ini disaring di view `cuaca`, sehingga yang dianalisis
  1.665.018 baris.
- **Dataset diunduh otomatis** dari HuggingFace Datasets jika file belum ada (dipakai di Streamlit
  Community Cloud, yang tidak menjalankan Dockerfile). Lihat [`data/README.md`](data/README.md).

### Strategi caching

| Lapisan | Dipakai untuk | Efek |
|---------|---------------|------|
| `@st.cache_resource` | Koneksi DuckDB (`get_koneksi`) | Dibuat sekali (±50 ms), lalu dipakai ulang semua pengguna (±0,09 ms) |
| `@st.cache_data(ttl=3600)` | Setiap fungsi kueri | Hasil kueri dengan filter yang sama diambil dari memori selama 1 jam |

### Hasil uji kecepatan: sebelum vs sesudah caching

Diukur dengan [`benchmark_caching.py`](benchmark_caching.py), filter **semua data (2021–2025)**,
median dari 5 kali pengukuran. Laporan lengkap (termasuk filter Jawa 2024):
[`docs/benchmark_caching.md`](docs/benchmark_caching.md).

| Fungsi | Bagian dashboard | Tanpa cache (ms) | Dengan cache (ms) |
|--------|------------------|-----------------:|------------------:|
| `kpi_ringkasan` | Header KPI | 98,2 | 0,48 |
| `tren_temporal` (harian) | Tab 1 | 49,7 | 0,68 |
| `distribusi_per_provinsi` | Tab 2 | 94,0 | 0,77 |
| `heatmap_jam_bulan` | Tab 2 | 35,0 | 0,74 |
| `kejadian_ekstrem` | Tab 2 | 173,0 | 0,65 |
| `ringkasan_per_kota` | Tab 3 | 71,3 | 0,64 |
| `data_detail` (10.000 baris) | Tab 4 | 635,5 | 3,59 |
| `ringkasan_harian` (CSV) | Tab 4 | 202,6 | 21,04 |
| **Total** | | **1.359,3** | **28,6** |

Dengan cache, semua kueri dashboard selesai sekitar **48× lebih cepat**. Interaksi berulang (pindah tab,
kembali ke filter sebelumnya, atau pengguna lain dengan filter yang sama) terasa instan.

### Perbaikan kueri lambat saat pengujian

Saat pengujian integrasi dengan dashboard, dua fungsi butuh hampir 1 detik tanpa cache. Penyebabnya
bukan kueri DuckDB, melainkan cara hasil kueri dipindahkan ke Polars (`fetchall()` mengubah data baris
per baris menjadi objek Python). Hasil kueri kemudian dipindahkan lewat **Apache Arrow** (format kolom):

| Fungsi | Sebelum (ms) | Sesudah (ms) |
|--------|-------------:|-------------:|
| `ringkasan_harian` (±69 ribu baris) | 962 | 203 |
| `data_detail` (10.000 baris) | 811 | 636 |

`data_detail` tetap sekitar 0,6 detik karena harus mengurutkan seluruh 1,66 juta baris untuk mengambil
10.000 baris pertama. Waktu ini hanya terjadi sekali per jam untuk tampilan tanpa filter (setelah itu
dari cache), dan turun ke ±54 ms begitu ada filter, sehingga tidak dioptimalkan lebih lanjut.

### Optimasi partisi Parquet

Diukur dengan [`benchmark_partisi.py`](benchmark_partisi.py); laporan lengkap:
[`docs/benchmark_partisi.md`](docs/benchmark_partisi.md). Tiga sumber dibandingkan supaya efeknya terpisah:

| Sumber | Ukuran | Hasil |
|--------|-------:|-------|
| A. File asli (dibuat Polars) | 25,7 MB | pembanding |
| B. File tunggal ditulis ulang DuckDB | 15,4 MB | rata-rata **35% lebih cepat** dari A |
| C. Partisi per tahun (ditulis DuckDB) | 14,0 MB | rata-rata 6% **lebih lambat** dari B untuk kueri berfilter tahun, dan 32% lebih lambat tanpa filter |

Kesimpulan: pada dataset 25,7 MB, partisi per tahun **tidak mempercepat** kueri, karena DuckDB sudah bisa
melewati data tahun yang tidak diminta lewat statistik min/max kolom `tahun`, sedangkan partisi menambah
jumlah file yang harus dibuka. Deployment tetap memakai **file tunggal**.

### Pengujian

Folder [`tests/`](tests/) berisi **32 tes `pytest`** untuk semua fungsi di `src/queries.py` dan
`src/utils.py`. Tes memakai dataset tiruan kecil dengan skema yang sama (dibuat otomatis di
`tests/conftest.py`), sehingga bisa berjalan di GitHub Actions tanpa file Parquet asli. Hasil kueri
dibandingkan dengan perhitungan langsung ke file Parquet, jadi tes memeriksa kebenaran angka, bukan
hanya "tidak error".

```bash
python -m pytest -q
```

---

## Insight Utama

Angka di bawah dihitung dengan DuckDB dari seluruh 1.665.018 baris data (2021–2025) dan dapat dilihat di dashboard tanpa filter. Curah hujan dinyatakan sebagai rata-rata per kota per tahun.

| Wilayah | Suhu rata-rata (°C) | Curah hujan (mm/kota/tahun) |
|---|---:|---:|
| Sulawesi | 26,8 | 2.689 |
| Maluku | 26,7 | 3.621 |
| Bali & Nusa Tenggara | 26,5 | 1.876 |
| Sumatera | 26,4 | 3.110 |
| Jawa | 26,3 | 2.262 |
| Kalimantan | 26,3 | 3.886 |
| Papua | 25,1 | 3.526 |

1. **Kalimantan adalah wilayah terbasah**, dengan rata-rata 3.886 mm hujan per kota per tahun. Angka ini lebih dari dua kali lipat Bali & Nusa Tenggara (1.876 mm), wilayah terkering. Perbedaan ini terlihat di peta wilayah dan grafik curah hujan.
2. **Perbedaan antarwilayah lebih besar pada hujan daripada suhu.** Di luar Papua, suhu rata-rata enam wilayah hanya berselisih 0,5 °C (26,3–26,8 °C), sedangkan curah hujannya berselisih 2,1 kali lipat (1.876–3.886 mm). Jadi, untuk perencanaan, pola hujan lebih menentukan perbedaan antarwilayah daripada suhu.
3. **Papua adalah wilayah paling sejuk**, dengan rata-rata 25,1 °C, sekitar 1,7 °C di bawah Sulawesi (26,8 °C). Penyebab utamanya adalah Wamena (Papua Pegunungan) yang berada di dataran tinggi, sehingga menurunkan rata-rata wilayah. Ini terlihat di box plot distribusi suhu per provinsi.
4. **Jawa termasuk wilayah kering**, dengan 2.262 mm per kota per tahun, terendah kedua setelah Bali & Nusa Tenggara dan sekitar 42% lebih rendah daripada Kalimantan. Untuk pulau dengan penduduk terpadat, hal ini relevan bagi perencanaan cadangan air saat musim kemarau.
5. **Indonesia timur bagian utara sangat basah.** Maluku (3.621 mm) dan Papua (3.526 mm) menempati peringkat kedua dan ketiga terbasah, berbanding terbalik dengan tetangganya di selatan, Bali & Nusa Tenggara. Artinya, letak lintang dan posisi terhadap angin muson lebih berpengaruh daripada sekadar "barat vs timur".

---

## Etika Data dan UU PDP

**Apakah dataset memuat data pribadi?** Tidak. Dataset berisi pengukuran cuaca per jam (suhu, kelembapan, curah hujan, angin, tutupan awan, tekanan udara) di 38 titik koordinat ibu kota provinsi. Tidak ada nama, NIK, alamat, nomor telepon, lokasi perangkat, atau informasi lain tentang orang perseorangan. Menurut UU No. 27 Tahun 2022 tentang Pelindungan Data Pribadi, data pribadi adalah data tentang orang perseorangan yang teridentifikasi atau dapat diidentifikasi. Data cuaca per kota tidak termasuk kategori tersebut, dan tidak dapat digabungkan untuk mengidentifikasi seseorang.

**Risiko yang tetap ada dan cara kami menanganinya:**

| Risiko | Penanganan |
|---|---|
| Pengguna mengira angka di dashboard adalah pengukuran resmi BMKG | Sumber data (reanalisis ERA5 dari Open-Meteo, resolusi grid sekitar 25 km) dicantumkan di README dan `data/README.md`, bukan diklaim sebagai data stasiun |
| Kesimpulan berlebihan untuk satu provinsi, padahal datanya hanya dari ibu kota | Setiap titik diberi label nama kota, dan keterbatasan ini dijelaskan di dokumentasi data |
| Pelanggaran lisensi data | Data Open-Meteo berlisensi CC BY 4.0; atribusi ke Open-Meteo dicantumkan, dan API gratis dipakai untuk keperluan non-komersial (pendidikan) |
| Data pengunjung dashboard | Dashboard tidak meminta login, tidak menyimpan input pengguna, dan tidak mengumpulkan data pribadi pengunjung |
| Kebocoran kredensial | Tidak ada token atau kata sandi di repositori; dataset publik dibaca tanpa autentikasi |

**Keterbatasan analisis:** data berupa hasil model reanalisis, bukan alat ukur langsung; hanya mencakup 38 ibu kota provinsi, sehingga tidak mewakili seluruh wilayah tiap provinsi; dan periode lima tahun (2021–2025) belum cukup untuk menyimpulkan tren perubahan iklim jangka panjang.

---

## Penilaian

Tugas 2 menghasilkan **dua nilai per mahasiswa**: **Sub-CPMK 3** (analitik skala besar, model, dan evaluasi) dan **Sub-CPMK 4** (data app, deployment, Docker, dan etika data). Setiap nilai dihitung dari tiga komponen:

| Komponen | Bobot | Dinilai dari |
|----------|:-----:|--------------|
| **Produk tim** | 40% | Sama untuk semua anggota |
| **Peran perorangan** | 50% | Rubrik sesuai peran di `identitas.md`, hanya dari commit dan PR milik sendiri |
| **Pemahaman perorangan** | 10% | Penjelasan Anda sendiri di video tentang bagian yang Anda kerjakan |

Setiap kriteria dimulai dari 100 dan dikurangi dengan alasan tertulis, seperti Tugas 1. Bobot di tabel berikut adalah bobot di dalam Sub-CPMK yang sama.

### Produk Tim (40%)

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Skala data | 3 | 50% | Dataset > 1 juta baris atau > 500 MB, terverifikasi lewat tautan HF Datasets |
| Relevansi & insight | 3 | 50% | `docs/architecture.md` terisi; minimal 5 butir di bagian **Insight Utama** |
| Dashboard live & berfungsi | 4 | 40% | URL `*.streamlit.app` di README bisa dibuka; semua filter dan grafik berjalan saat dicoba dosen di masa penilaian |
| Video presentasi & demo | 4 | 35% | Video 3–4 menit sesuai isi wajib di bagian **Video Presentasi** di bawah |
| Etika data & UU PDP | 4 | 25% | Bagian **Etika Data dan UU PDP** di README: risiko data pribadi dan cara melindunginya |

### Video Presentasi

Presentasi kelompok **seluruhnya berupa video rekaman** berdurasi **3–4 menit**; tidak ada presentasi di kelas. Unggah ke YouTube (boleh *unlisted*) atau Google Drive yang bisa dibuka siapa saja, lalu cantumkan tautannya di **Tautan Produk Data**. Setiap anggota **tampil dan bersuara** menjelaskan bagian perannya sendiri; penjelasan ini menjadi nilai **Pemahaman perorangan** (anggota yang tidak tampil mendapat 0).

| Perkiraan waktu | Segmen | Penyaji | Wajib terlihat |
|---|---|---|---|
| 0:00–0:20 | Pembuka | bebas | Kelompok dan anggota, pertanyaan bisnis, sumber dan skala data (jumlah baris, ukuran) |
| 0:20–1:00 | Pipeline data | Data Backend | Alur data mentah → Parquet → HF Datasets, contoh query DuckDB, model dan metrik evaluasi (jika ada) |
| 1:00–2:30 | Demo dashboard | Aplikasi Frontend | Dibuka dari URL `*.streamlit.app` (bukan localhost), memakai filter, KPI dan grafik, **2–3 insight utama beserta angkanya** |
| 2:30–3:10 | Repo dan deploy | Maintainer | PR yang di-review, CI hijau, proteksi `main`, redeploy otomatis setelah merge, cron keep-alive, rilis `v1.0` |
| 3:10–3:40 | Etika dan penutup | bebas | Risiko data pribadi dan UU PDP, keterbatasan analisis, kesimpulan |

Nilai video dimulai dari 100 dan dikurangi:

| Temuan | Pengurangan |
|---|---|
| Durasi di luar 3:00–4:15 | −10 |
| Segmen wajib tidak ada | −10 per segmen |
| Demo dari localhost, bukan URL Streamlit Cloud | −15 |
| Insight hanya membaca grafik, tanpa angka dan maknanya | −10 |
| Suara atau tampilan tidak jelas | −5 |
| Tautan tidak ada atau tidak bisa dibuka | nilai video 0 |

Kelompok dengan anggota kurang dari tiga tetap menyajikan semua segmen.

**Dashboard harus tetap live** sampai nilai diumumkan: dosen membuka URL dan mencoba filter serta grafik sendiri (Langkah 8 tutorial menjaga aplikasi tidak tidur).

### Rubrik Peran (50%)

Bukti diambil dari **commit dan pull request akun GitHub Anda sendiri**: baris yang Anda tulis (dilihat dengan `git blame`) di wilayah peran Anda. Pekerjaan anggota lain di wilayah peran Anda tidak dihitung untuk Anda; membantu peran lain boleh, tetapi tidak menggantikan pekerjaan di peran sendiri.

**Data Backend** — wilayah: `src/`, `tests/`, `scripts/`, `notebooks/`, `data/README.md`

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Pipeline data skala besar | 3 | 40% | Skrip unduh dan pembersihan yang bisa dijalankan ulang; DuckDB/Polars (bukan Pandas); pemrosesan out-of-core; output Parquet; data besar tidak di-commit |
| Analitik lanjutan & evaluasi model | 3 | 35% | Minimal satu analitik lanjutan (ML, NLP/sentimen, forecasting, clustering, atau deteksi anomali) dengan data latih/uji, metrik evaluasi (F1, RMSE, AUC, dll.), dan strategi hemat memori |
| Kualitas data & test | 3 | 25% | Aturan validasi dan penanganan null/duplikat; minimal 3 test sendiri di `tests/` |
| Query engine untuk dashboard | 4 | 60% | `src/queries.py` dipakai `app.py`: kueri berparameter (`?`), agregasi di DuckDB, data dibaca dari HF Datasets (`hf://`) |
| Dokumentasi & publikasi data | 4 | 40% | `data/README.md` diisi sendiri; Parquet olahan dipublikasikan di HuggingFace Datasets |

**Aplikasi Frontend** — wilayah: `app.py`, `pages/`, `.streamlit/config.toml`

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Analisis & narasi insight | 3 | 100% | Minimal 5 narasi insight di dashboard yang menjelaskan grafik dan hasil model |
| Interaktivitas | 4 | 30% | Minimal 3 widget filter; hasil kosong ditangani dengan pesan, bukan error |
| Visualisasi | 4 | 35% | Minimal 6 grafik Plotly/Altair, minimal 3 jenis, dengan judul dan label sumbu |
| Performa & caching | 4 | 20% | `@st.cache_data`/`@st.cache_resource`; data mentah tidak dibaca langsung di aplikasi |
| Tata letak & KPI | 4 | 15% | Kartu KPI (`st.metric`), tab/kolom, filter di sidebar |

**Repo & Deploy Maintainer** — wilayah: `.github/`, `Dockerfile`, `requirements.txt`, `packages.txt`, `README.md`

| Kriteria | Sub-CPMK | Bobot | Yang dinilai |
|----------|:--------:|:-----:|--------------|
| Reprodusibilitas & pengujian otomatis | 3 | 100% | `requirements.txt` dengan versi; CI menjalankan `pytest` dan hijau di `main`; README menjelaskan cara menjalankan |
| Alur kerja Git & pull request | 4 | 35% | Branch protection + status check wajib di `main`; minimal 5 PR di-merge, mayoritas di-review anggota lain; pesan commit bermakna |
| Deploy & Docker | 4 | 40% | Aplikasi live dari `main` di Streamlit Community Cloud; tidak ada token/rahasia di repo; `Dockerfile` menjalankan Streamlit |
| Dokumentasi & rilis | 4 | 25% | README tanpa isian template, AI disclosure terisi, rilis/tag `v1.0` |

Kelompok 2 orang: anggota yang merangkap Maintainer dinilai dengan rata-rata rubrik kedua perannya. Mahasiswa yang mengerjakan sendiri memegang ketiga peran.

### Aturan Kontribusi

- Anggota **tanpa commit sendiri** di wilayah perannya mendapat nilai peran 0.
- Kerjakan bertahap: commit sendiri yang hanya tersebar di kurang dari 3 hari mengurangi nilai peran 10 poin.
- Akun GitHub di `identitas.md` harus sama dengan akun yang dipakai untuk commit, karena kontribusi dihitung dari riwayat commit. Pastikan email commit terhubung ke akun GitHub (*Settings → Emails*).
- Baris `identitas.md` yang belum diisi nama dan NIM mengurangi 10 poin di tiap Sub-CPMK.

---

## Pernyataan Penggunaan AI (AI Disclosure Statement)

Wajib diisi oleh seluruh kelompok:
- **Apakah menggunakan AI (ChatGPT / Claude / GitHub Copilot / LLM lain)?** Ya
- **Jika Ya, sebutkan alat yang digunakan:** Claude (Anthropic) dan Gemini (Google)
- **Komponen mana yang dibantu AI:** draf skrip ekstraksi data `src/extract.py`, isi awal `docs/architecture.md` dan `data/README.md`, penyesuaian `Dockerfile` dan perbaikan `lint_check.yml`, desain tema dashboard (globe 3D, animasi hujan, kartu kaca), panduan alur kerja Git dan Pull Request, serta penulisan bagian README (insight, etika data). Semua keluaran AI diperiksa, dijalankan, dan diuji ulang oleh anggota tim sebelum di-commit.
- **Komitmen Tim:** Seluruh anggota tim memahami sepenuhnya kode yang diserahkan dan bertanggung jawab penuh atas integritas serta fungsionalitas aplikasi saat evaluasi/presentasi.
