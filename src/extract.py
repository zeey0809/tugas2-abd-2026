"""
Skrip ekstraksi data cuaca per jam 38 ibu kota provinsi Indonesia
dari Open-Meteo Historical Weather API (reanalisis ERA5).

Hasil akhir : data/cuaca_indonesia.parquet  (~1,67 juta baris)
Data mentah : data/raw/<kode>_<tahun>.parquet  (cache per kota per tahun)

Cara pakai (dari root repo):
    python src/extract.py

Catatan:
- Skrip bisa dihentikan dan dijalankan ulang; file mentah yang sudah ada dilewati.
- API gratis Open-Meteo dibatasi 5.000 panggilan/jam dan 10.000/hari.
  Permintaan 1 tahun data dihitung kira-kira 26 panggilan, jadi total
  unduhan (38 kota x 5 tahun) sekitar 5.000 panggilan. Karena itu ada
  jeda antar permintaan, dan proses penuh memakan waktu sekitar 1,5 jam.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import polars as pl

# ---------------------------------------------------------------------------
# Konfigurasi
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUTPUT_FILE = ROOT / "data" / "cuaca_indonesia.parquet"

API_URL = "https://archive-api.open-meteo.com/v1/archive"
TAHUN_MULAI = 2021
TAHUN_AKHIR = 2025
JEDA_DETIK = 25  # jeda antar permintaan agar tidak melewati batas per jam

# Maksimal 10 variabel agar bobot panggilan API tidak bertambah
VARIABEL = [
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "precipitation",
    "weather_code",
    "cloud_cover",
    "surface_pressure",
    "wind_speed_10m",
    "wind_gusts_10m",
]

# Nama kolom dalam bahasa Indonesia
RENAME = {
    "temperature_2m": "suhu_c",
    "relative_humidity_2m": "kelembapan_pct",
    "apparent_temperature": "suhu_terasa_c",
    "precipitation": "curah_hujan_mm",
    "weather_code": "kode_cuaca",
    "cloud_cover": "tutupan_awan_pct",
    "surface_pressure": "tekanan_hpa",
    "wind_speed_10m": "kecepatan_angin_kmh",
    "wind_gusts_10m": "hembusan_angin_kmh",
}

# (kode, provinsi, ibu kota, pulau/wilayah, zona waktu, offset UTC, lat, lon)
LOKASI = [
    ("ACEH", "Aceh", "Banda Aceh", "Sumatera", "WIB", 7, 5.55, 95.32),
    ("SUMUT", "Sumatera Utara", "Medan", "Sumatera", "WIB", 7, 3.59, 98.67),
    ("SUMBAR", "Sumatera Barat", "Padang", "Sumatera", "WIB", 7, -0.95, 100.35),
    ("RIAU", "Riau", "Pekanbaru", "Sumatera", "WIB", 7, 0.51, 101.45),
    ("KEPRI", "Kepulauan Riau", "Tanjung Pinang", "Sumatera", "WIB", 7, 0.92, 104.45),
    ("JAMBI", "Jambi", "Jambi", "Sumatera", "WIB", 7, -1.61, 103.61),
    ("SUMSEL", "Sumatera Selatan", "Palembang", "Sumatera", "WIB", 7, -2.98, 104.76),
    ("BABEL", "Kepulauan Bangka Belitung", "Pangkal Pinang", "Sumatera", "WIB", 7, -2.13, 106.11),
    ("BENGKULU", "Bengkulu", "Bengkulu", "Sumatera", "WIB", 7, -3.80, 102.27),
    ("LAMPUNG", "Lampung", "Bandar Lampung", "Sumatera", "WIB", 7, -5.43, 105.26),
    ("DKI", "DKI Jakarta", "Jakarta", "Jawa", "WIB", 7, -6.21, 106.85),
    ("BANTEN", "Banten", "Serang", "Jawa", "WIB", 7, -6.12, 106.15),
    ("JABAR", "Jawa Barat", "Bandung", "Jawa", "WIB", 7, -6.92, 107.61),
    ("JATENG", "Jawa Tengah", "Semarang", "Jawa", "WIB", 7, -6.97, 110.42),
    ("DIY", "DI Yogyakarta", "Yogyakarta", "Jawa", "WIB", 7, -7.80, 110.36),
    ("JATIM", "Jawa Timur", "Surabaya", "Jawa", "WIB", 7, -7.25, 112.75),
    ("BALI", "Bali", "Denpasar", "Bali & Nusa Tenggara", "WITA", 8, -8.65, 115.22),
    ("NTB", "Nusa Tenggara Barat", "Mataram", "Bali & Nusa Tenggara", "WITA", 8, -8.58, 116.12),
    ("NTT", "Nusa Tenggara Timur", "Kupang", "Bali & Nusa Tenggara", "WITA", 8, -10.18, 123.61),
    ("KALBAR", "Kalimantan Barat", "Pontianak", "Kalimantan", "WIB", 7, -0.03, 109.33),
    ("KALTENG", "Kalimantan Tengah", "Palangka Raya", "Kalimantan", "WIB", 7, -2.21, 113.92),
    ("KALSEL", "Kalimantan Selatan", "Banjarbaru", "Kalimantan", "WITA", 8, -3.44, 114.83),
    ("KALTIM", "Kalimantan Timur", "Samarinda", "Kalimantan", "WITA", 8, -0.50, 117.15),
    ("KALTARA", "Kalimantan Utara", "Tanjung Selor", "Kalimantan", "WITA", 8, 2.84, 117.37),
    ("SULUT", "Sulawesi Utara", "Manado", "Sulawesi", "WITA", 8, 1.47, 124.84),
    ("GORONTALO", "Gorontalo", "Gorontalo", "Sulawesi", "WITA", 8, 0.54, 123.06),
    ("SULTENG", "Sulawesi Tengah", "Palu", "Sulawesi", "WITA", 8, -0.90, 119.87),
    ("SULBAR", "Sulawesi Barat", "Mamuju", "Sulawesi", "WITA", 8, -2.68, 118.89),
    ("SULSEL", "Sulawesi Selatan", "Makassar", "Sulawesi", "WITA", 8, -5.15, 119.43),
    ("SULTRA", "Sulawesi Tenggara", "Kendari", "Sulawesi", "WITA", 8, -3.97, 122.51),
    ("MALUKU", "Maluku", "Ambon", "Maluku", "WIT", 9, -3.70, 128.18),
    ("MALUT", "Maluku Utara", "Sofifi", "Maluku", "WIT", 9, 0.74, 127.56),
    ("PAPUA", "Papua", "Jayapura", "Papua", "WIT", 9, -2.53, 140.72),
    ("PABAR", "Papua Barat", "Manokwari", "Papua", "WIT", 9, -0.86, 134.06),
    ("PBD", "Papua Barat Daya", "Sorong", "Papua", "WIT", 9, -0.88, 131.26),
    ("PAPTENG", "Papua Tengah", "Nabire", "Papua", "WIT", 9, -3.37, 135.50),
    ("PAPEG", "Papua Pegunungan", "Wamena", "Papua", "WIT", 9, -4.10, 138.95),
    ("PAPSEL", "Papua Selatan", "Merauke", "Papua", "WIT", 9, -8.49, 140.40),
]


# ---------------------------------------------------------------------------
# Ekstraksi
# ---------------------------------------------------------------------------
def ambil_json(lat: float, lon: float, tahun: int, maks_coba: int = 5) -> dict:
    """Panggil API untuk satu lokasi selama satu tahun, dengan retry."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": f"{tahun}-01-01",
        "end_date": f"{tahun}-12-31",
        "hourly": ",".join(VARIABEL),
        "timezone": "GMT",
        "wind_speed_unit": "kmh",
    }
    url = f"{API_URL}?{urllib.parse.urlencode(params)}"

    for percobaan in range(1, maks_coba + 1):
        try:
            with urllib.request.urlopen(url, timeout=120) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as e:
            # 429 = kena batas kuota; tunggu lebih lama
            tunggu = 600 if e.code == 429 else 30 * percobaan
            print(f"    HTTP {e.code}, coba lagi dalam {tunggu} detik...")
            time.sleep(tunggu)
        except (urllib.error.URLError, TimeoutError) as e:
            tunggu = 30 * percobaan
            print(f"    Gagal ({e}), coba lagi dalam {tunggu} detik...")
            time.sleep(tunggu)
    raise RuntimeError(f"Gagal mengambil data ({lat}, {lon}) tahun {tahun}")


