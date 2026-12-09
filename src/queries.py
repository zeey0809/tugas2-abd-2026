"""Modul kueri DuckDB dan transformasi Polars untuk dashboard CuacaNusa.

Prinsip (lihat docs/architecture.md bagian 4):
- DuckDB membaca file Parquet langsung; hanya kolom dan baris yang dibutuhkan yang dibaca.
- Yang dikirim ke UI hanya hasil agregasi, bukan 1,6 juta baris mentah.
- Koneksi DuckDB di-cache dengan @st.cache_resource (dibuat sekali, dipakai semua pengguna).
- Setiap fungsi kueri di-cache dengan @st.cache_data(ttl=3600).
- Nilai filter dari pengguna dikirim sebagai parameter (?) ke DuckDB, bukan ditempel ke teks SQL.

Cara pakai di app.py:
    from src.queries import FilterCuaca, kpi_ringkasan, tren_temporal

    f = FilterCuaca(wilayah=pilihan_wilayah, tanggal_mulai=mulai, tanggal_akhir=akhir)
    kpi = kpi_ringkasan(f)
    df_tren = tren_temporal(f, variabel="suhu", interval="hari", per_kota=True)
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional, Sequence

import duckdb
import polars as pl
import streamlit as st

from src.utils import (
    DATA_PATH,
    KATEGORI_HUJAN_LEBAT,
    PARTISI_PATH,
    TANGGAL_MAX,
    TANGGAL_MIN,
    info_variabel,
)

TTL_DETIK = 3600

# Pilihan interval -> satuan date_trunc di DuckDB.
INTERVAL = {"jam": "hour", "hari": "day", "minggu": "week", "bulan": "month", "tahun": "year"}


# ---------------------------------------------------------------------------
# Filter
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class FilterCuaca:
    """Kumpulan filter dari sidebar. Kosong / None berarti tidak difilter.

    `kota` cukup untuk filter provinsi karena setiap provinsi diwakili satu ibu kota.
    """

    wilayah: Sequence[str] = ()
    kota: Sequence[str] = ()
    tanggal_mulai: Optional[date] = None
    tanggal_akhir: Optional[date] = None
    kategori: Sequence[str] = ()

    def __post_init__(self) -> None:
        # List dari st.multiselect diubah ke tuple agar filter bisa di-hash oleh cache.
        for nama in ("wilayah", "kota", "kategori"):
            object.__setattr__(self, nama, tuple(getattr(self, nama) or ()))

    def ke_sql(self) -> tuple[str, list[Any]]:
        """Mengubah filter menjadi klausa WHERE beserta parameternya."""
        syarat: list[str] = []
        params: list[Any] = []

        if self.tanggal_mulai is not None:
            # Filter `tahun` membantu DuckDB melewati row group yang tidak relevan.
            syarat.append("tahun >= ?")
            params.append(self.tanggal_mulai.year)
            syarat.append("waktu_lokal >= ?")
            params.append(self.tanggal_mulai)
        if self.tanggal_akhir is not None:
            syarat.append("tahun <= ?")
            params.append(self.tanggal_akhir.year)
            syarat.append("waktu_lokal < ?")
            params.append(self.tanggal_akhir + timedelta(days=1))

        for kolom, nilai in (("wilayah", self.wilayah), ("kota", self.kota), ("kategori_cuaca", self.kategori)):
            if nilai:
                tanda_tanya = ", ".join(["?"] * len(nilai))
                syarat.append(f"{kolom} IN ({tanda_tanya})")
                params.extend(nilai)

        where = " AND ".join(syarat) if syarat else "TRUE"
        return where, params

    def tahun_sebelumnya(self) -> Optional["FilterCuaca"]:
        """Filter yang sama tetapi digeser mundur satu tahun (untuk perbandingan KPI).

        Mengembalikan None jika periode tahun sebelumnya berada di luar cakupan data.
        """
        mulai = _mundur_setahun(self.tanggal_mulai or TANGGAL_MIN)
        akhir = _mundur_setahun(self.tanggal_akhir or TANGGAL_MAX)
        if mulai < TANGGAL_MIN:
            return None
        return replace(self, tanggal_mulai=mulai, tanggal_akhir=akhir)


def _mundur_setahun(t: date) -> date:
    try:
        return t.replace(year=t.year - 1)
    except ValueError:  # 29 Februari
        return t.replace(year=t.year - 1, day=28)


# ---------------------------------------------------------------------------
# Koneksi dan helper eksekusi
# ---------------------------------------------------------------------------
def _sumber_data() -> str:
    """Ekspresi read_parquet: pakai folder partisi jika ada, kalau tidak pakai file tunggal."""
    if PARTISI_PATH.exists() and any(PARTISI_PATH.glob("tahun=*")):
        pola = (PARTISI_PATH / "**" / "*.parquet").as_posix().replace("'", "''")
        return f"read_parquet('{pola}', hive_partitioning = true)"
    path = DATA_PATH.as_posix().replace("'", "''")
    return f"read_parquet('{path}')"


@st.cache_resource
def get_koneksi() -> duckdb.DuckDBPyConnection:
    """Membuat koneksi DuckDB in-memory dengan view `cuaca` yang menunjuk ke file Parquet."""
    if not DATA_PATH.exists() and not PARTISI_PATH.exists():
        raise FileNotFoundError(
            f"Dataset tidak ditemukan di {DATA_PATH}. Unduh dulu sesuai petunjuk di data/README.md."
        )
    con = duckdb.connect(database=":memory:")
    con.execute(
        f"CREATE OR REPLACE VIEW cuaca AS SELECT * FROM {_sumber_data()} "
        f"WHERE tahun BETWEEN {TANGGAL_MIN.year} AND {TANGGAL_MAX.year}"
    )
    return con


def _jalankan(sql: str, params: Optional[list[Any]] = None) -> pl.DataFrame:
    """Menjalankan SQL dan mengembalikan Polars DataFrame.

    Setiap pemanggilan memakai cursor sendiri karena Streamlit menjalankan tiap
    pengguna di thread terpisah. Tidak memakai .pl() karena tidak tersedia di
    semua versi DuckDB.
    """
    cur = get_koneksi().cursor()
    try:
        cur.execute(sql, params or [])
        nama_kolom = [d[0] for d in cur.description]
        return pl.DataFrame(cur.fetchall(), schema=nama_kolom, orient="row")
    finally:
        cur.close()


def _satu_baris(sql: str, params: Optional[list[Any]] = None) -> dict[str, Any]:
    """Menjalankan SQL yang menghasilkan satu baris dan mengembalikannya sebagai dict."""
    cur = get_koneksi().cursor()
    try:
        cur.execute(sql, params or [])
        baris = cur.fetchone()
        nama_kolom = [d[0] for d in cur.description]
    finally:
        cur.close()
    if baris is None:
        return {nama: None for nama in nama_kolom}
    return dict(zip(nama_kolom, baris))


def _ekspresi_agregasi(variabel: str) -> str:
    """Ekspresi SQL agregasi untuk suatu variabel.

    - Variabel rata-rata (suhu, kelembapan, ...): AVG(kolom).
    - Curah hujan: SUM(kolom) / jumlah kota, yaitu rata-rata total hujan per kota.
      Jika dikelompokkan per kota, hasilnya sama dengan total hujan kota itu.
    """
    info = info_variabel(variabel)
    kolom = info["kolom"]
    if info["agregasi"] == "total":
        return f"SUM({kolom}) / NULLIF(COUNT(DISTINCT kota), 0)"
    return f"AVG({kolom})"


# ---------------------------------------------------------------------------
# Pilihan filter & profil data
# ---------------------------------------------------------------------------
@st.cache_data(ttl=TTL_DETIK)
def daftar_lokasi() -> pl.DataFrame:
    """Daftar 38 kota beserta provinsi, wilayah, zona waktu, dan koordinatnya.

    Berguna untuk mengisi multiselect kota sesuai wilayah yang dipilih.
    """
    sql = """
        SELECT DISTINCT wilayah, kode_provinsi, provinsi, kota, zona_waktu, lat, lon
        FROM cuaca
        ORDER BY wilayah, provinsi
    """
    return _jalankan(sql)


@st.cache_data(ttl=TTL_DETIK)
def daftar_kategori() -> list[str]:
    """Daftar kategori cuaca yang benar-benar ada di data."""
    df = _jalankan("SELECT DISTINCT kategori_cuaca FROM cuaca ORDER BY kategori_cuaca")
    return df["kategori_cuaca"].to_list()


@st.cache_data(ttl=TTL_DETIK)
def profil_dataset() -> pl.DataFrame:
    """Profil statistik seluruh kolom (min, max, rata-rata, jumlah null) dengan SUMMARIZE."""
    return _jalankan("SUMMARIZE cuaca")


# ---------------------------------------------------------------------------
# Header: kartu KPI
# ---------------------------------------------------------------------------
_SQL_KPI = """
    SELECT
        AVG(suhu_c)                                            AS suhu_rata,
        SUM(curah_hujan_mm)                                    AS hujan_total_mm,
        SUM(curah_hujan_mm) / NULLIF(COUNT(DISTINCT kota), 0)  AS hujan_per_kota_mm,
        100.0 * AVG(CASE WHEN curah_hujan_mm > 0 THEN 1 ELSE 0 END) AS persen_jam_hujan,
        MAX(suhu_c)                                            AS suhu_maks,
        arg_max(kota, suhu_c)                                  AS suhu_maks_kota,
        arg_max(waktu_lokal, suhu_c)                           AS suhu_maks_waktu,
        COUNT(*)                                               AS jumlah_jam,
        COUNT(DISTINCT kota)                                   AS jumlah_kota
    FROM cuaca
    WHERE {where}
