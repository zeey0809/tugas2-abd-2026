# Dokumen Arsitektur & Pitch Proposal Produk Data (Phase 1)

**Mata Kuliah:** Analisis Big Data  
**Target Check-in:** Pertemuan 10 (Diumumkan Pertemuan 8, repositori dibagikan Pertemuan 9)  
**Nama Tim:** suka - suka  
**Topik / Judul Produk Data:** CuacaNusa — Dashboard Analitik Cuaca Per Jam 38 Ibu Kota Provinsi Indonesia (2021–2025)

---

## 1. Problem Statement & Sasaran Pengguna (The Pitch)

### 1.1 Latar Belakang Masalah
Indonesia adalah negara kepulauan yang membentang di tiga zona waktu dengan kondisi cuaca yang sangat beragam antarwilayah. Bencana hidrometeorologi seperti banjir, tanah longsor, cuaca ekstrem, dan gelombang panas termasuk jenis bencana yang paling sering terjadi, sehingga pemahaman pola cuaca jangka panjang menjadi penting untuk perencanaan dan mitigasi.

Masalahnya, data cuaca historis per jam berukuran sangat besar (jutaan baris) dan umumnya hanya tersedia dalam bentuk file mentah atau API. Analis dan pengambil keputusan sulit menjawab pertanyaan sederhana seperti *"Kota mana yang paling sering mengalami hujan lebat?"*, *"Jam berapa curah hujan biasanya memuncak di Jakarta?"*, atau *"Apakah suhu maksimum di Kalimantan meningkat dari tahun ke tahun?"* tanpa kemampuan pemrograman.

Karena itu, data ini perlu disajikan dalam dashboard interaktif yang dapat difilter berdasarkan wilayah, waktu, dan variabel cuaca, dengan respons cepat meskipun data yang diolah lebih dari 1,6 juta baris.

### 1.2 Target Pengguna (Target Audience)
- **Analis kebencanaan daerah (BPBD)**: memantau frekuensi hujan lebat dan cuaca ekstrem per provinsi untuk perencanaan mitigasi.
- **Perencana daerah dan dinas terkait (pertanian, perhubungan, pariwisata)**: memahami pola musiman untuk menentukan jadwal tanam, operasional transportasi, atau musim kunjungan wisata.
- **Mahasiswa dan peneliti**: menelusuri data iklim historis tanpa harus menulis kode.
- **Masyarakat umum**: membandingkan kondisi cuaca antar kota, misalnya sebelum pindah kerja atau bepergian.

### 1.3 Nilai Tambah & Wawasan Utama
Setelah menggunakan dashboard, pengguna dapat:
1. **Membandingkan iklim antarwilayah**: kota terpanas, terlembap, dan dengan curah hujan tertinggi.
2. **Mengenali pola musiman dan harian**: bulan puncak musim hujan per provinsi dan jam-jam rawan hujan lebat.
3. **Mendeteksi kejadian ekstrem**: suhu atau curah hujan yang menyimpang jauh dari kondisi normal (anomali).
4. **Melihat tren jangka panjang**: perubahan suhu rata-rata dan total curah hujan tahunan selama 2021–2025.
5. **Mengunduh ringkasan data** yang sudah difilter untuk laporan atau analisis lanjutan.

---

## 2. Sumber Dataset & Skala Data

| Parameter | Keterangan |
|-----------|------------|
| **Nama Dataset** | Data Cuaca Per Jam 38 Ibu Kota Provinsi Indonesia — Open-Meteo Historical Weather API (reanalisis ERA5) |
| **Sumber Resmi** | https://open-meteo.com/en/docs/historical-weather-api (lisensi CC BY 4.0) |
| **Format Awal** | JSON API, dikonversi menjadi Parquet (kompresi zstd) |
| **Ukuran Data** | 1.665.312 baris (38 kota × 43.824 jam) × 22 kolom |
| **Dimensi Waktu / Temporal** | 1 Januari 2021 – 31 Desember 2025, frekuensi per jam, tersedia dalam UTC dan waktu lokal (WIB/WITA/WIT) |
| **Fitur / Kolom Kunci** | `waktu_lokal`, `provinsi`, `kota`, `wilayah`, `lat`, `lon`, `suhu_c`, `suhu_terasa_c`, `kelembapan_pct`, `curah_hujan_mm`, `tutupan_awan_pct`, `tekanan_hpa`, `kecepatan_angin_kmh`, `hembusan_angin_kmh`, `kategori_cuaca` |

