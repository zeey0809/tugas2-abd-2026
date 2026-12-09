# Panduan Dataset — Tugas 2 (Data Product)

Folder ini digunakan untuk menempatkan dataset yang dipakai dalam dashboard analitik.

> **PENTING:** Jangan pernah melakukan `git commit` atau `git push` file dataset besar (>100MB) langsung ke repository GitHub! File data besar harus diabaikan melalui `.gitignore`.

---

## Informasi Dataset Kelompok

- **Nama Dataset:** Data Cuaca Per Jam 38 Ibu Kota Provinsi Indonesia 2021–2025 (Open-Meteo Historical Weather API, reanalisis ERA5)
- **Sumber Data:** https://open-meteo.com/en/docs/historical-weather-api
- **Ukuran File Mentah:** 25,7 MB (Parquet, kompresi zstd)
- **Jumlah Baris:** 1.665.312 baris (38 kota × 43.824 jam)
- **Format File:** Parquet

**Cakupan data:**
- **Wilayah:** 38 ibu kota provinsi, dari Banda Aceh sampai Merauke
- **Periode:** 1 Januari 2021 – 31 Desember 2025
- **Frekuensi:** per jam
- **Variabel:** suhu, suhu terasa, kelembapan, curah hujan, tutupan awan, tekanan udara, kecepatan dan hembusan angin, serta kode cuaca WMO

**Lisensi:** Data cuaca dari [Open-Meteo.com](https://open-meteo.com/), lisensi CC BY 4.0. Penggunaan API gratis hanya untuk keperluan non-komersial (termasuk pendidikan).

---

## Instruksi Pengunduhan & Penyiapan Data

### Opsi A — Unduh file Parquet yang sudah jadi (disarankan)

Dataset hasil olahan disimpan di HuggingFace Datasets supaya tidak perlu mengambil ulang dari API:

```bash
mkdir -p data
curl -L -o data/cuaca_indonesia.parquet \
  https://huggingface.co/datasets/nurul2604/cuaca-indonesia/resolve/main/cuaca_indonesia.parquet
```

### Opsi B — Bangun ulang dari API Open-Meteo

```bash
pip install -r requirements.txt
python src/extract.py
```

Skrip ini:
1. Mengambil data setiap kota per tahun dari API dan menyimpannya sebagai cache di `data/raw/`.
2. Menggabungkan semua file, mengganti nama kolom ke bahasa Indonesia, menambahkan waktu lokal (WIB/WITA/WIT), kolom tahun/bulan/jam, dan kategori cuaca.
3. Menghapus baris kosong dan duplikat, lalu menyimpan hasilnya ke `data/cuaca_indonesia.parquet`.

Prosesnya memakan waktu sekitar 1,5 jam karena ada jeda antar permintaan untuk mematuhi batas API gratis (5.000 panggilan/jam). Kalau terhenti, jalankan ulang perintah yang sama; file yang sudah terunduh akan dilewati.

---

## Skema Struktur Kolom Data

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `waktu_utc` | Datetime | Waktu observasi dalam UTC |
| `waktu_lokal` | Datetime | Waktu observasi dalam zona waktu setempat (WIB/WITA/WIT) |
| `tahun` | Int16 | Tahun (waktu lokal), untuk filter dan agregasi |
| `bulan` | Int8 | Bulan 1–12 (waktu lokal), untuk analisis musiman |
| `jam` | Int8 | Jam 0–23 (waktu lokal), untuk pola harian |
| `kode_provinsi` | Utf8 | Kode singkat provinsi, misalnya `DKI` atau `JATIM` |
| `provinsi` | Utf8 | Nama provinsi |
| `kota` | Utf8 | Nama ibu kota provinsi (titik pengamatan) |
| `wilayah` | Utf8 | Kelompok pulau: Sumatera, Jawa, Bali & Nusa Tenggara, Kalimantan, Sulawesi, Maluku, Papua |
| `zona_waktu` | Utf8 | WIB, WITA, atau WIT |
| `lat` | Float64 | Lintang titik pengamatan, untuk peta |
| `lon` | Float64 | Bujur titik pengamatan, untuk peta |
| `suhu_c` | Float64 | Suhu udara 2 m di atas tanah (°C) |
| `suhu_terasa_c` | Float64 | Suhu yang dirasakan tubuh (°C) |
| `kelembapan_pct` | Int16 | Kelembapan relatif (%) |
| `curah_hujan_mm` | Float64 | Total curah hujan dalam satu jam (mm) |
| `tutupan_awan_pct` | Int16 | Persentase langit tertutup awan (%) |
| `tekanan_hpa` | Float64 | Tekanan udara permukaan (hPa) |
| `kecepatan_angin_kmh` | Float64 | Kecepatan angin 10 m (km/jam) |
| `hembusan_angin_kmh` | Float64 | Hembusan angin maksimum 10 m (km/jam) |
| `kode_cuaca` | Int16 | Kode kondisi cuaca standar WMO |
| `kategori_cuaca` | Utf8 | Kategori cuaca: Cerah, Berawan, Berkabut, Gerimis, Hujan Ringan/Sedang/Lebat, Badai Petir |

**Catatan:** Data berasal dari model reanalisis ERA5 (resolusi grid sekitar 25 km), bukan pengukuran langsung stasiun BMKG. Nilainya mewakili kondisi rata-rata di sekitar titik koordinat kota.
