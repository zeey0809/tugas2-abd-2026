# Benchmark Optimasi Partisi Parquet

Dijalankan: 09-12-2026 19:23 · DuckDB 2.0.1 · Windows 11 · 12 CPU thread

Skrip: [`benchmark_partisi.py`](../benchmark_partisi.py). Setiap kueri dijalankan 1 kali pemanasan lalu 7 kali; yang dicatat adalah **median** waktunya.

## Sumber data yang dibandingkan

| Sumber | Keterangan | Ukuran | Row group |
|--------|------------|-------:|----------:|
| A. File asli | `data/cuaca_indonesia.parquet`, dibuat Polars | 25.7 MB | 16 |
| B. File tulis ulang | file tunggal yang ditulis ulang DuckDB, tanpa partisi | 15.4 MB | 14 |
| C. Partisi per tahun | `data/partisi/` (tahun=2021, tahun=2022, tahun=2023, tahun=2024, tahun=2025, tahun=2026; 6 file), ditulis DuckDB | 14.0 MB | 16 |

Waktu membuat partisi (`COPY ... PARTITION_BY (tahun)`): 2.1 detik.

## Hasil

| Kueri | Baris hasil | A. Asli (ms) | B. Tulis ulang (ms) | C. Partisi (ms) | Efek tulis ulang (A→B) | Efek partisi (B→C) |
|-------|------------:|-------------:|--------------------:|----------------:|----------------------:|-------------------:|
| Agregasi bulanan per kota, tahun 2024 | 456 | 50.2 | 24.8 | 28.0 | +51% | -13% |
| Rata-rata harian wilayah Jawa, tahun 2024 | 366 | 19.9 | 16.5 | 12.3 | +17% | +26% |
| Persentil ke-99 curah hujan, tahun 2025 | 1 | 26.7 | 18.6 | 20.7 | +30% | -12% |
| Rata-rata bulanan nasional, tahun 2024–2025 | 24 | 35.0 | 24.0 | 30.1 | +31% | -25% |
| Tanpa filter tahun: rata-rata per kota | 38 | 37.3 | 20.2 | 26.6 | +46% | -32% |

Persentase positif berarti lebih cepat. **Efek partisi** dihitung terhadap file tulis ulang (B), bukan file asli, supaya pengaruh partisi tidak tercampur dengan pengaruh penulisan ulang file.

## Kesimpulan

**Sebagian besar percepatan berasal dari penulisan ulang file oleh DuckDB, bukan dari partisi.** File tunggal yang ditulis ulang DuckDB (tanpa partisi) sudah rata-rata 35% lebih cepat daripada file asli, dan ukurannya turun dari 25.7 MB menjadi 15.4 MB. Kemungkinan penyebabnya adalah perbedaan kompresi dan susunan *row group* antara file buatan Polars dan file buatan DuckDB (lihat jumlah row group di tabel sumber data).

Efek partisi itu sendiri kecil: dibanding file tunggal yang sama-sama ditulis DuckDB, partisi hanya mengubah waktu kueri berfilter tahun rata-rata -6%. Pada data sebesar ini, file tunggal pun sudah bisa melewati *row group* yang tidak relevan memakai statistik min/max kolom `tahun` (*predicate pushdown*).

Untuk kueri tanpa filter tahun, partisi 32% lebih lambat karena DuckDB harus membuka lebih banyak file.

Secara praktis, semua kueri selesai di bawah 100 ms di ketiga sumber, dan hasilnya juga di-cache oleh `@st.cache_data`, sehingga perbedaannya hampir tidak terasa oleh pengguna dashboard. Partisi akan lebih bermanfaat jika data bertambah besar (lebih banyak kota, tahun, atau variabel).

## Sebaran baris per tahun

Kolom `tahun` mengikuti waktu lokal (WIB/WITA/WIT), sedangkan data diambil per jam dalam UTC.

| Tahun | Baris | Kota | Waktu lokal awal | Waktu lokal akhir |
|------:|------:|-----:|------------------|-------------------|
| 2021 | 332.586 | 38 | 01-01-2021 07:00 | 31-12-2021 23:00 |
| 2022 | 332.880 | 38 | 01-01-2022 00:00 | 31-12-2022 23:00 |
| 2023 | 332.880 | 38 | 01-01-2023 00:00 | 31-12-2023 23:00 |
| 2024 | 333.792 | 38 | 01-01-2024 00:00 | 31-12-2024 23:00 |
| 2025 | 332.880 | 38 | 01-01-2025 00:00 | 31-12-2025 23:00 |
| 2026 | 294 | 38 | 01-01-2026 00:00 | 01-01-2026 08:00 |

Folder partisi dan file tulis ulang tidak di-commit (`*.parquet` ada di `.gitignore`). Untuk membuat folder partisi lagi: `python benchmark_partisi.py --simpan`. Jika folder `data/partisi/` ada, `src/queries.py` (fungsi `get_koneksi`) otomatis membacanya dengan `hive_partitioning = true`.