def json_ke_dataframe(data: dict, lokasi: tuple) -> pl.DataFrame:
    """Ubah respons JSON API menjadi DataFrame Polars."""
    kode, provinsi, kota, wilayah, zona, offset, lat, lon = lokasi
    hourly = data["hourly"]
    return pl.DataFrame(hourly).with_columns(
        # samakan tipe data semua variabel agar file antar tahun bisa digabung
        pl.col(VARIABEL).cast(pl.Float64),
        pl.lit(kode).alias("kode_provinsi"),
        pl.lit(provinsi).alias("provinsi"),
        pl.lit(kota).alias("kota"),
        pl.lit(wilayah).alias("wilayah"),
        pl.lit(zona).alias("zona_waktu"),
        pl.lit(offset).cast(pl.Int8).alias("offset_utc"),
        pl.lit(lat).alias("lat"),
        pl.lit(lon).alias("lon"),
    )


def unduh_semua() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    total = len(LOKASI) * (TAHUN_AKHIR - TAHUN_MULAI + 1)
    n = 0
    for lokasi in LOKASI:
        kode, _, kota, *_, lat, lon = lokasi
        for tahun in range(TAHUN_MULAI, TAHUN_AKHIR + 1):
            n += 1
            path = RAW_DIR / f"{kode}_{tahun}.parquet"
            if path.exists():
                print(f"[{n}/{total}] {kota} {tahun}: sudah ada, dilewati")
                continue
            print(f"[{n}/{total}] {kota} {tahun}: mengunduh...")
            data = ambil_json(lat, lon, tahun)
            json_ke_dataframe(data, lokasi).write_parquet(path)
            time.sleep(JEDA_DETIK)


