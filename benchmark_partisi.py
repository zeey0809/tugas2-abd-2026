"""Benchmark optimasi partisi Parquet: file asli vs file ditulis ulang DuckDB vs partisi per tahun.

Tiga sumber dibandingkan supaya dua efek bisa dipisahkan:
- File asli (dibuat Polars di pipeline ekstraksi).
- File tunggal yang ditulis ulang oleh DuckDB, tanpa partisi -> mengukur efek penulisan ulang
  (kompresi dan susunan row group).
- Folder partisi per tahun yang juga ditulis DuckDB -> selisihnya dengan file tunggal tulis ulang
  adalah efek partisi itu sendiri (partition pruning).

Hasil ditulis ke docs/benchmark_partisi.md. File dan folder sementara dihapus setelah selesai,
kecuali dijalankan dengan --simpan (folder data/partisi dipertahankan).

Jalankan dari folder repo (venv aktif, dataset sudah diunduh):
    python benchmark_partisi.py
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import statistics
import time
from datetime import datetime
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent
FILE_ASLI = ROOT / "data" / "cuaca_indonesia.parquet"
FILE_ULANG = ROOT / "data" / "cuaca_tulis_ulang.parquet"
FOLDER_PARTISI = ROOT / "data" / "partisi"
LAPORAN = ROOT / "docs" / "benchmark_partisi.md"

ULANGAN = 7  # jumlah pengukuran per kueri (setelah 1 kali pemanasan)

# (judul, pakai filter tahun?, SQL)
KUERI = [
    (
        "Agregasi bulanan per kota, tahun 2024",
        True,
        """
        SELECT kota, date_trunc('month', waktu_lokal) AS bulan,
               AVG(suhu_c) AS suhu, SUM(curah_hujan_mm) AS hujan
        FROM {src} WHERE tahun = 2024 GROUP BY ALL
        """,
    ),
    (
        "Rata-rata harian wilayah Jawa, tahun 2024",
        True,
        """
        SELECT CAST(waktu_lokal AS DATE) AS tanggal, AVG(suhu_c) AS suhu
        FROM {src} WHERE tahun = 2024 AND wilayah = 'Jawa' GROUP BY ALL
        """,
    ),
    (
        "Persentil ke-99 curah hujan, tahun 2025",
        True,
        """
        SELECT quantile_cont(curah_hujan_mm, 0.99) AS p99
        FROM {src} WHERE tahun = 2025
        """,
    ),
    (
        "Rata-rata bulanan nasional, tahun 2024–2025",
        True,
        """
        SELECT date_trunc('month', waktu_lokal) AS bulan, AVG(suhu_c) AS suhu
        FROM {src} WHERE tahun BETWEEN 2024 AND 2025 GROUP BY ALL
        """,
    ),
    (
        "Tanpa filter tahun: rata-rata per kota",
        False,
        """
        SELECT kota, AVG(suhu_c) AS suhu, SUM(curah_hujan_mm) AS hujan
        FROM {src} GROUP BY kota
        """,
    ),
]


def _sql_path(p: Path) -> str:
    return p.as_posix().replace("'", "''")


def _hapus(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def siapkan_sumber() -> float:
    """Membuat file tulis ulang dan folder partisi. Mengembalikan lama pembuatan partisi (detik)."""
    _hapus(FILE_ULANG)
    _hapus(FOLDER_PARTISI)
    asli = _sql_path(FILE_ASLI)
    con = duckdb.connect()
    try:
        con.execute(
            f"COPY (SELECT * FROM read_parquet('{asli}')) TO '{_sql_path(FILE_ULANG)}' "
            "(FORMAT PARQUET, COMPRESSION ZSTD)"
        )
        mulai = time.perf_counter()
        con.execute(
            f"COPY (SELECT * FROM read_parquet('{asli}')) TO '{_sql_path(FOLDER_PARTISI)}' "
            "(FORMAT PARQUET, PARTITION_BY (tahun), COMPRESSION ZSTD, OVERWRITE_OR_IGNORE true)"
        )
        return time.perf_counter() - mulai
    finally:
        con.close()


def ukuran_mb(path: Path) -> float:
    if path.is_file():
        return path.stat().st_size / 1_048_576
    return sum(f.stat().st_size for f in path.rglob("*.parquet")) / 1_048_576


def jumlah_row_group(con: duckdb.DuckDBPyConnection, pola: str) -> int:
    return con.execute(
        f"SELECT COUNT(DISTINCT file_name || ':' || CAST(row_group_id AS VARCHAR)) FROM parquet_metadata('{pola}')"
    ).fetchone()[0]


def ukur(con: duckdb.DuckDBPyConnection, sql: str) -> tuple[float, int]:
    """Median waktu eksekusi (milidetik) dan jumlah baris hasil."""
    hasil = con.execute(sql).fetchall()  # pemanasan
    waktu = []
    for _ in range(ULANGAN):
        mulai = time.perf_counter()
        con.execute(sql).fetchall()
        waktu.append((time.perf_counter() - mulai) * 1000)
    return statistics.median(waktu), len(hasil)


def persen(lama: float, baru: float) -> float:
    """Persentase percepatan dari `lama` ke `baru` (positif = lebih cepat)."""
    return (lama - baru) / lama * 100


def susun_kesimpulan(efek_ulang: float, efek_partisi_filter: float, efek_partisi_tanpa: float,
                     ukuran_asli: float, ukuran_ulang: float, waktu_maks: float) -> list[str]:
    paragraf = []

    if efek_ulang >= 15:
        paragraf.append(
            f"**Sebagian besar percepatan berasal dari penulisan ulang file oleh DuckDB, bukan dari partisi.** "
            f"File tunggal yang ditulis ulang DuckDB (tanpa partisi) sudah rata-rata {efek_ulang:.0f}% lebih cepat "
            f"daripada file asli, dan ukurannya turun dari {ukuran_asli:.1f} MB menjadi {ukuran_ulang:.1f} MB. "
            "Kemungkinan penyebabnya adalah perbedaan kompresi dan susunan *row group* antara file buatan Polars "
            "dan file buatan DuckDB (lihat jumlah row group di tabel sumber data)."
        )
    else:
        paragraf.append(
            f"Penulisan ulang file oleh DuckDB hanya berpengaruh kecil (rata-rata {efek_ulang:+.0f}%)."
        )

    if efek_partisi_filter >= 20:
        paragraf.append(
            f"Partisi per tahun memberi percepatan tambahan rata-rata {efek_partisi_filter:.0f}% untuk kueri "
            "yang memakai filter tahun, karena DuckDB hanya membuka folder tahun yang diminta (*partition pruning*)."
        )
    else:
        paragraf.append(
            f"Efek partisi itu sendiri kecil: dibanding file tunggal yang sama-sama ditulis DuckDB, partisi "
            f"hanya mengubah waktu kueri berfilter tahun rata-rata {efek_partisi_filter:+.0f}%. Pada data sebesar "
            "ini, file tunggal pun sudah bisa melewati *row group* yang tidak relevan memakai statistik min/max "
            "kolom `tahun` (*predicate pushdown*)."
        )
    if efek_partisi_tanpa < -10:
        paragraf.append(
            f"Untuk kueri tanpa filter tahun, partisi {abs(efek_partisi_tanpa):.0f}% lebih lambat karena "
            "DuckDB harus membuka lebih banyak file."
        )

    paragraf.append(
        f"Secara praktis, semua kueri selesai di bawah {waktu_maks:.0f} ms di ketiga sumber, dan hasilnya juga "
        "di-cache oleh `@st.cache_data`, sehingga perbedaannya hampir tidak terasa oleh pengguna dashboard. "
        "Partisi akan lebih bermanfaat jika data bertambah besar (lebih banyak kota, tahun, atau variabel)."
    )
    return paragraf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--simpan", action="store_true", help="pertahankan folder data/partisi setelah selesai")
    args = parser.parse_args()

    if not FILE_ASLI.exists():
        raise SystemExit(f"Dataset tidak ditemukan: {FILE_ASLI}. Unduh dulu sesuai data/README.md.")

    print("Menyiapkan file tulis ulang dan partisi per tahun ...")
    durasi_partisi = siapkan_sumber()
    folder_tahun = sorted(p.name for p in FOLDER_PARTISI.iterdir() if p.is_dir())
    jumlah_file = len(list(FOLDER_PARTISI.rglob("*.parquet")))
    print(f"  partisi: {', '.join(folder_tahun)} ({jumlah_file} file, {durasi_partisi:.1f} dtk)")

    pola_partisi = _sql_path(FOLDER_PARTISI / "**" / "*.parquet")
    sumber = {
        "asli": f"read_parquet('{_sql_path(FILE_ASLI)}')",
        "ulang": f"read_parquet('{_sql_path(FILE_ULANG)}')",
        "partisi": f"read_parquet('{pola_partisi}', hive_partitioning = true)",
    }

    con = duckdb.connect()
    try:
        rg = {
            "asli": jumlah_row_group(con, _sql_path(FILE_ASLI)),
            "ulang": jumlah_row_group(con, _sql_path(FILE_ULANG)),
            "partisi": jumlah_row_group(con, pola_partisi),
        }
        sebaran_tahun = con.execute(
            f"SELECT tahun, COUNT(*) AS baris, COUNT(DISTINCT kota) AS kota, "
            f"MIN(waktu_lokal) AS mulai, MAX(waktu_lokal) AS akhir "
            f"FROM {sumber['asli']} GROUP BY tahun ORDER BY tahun"
        ).fetchall()

        hasil = []
        for judul, berfilter, templat in KUERI:
            waktu = {}
            baris = set()
            for kunci, src in sumber.items():
                waktu[kunci], n = ukur(con, templat.format(src=src))
                baris.add(n)
            if len(baris) != 1:
                raise SystemExit(f"Jumlah baris hasil berbeda antar sumber untuk '{judul}': {baris}")
            hasil.append((judul, berfilter, baris.pop(), waktu))
            print(
                f"  {judul:<45} asli {waktu['asli']:6.1f} | ulang {waktu['ulang']:6.1f} | "
                f"partisi {waktu['partisi']:6.1f} ms"
            )
    finally:
        con.close()

    ukuran = {"asli": ukuran_mb(FILE_ASLI), "ulang": ukuran_mb(FILE_ULANG), "partisi": ukuran_mb(FOLDER_PARTISI)}

    efek_ulang = statistics.mean(persen(w["asli"], w["ulang"]) for _, _, _, w in hasil)
    efek_partisi_filter = statistics.mean(persen(w["ulang"], w["partisi"]) for _, f, _, w in hasil if f)
    efek_partisi_tanpa = statistics.mean(persen(w["ulang"], w["partisi"]) for _, f, _, w in hasil if not f)
    waktu_maks = max(max(w.values()) for _, _, _, w in hasil)
    waktu_maks = max(100.0, -(-waktu_maks // 50) * 50)  # dibulatkan ke atas kelipatan 50 ms

    def angka(n: int) -> str:
        return f"{n:,}".replace(",", ".")

    isi = [
        "# Benchmark Optimasi Partisi Parquet",
        "",
        f"Dijalankan: {datetime.now():%d-%m-%Y %H:%M} · DuckDB {duckdb.__version__} · "
        f"{platform.system()} {platform.release()} · {os.cpu_count()} CPU thread",
        "",
        "Skrip: [`benchmark_partisi.py`](../benchmark_partisi.py). Setiap kueri dijalankan 1 kali pemanasan "
        f"lalu {ULANGAN} kali; yang dicatat adalah **median** waktunya.",
        "",
        "## Sumber data yang dibandingkan",
        "",
        "| Sumber | Keterangan | Ukuran | Row group |",
        "|--------|------------|-------:|----------:|",
        f"| A. File asli | `data/cuaca_indonesia.parquet`, dibuat Polars | {ukuran['asli']:.1f} MB | {rg['asli']} |",
        f"| B. File tulis ulang | file tunggal yang ditulis ulang DuckDB, tanpa partisi | "
        f"{ukuran['ulang']:.1f} MB | {rg['ulang']} |",
        f"| C. Partisi per tahun | `data/partisi/` ({', '.join(folder_tahun)}; {jumlah_file} file), ditulis DuckDB | "
        f"{ukuran['partisi']:.1f} MB | {rg['partisi']} |",
        "",
        f"Waktu membuat partisi (`COPY ... PARTITION_BY (tahun)`): {durasi_partisi:.1f} detik.",
        "",
        "## Hasil",
        "",
        "| Kueri | Baris hasil | A. Asli (ms) | B. Tulis ulang (ms) | C. Partisi (ms) | Efek tulis ulang (A→B) "
        "| Efek partisi (B→C) |",
        "|-------|------------:|-------------:|--------------------:|----------------:|----------------------:"
        "|-------------------:|",
    ]
    for judul, _, n, w in hasil:
        isi.append(
            f"| {judul} | {angka(n)} | {w['asli']:.1f} | {w['ulang']:.1f} | {w['partisi']:.1f} | "
            f"{persen(w['asli'], w['ulang']):+.0f}% | {persen(w['ulang'], w['partisi']):+.0f}% |"
        )
    isi += [
        "",
        "Persentase positif berarti lebih cepat. **Efek partisi** dihitung terhadap file tulis ulang (B), "
        "bukan file asli, supaya pengaruh partisi tidak tercampur dengan pengaruh penulisan ulang file.",
        "",
        "## Kesimpulan",
        "",
    ]
    for p in susun_kesimpulan(efek_ulang, efek_partisi_filter, efek_partisi_tanpa,
                              ukuran["asli"], ukuran["ulang"], waktu_maks):
        isi += [p, ""]

    isi += [
        "## Sebaran baris per tahun",
        "",
        "Kolom `tahun` mengikuti waktu lokal (WIB/WITA/WIT), sedangkan data diambil per jam dalam UTC.",
        "",
        "| Tahun | Baris | Kota | Waktu lokal awal | Waktu lokal akhir |",
        "|------:|------:|-----:|------------------|-------------------|",
    ]
    for tahun, baris, kota, mulai, akhir in sebaran_tahun:
        isi.append(f"| {tahun} | {angka(baris)} | {kota} | {mulai:%d-%m-%Y %H:%M} | {akhir:%d-%m-%Y %H:%M} |")
    isi += [
        "",
        "Folder partisi dan file tulis ulang tidak di-commit (`*.parquet` ada di `.gitignore`). "
        "Untuk membuat folder partisi lagi: `python benchmark_partisi.py --simpan`. "
        "Jika folder `data/partisi/` ada, `src/queries.py` (fungsi `get_koneksi`) otomatis membacanya "
        "dengan `hive_partitioning = true`.",
        "",
    ]
    LAPORAN.parent.mkdir(exist_ok=True)
    LAPORAN.write_text("\n".join(isi), encoding="utf-8")
    print(f"\nLaporan ditulis ke {LAPORAN.relative_to(ROOT)}")

    _hapus(FILE_ULANG)
    if not args.simpan:
        _hapus(FOLDER_PARTISI)
        print("File sementara dan folder data/partisi dihapus (pakai --simpan untuk mempertahankan partisi).")


if __name__ == "__main__":
    main()