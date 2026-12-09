from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from src.queries import (
    FilterCuaca,
    daftar_kategori,
    daftar_lokasi,
    data_detail,
    distribusi_per_provinsi,
    heatmap_jam_bulan,
    kejadian_ekstrem,
    kpi_ringkasan,
    ringkasan_harian,
    ringkasan_per_kota,
    tambah_moving_average,
    tren_temporal,
)
from src.utils import (
    TANGGAL_MAX,
    TANGGAL_MIN,
    VARIABEL,
    WILAYAH,
    cek_file_data,
    format_delta,
    format_nilai,
    format_persen,
    info_variabel,
)

# ---------------------------------------------------------------------------
# Konfigurasi halaman & tema visual
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="CuacaNusa — Analitik Cuaca Indonesia (2021–2025)",
    page_icon="🌤️",
    layout="wide",
)

st.markdown(
    """
    <style>
        .cuacanusa-hero {
            background: linear-gradient(120deg, #0f4c81 0%, #0d9488 55%, #f59e0b 100%);
            padding: 1.25rem 1.5rem;
            border-radius: 14px;
            color: #ffffff;
            margin-bottom: 1rem;
            box-shadow: 0 6px 20px rgba(13, 148, 136, 0.22);
        }
        .cuacanusa-hero h1 {
            margin: 0;
            font-size: 1.85rem;
            font-weight: 700;
            color: #ffffff;
        }
        .cuacanusa-hero p {
            margin: 0.35rem 0 0 0;
            font-size: 0.95rem;
            color: rgba(255, 255, 255, 0.92);
        }
        div[data-testid="stMetric"] {
            background: linear-gradient(145deg, rgba(30, 41, 59, 0.85), rgba(15, 23, 42, 0.92));
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-left: 5px solid #38bdf8;
            border-radius: 12px;
            padding: 0.85rem 1rem;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.16);
        }
        div[data-testid="stColumn"]:nth-of-type(1) div[data-testid="stMetric"] {
            border-left-color: #fb923c;
        }
        div[data-testid="stColumn"]:nth-of-type(2) div[data-testid="stMetric"] {
            border-left-color: #38bdf8;
        }
        div[data-testid="stColumn"]:nth-of-type(3) div[data-testid="stMetric"] {
            border-left-color: #f43f5e;
        }
        div[data-testid="stColumn"]:nth-of-type(4) div[data-testid="stMetric"] {
            border-left-color: #2dd4bf;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 10px 10px 0 0;
            padding: 8px 16px;
            font-weight: 600;
        }
        .stDownloadButton button {
            background: linear-gradient(90deg, #0d9488, #0284c7);
            color: white;
            border: none;
            border-radius: 8px;
            font-weight: 600;
        }
    </style>
    <div class="cuacanusa-hero">
        <h1>🌤️ CuacaNusa — Dashboard Analitik Cuaca 38 Ibu Kota Provinsi</h1>
        <p>Eksplorasi iklim per jam Open-Meteo ERA5 (1 Januari 2021 – 31 Desember 2025) • DuckDB, Polars & Plotly</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if not cek_file_data():
    st.error(
        "File dataset `data/cuaca_indonesia.parquet` belum ditemukan. "
        "Pastikan file sudah diunduh sesuai petunjuk di `data/README.md`."
    )
    st.stop()


def gaya_chart(fig: go.Figure, judul: str = "", tinggi: int = 440) -> go.Figure:
    fig.update_layout(
        title={"text": judul, "font": {"size": 16, "color": "#f8fafc"}},
        paper_bgcolor="rgba(15, 23, 42, 0.35)",
        plot_bgcolor="rgba(15, 23, 42, 0.55)",
        font={"color": "#e2e8f0"},
        height=tinggi,
        margin={"l": 45, "r": 25, "t": 55, "b": 45},
    )
    fig.update_xaxes(showgrid=True, gridcolor="rgba(148, 163, 184, 0.14)")
    fig.update_yaxes(showgrid=True, gridcolor="rgba(148, 163, 184, 0.14)")
    return fig


# ---------------------------------------------------------------------------
# Sidebar: Filter Interaktif
# ---------------------------------------------------------------------------
df_lokasi = daftar_lokasi()
opsi_kategori = daftar_kategori()

with st.sidebar:
    st.header("🎛️ Filter Data")

    pilihan_wilayah = st.multiselect(
        "Wilayah",
        options=WILAYAH,
        default=[],
        key="filter_wilayah",
        help="Kosongkan untuk menampilkan seluruh Indonesia.",
    )

    if pilihan_wilayah:
        df_kota_tersedia = df_lokasi.filter(pl.col("wilayah").is_in(pilihan_wilayah))
    else:
        df_kota_tersedia = df_lokasi
    opsi_kota = df_kota_tersedia["kota"].to_list()

    pilihan_kota = st.multiselect(
        "Provinsi / Kota",
        options=opsi_kota,
        default=[],
        key="filter_kota",
        help="Setiap provinsi diwakili oleh ibu kotanya.",
    )

    rentang_tanggal = st.slider(
        "Rentang Tanggal",
        min_value=TANGGAL_MIN,
        max_value=TANGGAL_MAX,
        value=(TANGGAL_MIN, TANGGAL_MAX),
        format="DD/MM/YYYY",
        key="filter_tanggal",
    )

    variabel_utama = st.selectbox(
        "Variabel Cuaca Utama",
        options=list(VARIABEL.keys()),
        index=0,
        format_func=lambda k: f"{VARIABEL[k]['label']} ({VARIABEL[k]['satuan']})",
        key="filter_variabel",
    )

    pilihan_kategori = st.multiselect(
        "Kategori Cuaca",
        options=opsi_kategori,
        default=[],
        key="filter_kategori",
    )

f = FilterCuaca(
    wilayah=pilihan_wilayah,
    kota=pilihan_kota,
    tanggal_mulai=rentang_tanggal[0],
    tanggal_akhir=rentang_tanggal[1],
    kategori=pilihan_kategori,
)

info_var = info_variabel(variabel_utama)
label_var = f"{info_var['label']} ({info_var['satuan']})"

# ---------------------------------------------------------------------------
# Header: 4 Kartu Metrik KPI
# ---------------------------------------------------------------------------
kpi = kpi_ringkasan(f)
jumlah_jam = kpi.get("jumlah_jam") or 0

col1, col2, col3, col4 = st.columns(4)

if jumlah_jam == 0:
    col1.metric("🌡️ Suhu Rata-Rata", "-")
    col2.metric("🌧️ Total Curah Hujan", "-")
    col3.metric("🔥 Rekor Suhu Tertinggi", "-")
    col4.metric("☔ Persentase Jam Hujan", "-")
    st.warning(
        "Tidak ada data yang sesuai dengan kombinasi filter saat ini. "
        "Coba ubah rentang tanggal, wilayah, atau kategori cuaca di sidebar."
    )
    st.stop()

with col1:
    st.metric(
        label="🌡️ Suhu Rata-Rata",
        value=format_nilai(kpi["suhu_rata"], "°C", desimal=1),
        delta=format_delta(kpi["suhu_rata_delta"], "°C vs thn lalu", desimal=1),
    )

with col2:
    st.metric(
        label="🌧️ Total Curah Hujan",
        value=format_nilai(kpi["hujan_total_mm"], "mm", desimal=1),
        delta=f"Rata-rata {format_nilai(kpi['hujan_per_kota_mm'], 'mm/kota', desimal=1)}",
        delta_color="off",
    )

with col3:
    waktu_maks = str(kpi["suhu_maks_waktu"])[:16] if kpi["suhu_maks_waktu"] else "-"
    st.metric(
        label="🔥 Rekor Suhu Tertinggi",
        value=format_nilai(kpi["suhu_maks"], "°C", desimal=1),
        delta=f"{kpi['suhu_maks_kota']} • {waktu_maks}",
        delta_color="off",
    )

with col4:
    st.metric(
        label="☔ Persentase Jam Hujan",
        value=format_persen(kpi["persen_jam_hujan"], desimal=1),
        delta=f"Dari {kpi['jumlah_jam']:,}".replace(",", ".") + " jam observasi",
        delta_color="off",
    )

st.write("")

# ---------------------------------------------------------------------------
# Panel Visualisasi Utama (4 Tab)
# ---------------------------------------------------------------------------
tab1, tab2, tab3, tab4 = st.tabs([
    "📈 Tren Temporal",
    "📊 Distribusi & Anomali",
    "🗺️ Peta Wilayah",
    "📋 Tabel Data Detail",
])

# === TAB 1: TREN TEMPORAL ===
with tab1:
    st.subheader(f"Tren Temporal — {label_var}")

    c_int, c_ma, c_kota = st.columns([1, 1, 1])
    with c_int:
        interval = st.selectbox(
            "Interval Agregasi",
            options=["hari", "minggu", "bulan", "tahun", "jam"],
            index=0,
            key="t1_interval",
            help="Gunakan 'jam' hanya jika rentang tanggal cukup pendek.",
        )
    with c_ma:
        jendela_default = 24 if interval == "jam" else 7
        jendela_ma = st.number_input(
            "Jendela Moving Average",
            min_value=2,
            max_value=60,
            value=jendela_default,
            step=1,
            key="t1_ma",
        )
    with c_kota:
        bisa_per_kota = 1 <= len(pilihan_kota) <= 8
        mode_per_kota = st.checkbox(
            "Pisahkan garis per kota",
            value=bisa_per_kota,
            disabled=len(pilihan_kota) == 0,
            key="t1_per_kota",
            help="Pilih minimal 1 kota di sidebar untuk membandingkan antar kota.",
        )

    df_tren = tren_temporal(
        f,
        variabel=variabel_utama,
        interval=interval,
        per_kota=mode_per_kota,
    )

    if df_tren.is_empty():
        st.info("Data tren kosong untuk filter saat ini.")
    else:
        df_tren_ma = tambah_moving_average(df_tren, jendela=int(jendela_ma))
        pdf_tren = df_tren_ma.to_pandas()
        kolom_ma = f"ma_{int(jendela_ma)}"
        palet_kota = px.colors.qualitative.Vivid

        if mode_per_kota and "kota" in pdf_tren.columns:
            fig_tren = px.line(
                pdf_tren,
                x="periode",
                y="nilai",
                color="kota",
                color_discrete_sequence=palet_kota,
                labels={"periode": "Waktu", "nilai": label_var, "kota": "Kota"},
            )
            gaya_chart(
                fig_tren,
                f"Perbandingan {label_var} per Kota (Interval: {interval})",
                tinggi=470,
            )
        else:
            fig_tren = go.Figure()
            fig_tren.add_trace(
                go.Scatter(
                    x=pdf_tren["periode"],
                    y=pdf_tren["nilai"],
                    mode="lines",
                    name=f"Nilai ({interval})",
                    line={"color": "#38bdf8", "width": 1.6},
                    opacity=0.5,
                )
            )
            fig_tren.add_trace(
                go.Scatter(
                    x=pdf_tren["periode"],
                    y=pdf_tren[kolom_ma],
                    mode="lines",
                    name=f"Moving Average ({int(jendela_ma)})",
                    line={"color": "#fb923c", "width": 2.8},
                )
            )
            gaya_chart(
                fig_tren,
                f"Tren {label_var} & Moving Average ({int(jendela_ma)} {interval})",
                tinggi=470,
            )
            fig_tren.update_layout(xaxis_title="Waktu", yaxis_title=label_var)

        fig_tren.update_layout(xaxis_rangeslider_visible=True, hovermode="x unified")
        st.plotly_chart(fig_tren, use_container_width=True)

# === TAB 2: DISTRIBUSI & ANOMALI ===
with tab2:
    st.subheader(f"Distribusi per Provinsi — {label_var}")
    df_dist = distribusi_per_provinsi(f, variabel=variabel_utama)

    if df_dist.is_empty():
        st.info("Data distribusi tidak tersedia untuk filter saat ini.")
    else:
        pdf_dist = df_dist.to_pandas()
        palet_box = px.colors.qualitative.Vivid
        fig_box = go.Figure()

        for idx, row in pdf_dist.iterrows():
            warna_item = palet_box[idx % len(palet_box)]
            fig_box.add_trace(
                go.Box(
                    x=[row["provinsi"]],
                    q1=[row["q1"]],
                    median=[row["median"]],
                    q3=[row["q3"]],
                    lowerfence=[row["minimum"]],
                    upperfence=[row["maksimum"]],
                    mean=[row["rata_rata"]],
                    name=str(row["provinsi"]),
                    marker={"color": warna_item},
                    line={"color": warna_item, "width": 2},
                    fillcolor=warna_item,
                    opacity=0.75,
                    showlegend=False,
                )
            )

        gaya_chart(
            fig_box,
            f"Sebaran Statistik (Min, Q1, Median, Q3, Max) {label_var} per Provinsi",
            tinggi=470,
        )
        fig_box.update_layout(
            xaxis_title="Provinsi",
            yaxis_title=label_var,
            xaxis_tickangle=-40,
        )
        st.plotly_chart(fig_box, use_container_width=True) 

# === TAB 3: PETA WILAYAH / SPASIAL ===
with tab3:
    st.subheader(f"Peta Sebaran Spasial 38 Ibu Kota Provinsi — {label_var}")
    df_kota = ringkasan_per_kota(f, variabel=variabel_utama)

    if df_kota.is_empty():
        st.info("Data spasial tidak tersedia untuk filter saat ini.")
    else:
        pdf_kota = df_kota.to_pandas()
        pdf_kota["ukuran_titik"] = pdf_kota["jam_hujan_lebat"].clip(lower=1)

        fig_map = px.scatter_map(
            pdf_kota,
            lat="lat",
            lon="lon",
            color="nilai",
            size="ukuran_titik",
            size_max=28,
            hover_name="kota",
            hover_data={
                "provinsi": True,
                "wilayah": True,
                "nilai": ":.2f",
                "jam_hujan_lebat": True,
                "lat": False,
                "lon": False,
                "ukuran_titik": False,
            },
            color_continuous_scale="Turbo",
            map_style="open-street-map",
            zoom=3.8,
            center={"lat": -2.5, "lon": 118.0},
            labels={
                "nilai": label_var,
                "jam_hujan_lebat": "Jam Hujan Lebat",
            },
        )
        gaya_chart(
            fig_map,
            f"Warna: {label_var} | Ukuran Titik: Frekuensi Jam Hujan Lebat",
            tinggi=540,
        )
        fig_map.update_layout(margin={"r": 10, "t": 50, "l": 10, "b": 10})
        st.plotly_chart(fig_map, use_container_width=True)

# === TAB 4: TABEL DATA DETAIL & UNDUH CSV ===
with tab4:
    st.subheader("Cuplikan Data Detail (Maksimal 10.000 Baris)")
    df_det = data_detail(f, batas=10_000)
    st.dataframe(df_det.to_pandas(), use_container_width=True, height=430)

    st.subheader("Unduh Ringkasan Harian (CSV)")
    st.caption(
        "File CSV berisi ringkasan harian per kota (suhu rata-rata/min/maks, total hujan, "
        "kelembapan, angin, dan jumlah jam hujan lebat) sesuai filter yang aktif."
    )
    df_ringkas = ringkasan_harian(f)
    st.download_button(
        label="⬇️ Unduh Ringkasan Cuaca (.csv)",
        data=df_ringkas.write_csv(),
        file_name="cuacanusa_ringkasan_harian.csv",
        mime="text/csv",
    ) 