# ---------------------------------------------------------------------------
# Transformasi & pembersihan
# ---------------------------------------------------------------------------
def kategori_cuaca(kode: pl.Expr) -> pl.Expr:
    """Kelompokkan kode cuaca WMO menjadi kategori bahasa Indonesia."""
    return (
        pl.when(kode.is_in([0, 1])).then(pl.lit("Cerah"))
        .when(kode.is_in([2, 3])).then(pl.lit("Berawan"))
        .when(kode.is_in([45, 48])).then(pl.lit("Berkabut"))
        .when(kode.is_between(51, 57)).then(pl.lit("Gerimis"))
        .when(kode.is_in([61, 66, 80])).then(pl.lit("Hujan Ringan"))
        .when(kode.is_in([63, 81])).then(pl.lit("Hujan Sedang"))
        .when(kode.is_in([65, 67, 82])).then(pl.lit("Hujan Lebat"))
        .when(kode.is_between(95, 99)).then(pl.lit("Badai Petir"))
        .otherwise(pl.lit("Lainnya"))
    )


def gabung_dan_bersihkan() -> pl.DataFrame:
    lf = (
        pl.scan_parquet(RAW_DIR / "*.parquet")
        .rename(RENAME)
        .with_columns(
            pl.col("time").str.to_datetime("%Y-%m-%dT%H:%M").alias("waktu_utc"),
        )
        .with_columns(
            (pl.col("waktu_utc") + pl.duration(hours=pl.col("offset_utc").cast(pl.Int64))).alias("waktu_lokal"),
            pl.col("kode_cuaca", "kelembapan_pct", "tutupan_awan_pct").cast(pl.Int16),
        )
        .with_columns(
            pl.col("waktu_lokal").dt.year().cast(pl.Int16).alias("tahun"),
            pl.col("waktu_lokal").dt.month().cast(pl.Int8).alias("bulan"),
            pl.col("waktu_lokal").dt.hour().cast(pl.Int8).alias("jam"),
            kategori_cuaca(pl.col("kode_cuaca")).alias("kategori_cuaca"),
        )
        .drop("time")
        .drop_nulls(subset=["suhu_c"])
        .unique(subset=["kode_provinsi", "waktu_utc"])
        .sort(["kode_provinsi", "waktu_utc"])
        .select(
            "waktu_utc", "waktu_lokal", "tahun", "bulan", "jam",
            "kode_provinsi", "provinsi", "kota", "wilayah", "zona_waktu",
            "lat", "lon",
            "suhu_c", "suhu_terasa_c", "kelembapan_pct", "curah_hujan_mm",
            "tutupan_awan_pct", "tekanan_hpa",
            "kecepatan_angin_kmh", "hembusan_angin_kmh",
            "kode_cuaca", "kategori_cuaca",
        )
    )
    return lf.collect()


def main() -> None:
    print("=== Tahap 1: Ekstraksi dari Open-Meteo ===")
    unduh_semua()

    print("\n=== Tahap 2: Transformasi & pembersihan ===")
    df = gabung_dan_bersihkan()
    df.write_parquet(OUTPUT_FILE, compression="zstd")

    ukuran_mb = OUTPUT_FILE.stat().st_size / 1_048_576
    print(f"\nSelesai: {OUTPUT_FILE}")
    print(f"Jumlah baris : {df.height:,}")
    print(f"Jumlah kolom : {df.width}")
    print(f"Ukuran file  : {ukuran_mb:.1f} MB")


if __name__ == "__main__":
    main()