Skema kolom lengkap tersedia di [`data/README.md`](../data/README.md).

---

## 3. Diagram Arsitektur Data & Aliran Informasi

```mermaid
flowchart TD
    A[Open-Meteo Historical API<br/>38 kota × 5 tahun] -->|src/extract.py<br/>unduh per kota per tahun| B[data/raw/*.parquet<br/>cache mentah 190 file]
    B -->|Polars: rename, konversi waktu,<br/>kategori cuaca, hapus duplikat| C[data/cuaca_indonesia.parquet<br/>1,66 juta baris]
    C -->|upload| D[HuggingFace Datasets<br/>penyimpanan dataset]
    D -->|diunduh saat build Docker| E[DuckDB In-Process Analytics Engine<br/>src/queries.py]
    E -->|Filter & Agregasi Cepat| F[Polars Transformation<br/>moving average, anomali, pivot]
    F -->|Hasil Ringkas Terstruktur| G[Streamlit Caching Layer<br/>@st.cache_data / @st.cache_resource]
    G --> H[Interactive UI Controls<br/>Sidebar Widgets & Date Pickers]
    H --> I[Plotly Charts & Peta]
    I --> J[HuggingFace Spaces<br/>Docker Live Web App]
```

**Penjelasan alur:**
1. **Ekstraksi**: `src/extract.py` mengambil data cuaca per jam dari API untuk setiap kota dan tahun, lalu menyimpannya sebagai cache di `data/raw/`. Skrip dapat dilanjutkan jika terhenti.
2. **Transformasi**: Polars menggabungkan seluruh file mentah, mengganti nama kolom ke bahasa Indonesia, menambahkan waktu lokal dan kolom turunan (tahun, bulan, jam, kategori cuaca), lalu menyimpan hasilnya sebagai satu file Parquet.
3. **Penyimpanan**: file Parquet diunggah ke HuggingFace Datasets karena terlalu besar untuk GitHub.
4. **Kueri**: DuckDB membaca file Parquet secara langsung dan hanya memuat kolom serta baris yang dibutuhkan.
5. **Penyajian**: hasil agregasi di-cache oleh Streamlit, lalu divisualisasikan dengan Plotly dan di-deploy ke HuggingFace Spaces menggunakan Docker.

---

## 4. Rencana Pemrosesan Data & Strategi Caching

### 4.1 Peran DuckDB (SQL Engine)
- **Cara membaca data**: DuckDB membaca `cuaca_indonesia.parquet` secara langsung tanpa memuat seluruh file ke memori. Hanya kolom yang disebut di kueri yang dibaca (*column pruning*), dan filter tahun/provinsi diterapkan saat membaca (*predicate pushdown*).
- **Operasi analitik yang didelegasikan ke DuckDB**:
  - `SUMMARIZE` untuk profil statistik awal dataset (min, max, rata-rata, jumlah null).
  - Agregasi harian, bulanan, dan tahunan per provinsi/wilayah: rata-rata suhu, total curah hujan, jumlah jam hujan lebat.
  - Window function: peringkat kota terpanas atau terbasah per bulan (`RANK() OVER`), total curah hujan kumulatif per tahun (`SUM() OVER`).
  - Persentil (`quantile_cont`) untuk menentukan ambang batas kejadian ekstrem, misalnya curah hujan di atas persentil ke-99.
- **Optimasi partisi**: jika diperlukan, data dapat dipartisi per tahun (`tahun=2021/`, `tahun=2022/`, …) agar kueri dengan filter rentang tahun hanya membaca partisi yang relevan.