"""


@st.cache_data(ttl=TTL_DETIK)
def kpi_ringkasan(f: FilterCuaca) -> dict[str, Any]:
    """Nilai untuk 4 kartu metrik di header.

    Returns:
        dict dengan kunci: suhu_rata, suhu_rata_delta (dibanding periode yang sama
        setahun sebelumnya, None jika tidak tersedia), hujan_total_mm,
        hujan_per_kota_mm, persen_jam_hujan, suhu_maks, suhu_maks_kota,
        suhu_maks_waktu, jumlah_jam, jumlah_kota.
    """
    where, params = f.ke_sql()
    hasil = _satu_baris(_SQL_KPI.format(where=where), params)

    hasil["suhu_rata_delta"] = None
    f_lalu = f.tahun_sebelumnya()
    if f_lalu is not None and hasil["suhu_rata"] is not None:
        where_lalu, params_lalu = f_lalu.ke_sql()
        lalu = _satu_baris(
            f"SELECT AVG(suhu_c) AS suhu_rata FROM cuaca WHERE {where_lalu}", params_lalu
        )
        if lalu["suhu_rata"] is not None:
            hasil["suhu_rata_delta"] = hasil["suhu_rata"] - lalu["suhu_rata"]
    return hasil


# ---------------------------------------------------------------------------
# Tab 1: tren temporal
# ---------------------------------------------------------------------------
@st.cache_data(ttl=TTL_DETIK)
def tren_temporal(
    f: FilterCuaca,
    variabel: str = "suhu",
    interval: str = "hari",
    per_kota: bool = False,
) -> pl.DataFrame:
    """Deret waktu suatu variabel, opsional dipisah per kota.

    Args:
        f: Filter aktif.
        variabel: Kunci VARIABEL di utils, misalnya "suhu" atau "curah_hujan".
        interval: "jam", "hari", "minggu", "bulan", atau "tahun".
            Interval "jam" sebaiknya hanya dipakai untuk rentang tanggal pendek.
        per_kota: True untuk membandingkan beberapa kota dalam satu grafik.

    Returns:
        pl.DataFrame dengan kolom: periode, [kota], nilai.
    """
    if interval not in INTERVAL:
        raise ValueError(f"Interval '{interval}' tidak dikenal. Pilihan: {', '.join(INTERVAL)}")
    where, params = f.ke_sql()
    kolom_kota = "kota, " if per_kota else ""
    sql = f"""
        SELECT
            date_trunc('{INTERVAL[interval]}', waktu_lokal) AS periode,
            {kolom_kota}{_ekspresi_agregasi(variabel)} AS nilai
        FROM cuaca
        WHERE {where}
        GROUP BY ALL
        ORDER BY {kolom_kota}periode
    """
    return _jalankan(sql, params)


def tambah_moving_average(df: pl.DataFrame, jendela: int = 7, kolom: str = "nilai") -> pl.DataFrame:
    """Menambah kolom moving average (Polars) pada hasil tren_temporal.

    Jendela dihitung dalam jumlah baris: dengan interval "hari", jendela=7 berarti
    7 hari; dengan interval "jam", jendela=24 berarti 24 jam. Jika ada kolom `kota`,
    moving average dihitung terpisah untuk tiap kota.
    """
    ekspresi = pl.col(kolom).rolling_mean(window_size=jendela)
    if "kota" in df.columns:
        df = df.sort(["kota", "periode"])
        ekspresi = ekspresi.over("kota")
    else:
        df = df.sort("periode")
    return df.with_columns(ekspresi.round(2).alias(f"ma_{jendela}"))


def tambah_lag(df: pl.DataFrame, lag: int = 12, kolom: str = "nilai") -> pl.DataFrame:
    """Menambah kolom nilai periode sebelumnya dan selisihnya (Polars).

    Contoh: hasil tren_temporal(interval="bulan") dengan lag=12 membandingkan
    tiap bulan dengan bulan yang sama tahun lalu.
    """
    ekspresi = pl.col(kolom).shift(lag)
    if "kota" in df.columns:
        df = df.sort(["kota", "periode"])
        ekspresi = ekspresi.over("kota")
    else:
        df = df.sort("periode")
    return df.with_columns(ekspresi.alias(f"lag_{lag}")).with_columns(
        (pl.col(kolom) - pl.col(f"lag_{lag}")).round(2).alias(f"selisih_lag_{lag}")
    )


@st.cache_data(ttl=TTL_DETIK)
def peringkat_kota_bulanan(f: FilterCuaca, variabel: str = "suhu", n: int = 5) -> pl.DataFrame:
    """Top-N kota per bulan untuk suatu variabel (window function RANK() OVER).

    Returns:
        pl.DataFrame dengan kolom: periode, kota, provinsi, nilai, peringkat.
    """
    where, params = f.ke_sql()
    sql = f"""
        WITH bulanan AS (
            SELECT
                date_trunc('month', waktu_lokal) AS periode,
                kota,
                provinsi,
                {_ekspresi_agregasi(variabel)} AS nilai
            FROM cuaca
            WHERE {where}
            GROUP BY ALL
        )
        SELECT *, RANK() OVER (PARTITION BY periode ORDER BY nilai DESC) AS peringkat
        FROM bulanan
        QUALIFY peringkat <= ?
        ORDER BY periode, peringkat
    """
    return _jalankan(sql, params + [n])


@st.cache_data(ttl=TTL_DETIK)
def hujan_kumulatif_tahunan(f: FilterCuaca) -> pl.DataFrame:
    """Total curah hujan harian dan kumulatifnya per kota per tahun (window function SUM() OVER).

    Returns:
        pl.DataFrame dengan kolom: kota, tahun, tanggal, hujan_mm, hujan_kumulatif_mm.
    """
    where, params = f.ke_sql()
    sql = f"""
        WITH harian AS (
            SELECT kota, tahun, CAST(waktu_lokal AS DATE) AS tanggal, SUM(curah_hujan_mm) AS hujan_mm
            FROM cuaca
            WHERE {where}
            GROUP BY ALL
        )
        SELECT
            *,
            SUM(hujan_mm) OVER (
                PARTITION BY kota, tahun ORDER BY tanggal
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) AS hujan_kumulatif_mm
        FROM harian
        ORDER BY kota, tanggal
    """
    return _jalankan(sql, params)


# ---------------------------------------------------------------------------
# Tab 2: distribusi & anomali
# ---------------------------------------------------------------------------
@st.cache_data(ttl=TTL_DETIK)
def distribusi_per_provinsi(f: FilterCuaca, variabel: str = "suhu") -> pl.DataFrame:
    """Statistik lima angka per provinsi untuk box plot (dihitung di DuckDB).

    Untuk curah hujan, nilai dihitung dari total harian karena sebagian besar jam
    tidak hujan (0 mm) sehingga box plot per jam tidak informatif.

    Returns:
        pl.DataFrame dengan kolom: provinsi, minimum, q1, median, q3, maksimum, rata_rata.
        Bisa langsung dipakai di plotly go.Box(q1=..., median=..., q3=..., lowerfence=..., upperfence=...).
    """
    info = info_variabel(variabel)
    kolom = info["kolom"]
    where, params = f.ke_sql()
    if info["agregasi"] == "total":
        basis = f"""
            SELECT provinsi, SUM({kolom}) AS v
            FROM cuaca
            WHERE {where}
            GROUP BY provinsi, kota, CAST(waktu_lokal AS DATE)
        """
    else:
        basis = f"SELECT provinsi, {kolom} AS v FROM cuaca WHERE {where}"
    sql = f"""
        SELECT
            provinsi,
            MIN(v)                 AS minimum,
            quantile_cont(v, 0.25) AS q1,
            median(v)              AS median,
            quantile_cont(v, 0.75) AS q3,
            MAX(v)                 AS maksimum,
            AVG(v)                 AS rata_rata
        FROM ({basis})
        GROUP BY provinsi
        ORDER BY median DESC
    """
    return _jalankan(sql, params)


@st.cache_data(ttl=TTL_DETIK)
def heatmap_jam_bulan(f: FilterCuaca, variabel: str = "curah_hujan") -> pl.DataFrame:
    """Rata-rata variabel per jam (0–23) × bulan (1–12), sudah di-pivot dengan Polars.

    Untuk curah hujan, nilainya rata-rata mm per jam.

    Returns:
        pl.DataFrame dengan kolom `jam` lalu kolom "1" sampai "12" (bulan).
        Untuk plotly: px.imshow(df.drop("jam").to_numpy(), x=df.columns[1:], y=df["jam"]).
    """
    kolom = info_variabel(variabel)["kolom"]
    where, params = f.ke_sql()
    sql = f"""
        SELECT jam, bulan, AVG({kolom}) AS nilai
        FROM cuaca
        WHERE {where}
        GROUP BY jam, bulan
        ORDER BY jam, bulan
    """
    df_panjang = _jalankan(sql, params).with_columns(pl.col("bulan").cast(pl.Utf8))
    return df_panjang.pivot(on="bulan", index="jam", values="nilai").sort("jam")


@st.cache_data(ttl=TTL_DETIK)
def kejadian_ekstrem(
    f: FilterCuaca,
    variabel: str = "curah_hujan",
    persentil: float = 0.99,
    arah: str = "atas",
    batas: int = 200,
) -> pl.DataFrame:
    """Daftar jam dengan nilai ekstrem beserta z-score terhadap kondisi normal.

    - Ambang ekstrem: persentil (default ke-99) dari data yang sedang difilter.
    - Kondisi normal: rata-rata dan simpangan baku per kota, bulan, dan jam
      selama 2021–2025 (tidak terpengaruh filter tanggal).

    Args:
        arah: "atas" untuk nilai sangat tinggi, "bawah" untuk nilai sangat rendah
            (misalnya suhu paling dingin).
        batas: Jumlah maksimum baris yang dikembalikan.

    Returns:
        pl.DataFrame dengan kolom: waktu_lokal, provinsi, kota, nilai, rata_normal,
        z_score, ambang.
    """
    if arah not in ("atas", "bawah"):
        raise ValueError("arah harus 'atas' atau 'bawah'")
    kolom = info_variabel(variabel)["kolom"]
    where, params = f.ke_sql()
    q = persentil if arah == "atas" else 1 - persentil
    pembanding = ">=" if arah == "atas" else "<="
    urutan = "DESC" if arah == "atas" else "ASC"
    sql = f"""
        WITH data AS (
            SELECT waktu_lokal, provinsi, kota, bulan, jam, {kolom} AS nilai
            FROM cuaca
            WHERE {where}
        ),
        normal AS (
            SELECT kota, bulan, jam, AVG({kolom}) AS rata_normal, STDDEV_SAMP({kolom}) AS sd_normal
            FROM cuaca
            WHERE kota IN (SELECT DISTINCT kota FROM data)
            GROUP BY kota, bulan, jam
        ),
        ambang AS (
            SELECT quantile_cont(nilai, ?) AS ambang FROM data
        )
        SELECT
            d.waktu_lokal,
            d.provinsi,
            d.kota,
            d.nilai,
            ROUND(n.rata_normal, 2) AS rata_normal,
            ROUND((d.nilai - n.rata_normal) / NULLIF(n.sd_normal, 0), 2) AS z_score,
            a.ambang
        FROM data d
        JOIN normal n USING (kota, bulan, jam)
        CROSS JOIN ambang a
        WHERE d.nilai {pembanding} a.ambang
        ORDER BY z_score {urutan} NULLS LAST
        LIMIT ?
    """
    return _jalankan(sql, params + [q, batas])


# ---------------------------------------------------------------------------
# Tab 3: peta
# ---------------------------------------------------------------------------
@st.cache_data(ttl=TTL_DETIK)
def ringkasan_per_kota(f: FilterCuaca, variabel: str = "suhu") -> pl.DataFrame:
    """Nilai variabel per kota beserta koordinat dan jumlah jam hujan lebat, untuk peta.

    Untuk curah hujan, `nilai` adalah total hujan kota itu selama periode filter.

    Returns:
        pl.DataFrame dengan kolom: kota, provinsi, wilayah, lat, lon, nilai, jam_hujan_lebat.
    """
    where, params = f.ke_sql()
    sql = f"""
        SELECT
            kota,
            provinsi,
            wilayah,
            ANY_VALUE(lat) AS lat,
            ANY_VALUE(lon) AS lon,
            {_ekspresi_agregasi(variabel)} AS nilai,
            SUM(CASE WHEN kategori_cuaca = ? THEN 1 ELSE 0 END) AS jam_hujan_lebat
        FROM cuaca
        WHERE {where}
        GROUP BY kota, provinsi, wilayah
        ORDER BY nilai DESC
    """
    # Tanda ? untuk kategori muncul lebih dulu di teks SQL, jadi parameternya di depan.
    return _jalankan(sql, [KATEGORI_HUJAN_LEBAT] + params)


# ---------------------------------------------------------------------------
# Tab 4: tabel detail & unduhan
# ---------------------------------------------------------------------------
@st.cache_data(ttl=TTL_DETIK)
def data_detail(f: FilterCuaca, batas: int = 10_000) -> pl.DataFrame:
    """Cuplikan data per jam yang sudah difilter, maksimal `batas` baris."""
    where, params = f.ke_sql()
    sql = f"""
        SELECT
            waktu_lokal, zona_waktu, provinsi, kota, suhu_c, suhu_terasa_c, kelembapan_pct,
            curah_hujan_mm, tutupan_awan_pct, tekanan_hpa, kecepatan_angin_kmh,
            hembusan_angin_kmh, kategori_cuaca
        FROM cuaca
        WHERE {where}
        ORDER BY waktu_lokal, kota
        LIMIT ?
    """
    return _jalankan(sql, params + [batas])


@st.cache_data(ttl=TTL_DETIK)
def ringkasan_harian(f: FilterCuaca) -> pl.DataFrame:
    """Ringkasan harian per kota untuk diunduh sebagai CSV.

    Contoh di app.py:
        st.download_button("Unduh CSV", ringkasan_harian(f).write_csv(), "ringkasan_cuaca.csv")
    """
    where, params = f.ke_sql()
    sql = f"""
        SELECT
            CAST(waktu_lokal AS DATE)                AS tanggal,
            provinsi,
            kota,
            ROUND(AVG(suhu_c), 2)                    AS suhu_rata_c,
            ROUND(MIN(suhu_c), 2)                    AS suhu_min_c,
            ROUND(MAX(suhu_c), 2)                    AS suhu_maks_c,
            ROUND(SUM(curah_hujan_mm), 2)            AS hujan_total_mm,
            ROUND(AVG(kelembapan_pct), 1)            AS kelembapan_rata_pct,
            ROUND(AVG(kecepatan_angin_kmh), 2)       AS angin_rata_kmh,
            SUM(CASE WHEN kategori_cuaca = ? THEN 1 ELSE 0 END) AS jam_hujan_lebat
        FROM cuaca
        WHERE {where}
        GROUP BY ALL
        ORDER BY tanggal, kota
    """
    return _jalankan(sql, [KATEGORI_HUJAN_LEBAT] + params)


# ---------------------------------------------------------------------------
# Optimasi partisi (dijalankan manual, bukan dari dashboard)
# ---------------------------------------------------------------------------
def buat_partisi_per_tahun(tujuan: Path = PARTISI_PATH) -> Path:
    """Menyalin dataset menjadi folder Parquet yang dipartisi per tahun (tahun=2021/, ...).

    Setelah folder ini ada, get_koneksi() otomatis membacanya dengan hive_partitioning,
    sehingga kueri dengan filter tahun hanya membuka partisi yang relevan.

    Jalankan sekali dari terminal (di folder repo):
        python -c "from src.queries import buat_partisi_per_tahun; buat_partisi_per_tahun()"
    """
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset tidak ditemukan di {DATA_PATH}")
    sumber = DATA_PATH.as_posix().replace("'", "''")
    target = tujuan.as_posix().replace("'", "''")
    con = duckdb.connect()
    try:
        con.execute(
            f"""
            COPY (SELECT * FROM read_parquet('{sumber}'))
            TO '{target}'
            (FORMAT PARQUET, PARTITION_BY (tahun), COMPRESSION ZSTD, OVERWRITE_OR_IGNORE true)
            """
        )
    finally:
        con.close()
    return tujuan