### 4.2 Peran Polars (Transformasi Data)
- **Pipeline ekstraksi**: menggabungkan 190 file mentah, konversi tipe data dan waktu, pembuatan kolom turunan, pembersihan null dan duplikat (dijalankan sekali di `src/extract.py`).
- **Transformasi untuk dashboard** (dijalankan pada hasil kueri DuckDB yang sudah diringkas):
  - *Moving average* 24 jam dan 7 hari untuk menghaluskan tren suhu.
  - Fitur *lag* untuk membandingkan nilai dengan periode sebelumnya (misalnya tahun lalu di bulan yang sama).
  - Skor anomali (*z-score*) terhadap kondisi normal per kota, bulan, dan jam.
  - *Pivoting* untuk heatmap jam × bulan (pola harian dan musiman).

### 4.3 Strategi Optimasi Memori & Caching Streamlit
- **`@st.cache_resource`** untuk koneksi DuckDB, sehingga koneksi dibuat sekali dan dipakai ulang oleh semua pengguna.
- **`@st.cache_data(ttl=3600)`** pada setiap fungsi kueri berat. Jika pengguna kembali ke kombinasi filter yang sama, hasil diambil dari cache tanpa menjalankan kueri ulang.
- **Hanya hasil agregasi yang dikirim ke UI**, bukan 1,6 juta baris mentah. Contohnya, tren bulanan per provinsi hanya berisi ratusan baris.
- **Dataset mentah tidak disimpan di `st.session_state`.** Session state hanya menyimpan nilai filter yang dipilih pengguna.
- **Tipe data hemat memori**: kolom kecil disimpan sebagai `Int8`/`Int16`, dan file menggunakan kompresi zstd.
- **Tabel detail dibatasi**, misalnya maksimal 10.000 baris ditampilkan, sedangkan unduhan CSV berisi data ringkasan.
- Dengan cara ini, penggunaan memori tetap jauh di bawah batas 16 GB RAM HuggingFace Spaces gratis.

---

## 5. Rencana Tampilan Dashboard (Wireframe & Fitur UI)

1. **Header & Key Metrics KPI:**
   - 4 kartu metrik ringkasan sesuai filter aktif:
     - **Suhu rata-rata** (°C) beserta perubahan dibanding tahun sebelumnya.
     - **Total curah hujan** (mm).
     - **Rekor suhu tertinggi**: nilai, kota, dan waktunya.
     - **Persentase jam hujan** dari total jam.
2. **Filter Interaktif (Sidebar):**
   - Pilihan wilayah (Sumatera, Jawa, Bali & Nusa Tenggara, Kalimantan, Sulawesi, Maluku, Papua) dan provinsi/kota (multiselect).
   - Slider rentang tanggal 2021–2025.
   - Pilihan variabel cuaca utama (suhu, curah hujan, kelembapan, angin).
   - Filter kategori cuaca (Cerah, Berawan, Hujan Ringan/Sedang/Lebat, Badai Petir).
3. **Panel Visualisasi Utama:**
   - **Tab 1 — Tren Temporal:** line chart interaktif dengan range slider dan moving average, serta perbandingan antar kota dalam satu grafik.
   - **Tab 2 — Analisis Distribusi & Anomali:** box plot per provinsi, heatmap jam × bulan untuk pola harian dan musiman, serta daftar kejadian ekstrem berdasarkan z-score dan persentil.
   - **Tab 3 — Peta Wilayah / Spasial:** scatter map 38 ibu kota provinsi, dengan warna menunjukkan nilai rata-rata variabel yang dipilih dan ukuran titik menunjukkan frekuensi hujan lebat.
   - **Tab 4 — Tabel Data Detail:** cuplikan data terfilter dengan opsi unduh ringkasan dalam format CSV.

---

## 6. Pembagian Tugas & Tanggung Jawab Anggota Tim

| Anggota Tim | Tanggung Jawab Utama di Phase 1 - 4 |
|-------------|-------------------------------------|
| Nurul Istiqomah (@zeey0809) | Desain arsitektur, data pipeline, dan integrasi Dockerfile |
| Elvira Dwi Irianty Woretma (@Elviradwi110) | Penyusunan kueri analitik DuckDB dan optimasi partisi Parquet |
| Anisa Nabila Zahwa (@anisanabilazh) | Desain antarmuka Streamlit, visualisasi Plotly, dan deployment ke HF Spaces |