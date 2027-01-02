from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text

import bulk
from logic import hitung
from pdf import NAMA_BULAN, buat_pdf

st.set_page_config(page_title="Catatan Gas Toko", page_icon="🔥", layout="wide")


def rahasia(nama, bawaan):
    try:
        return st.secrets[nama]
    except (KeyError, FileNotFoundError):
        return bawaan


if not st.session_state.get("masuk"):
    st.title("🔥 Catatan Gas Toko")
    with st.form("login"):
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")
        if st.form_submit_button("Masuk", type="primary"):
            if u == rahasia("USERNAME", "user") and p == rahasia("PASSWORD", "user2027"):
                st.session_state.masuk = True
                st.rerun()
            st.error("Username atau password salah.")
    st.stop()

if st.sidebar.button("Keluar"):
    st.session_state.clear()
    st.rerun()


@st.cache_resource
def db():
    try:
        url = st.secrets["DATABASE_URL"]
    except (KeyError, FileNotFoundError):
        url = "sqlite:///gas.db"
    engine = create_engine(url, pool_pre_ping=True)
    with engine.begin() as c:
        c.execute(text("CREATE TABLE IF NOT EXISTS gas (tgl TEXT PRIMARY KEY, "
                       "arman INTEGER, mardiah INTEGER, datang INTEGER)"))
    return engine


def jalankan(sql, **p):
    with db().begin() as c:
        c.execute(text(sql), p)


def status(x):
    if pd.isna(x):
        return "Belum datang"
    if x < 0:
        return f"Kurang {-x}"
    return f"Lebih {x}" if x > 0 else "Pas"


def warna(s):
    if s.startswith("Kurang"):
        return "color:#c62828;font-weight:600"
    if s.startswith("Lebih"):
        return "color:#1565c0;font-weight:600"
    return "color:#2e7d32" if s == "Pas" else ""


st.title("🔥 Catatan Gas Toko")
if db().url.drivername.startswith("sqlite"):
    st.warning("Data masih disimpan di file lokal. Sebelum dipublish, isi DATABASE_URL "
               "di Secrets supaya data tidak hilang.")

data = pd.read_sql("SELECT * FROM gas", db())
hari_ini = datetime.now(ZoneInfo("Asia/Jakarta")).date()

tab_input, tab_rekap, tab_bulan, tab_pdf = st.tabs(
    ["✏️ Input", "📋 Rekap harian", "📊 Bulanan", "📄 PDF"])

with tab_input:
    tgl = st.date_input("Tanggal", hari_ini, format="DD/MM/YYYY")
    key = tgl.isoformat()
    lama = data[data.tgl == key]
    ada = not lama.empty
    nilai = lama.iloc[0] if ada else {"arman": 0, "mardiah": 0, "datang": 0}
    if ada:
        st.info("Tanggal ini sudah ada datanya. Ubah angkanya lalu simpan.")
    with st.form(f"form-{key}"):
        a, b, c = st.columns(3)
        arman = a.number_input("Kuota Arman", 0, step=1, value=int(nilai["arman"]), key=f"a{key}")
        mardiah = b.number_input("Kuota Mardiah", 0, step=1, value=int(nilai["mardiah"]), key=f"m{key}")
        datang = c.number_input("Gas datang (0 = belum datang)", 0, step=1,
                                value=int(nilai["datang"]), key=f"d{key}")
        if st.form_submit_button("Simpan", type="primary", use_container_width=True):
            jalankan("INSERT INTO gas VALUES (:t,:a,:m,:d) ON CONFLICT (tgl) DO UPDATE SET "
                     "arman=excluded.arman, mardiah=excluded.mardiah, datang=excluded.datang",
                     t=key, a=arman, m=mardiah, d=datang)
            st.session_state.pesan = f"Data {tgl:%d/%m/%Y} tersimpan."
            st.rerun()
    if "pesan" in st.session_state:
        st.success(st.session_state.pop("pesan"))
    if ada:
        with st.expander("Hapus data tanggal ini"):
            if st.button(f"Ya, hapus {tgl:%d/%m/%Y}"):
                jalankan("DELETE FROM gas WHERE tgl=:t", t=key)
                st.rerun()

with tab_input:
    bulk.tampilkan(db())

if data.empty:
    for t in (tab_rekap, tab_bulan, tab_pdf):
        t.info("Belum ada data. Isi dulu di tab Input.")
    st.stop()

hasil = hitung(data)
hasil["bulan"] = hasil.tgl.dt.strftime("%Y-%m")
daftar = sorted(hasil.bulan.unique(), reverse=True)

with tab_rekap:
    bln = st.selectbox("Bulan", daftar)
    d = hasil[hasil.bulan == bln]
    akhir = int(d.gap_total.iloc[-1])
    x, y, z = st.columns(3)
    x.metric("Total kuota", int(d.arman.sum() + d.mardiah.sum()))
    y.metric("Gas datang", int(d.datang.sum()))
    z.metric("Selisih sejak tgl 1", status(akhir))
    tabel = pd.DataFrame({
        "Tgl": d.tgl.dt.strftime("%d/%m/%Y"),
        "Kuota Arman": d.arman,
        "Kuota Mardiah": d.mardiah,
        "Gas datang": d.datang,
        "Gap kedatangan": d.gap.map(status),
        "Gap sejak tgl 1": d.gap_total.map(status),
    })
    st.table(tabel.style.map(warna, subset=["Gap kedatangan", "Gap sejak tgl 1"]).hide(axis="index"))
    st.download_button("Unduh CSV", tabel.to_csv(index=False), f"rekap-{bln}.csv")

    st.subheader("Kuota vs gas datang (menumpuk sejak tgl 1)")
    st.line_chart(pd.DataFrame({
        "Kuota": (d.arman + d.mardiah).cumsum().values,
        "Gas datang": d.datang.cumsum().values,
    }, index=d.tgl))

with tab_bulan:
    m = hasil.groupby("bulan")[["arman", "mardiah", "datang"]].sum()
    m["selisih"] = m.datang - m.arman - m.mardiah
    st.bar_chart(m.assign(kuota=m.arman + m.mardiah)[["kuota", "datang"]], stack=False)
    m["selisih"] = m.selisih.map(status)
    m.columns = ["Kuota Arman", "Kuota Mardiah", "Gas datang", "Hasil"]
    st.table(m.rename_axis("Bulan").style.map(warna, subset=["Hasil"]))

with tab_pdf:
    jenis = st.radio("Jenis laporan", ["Per bulan", "Per tahun"], horizontal=True)
    th = st.selectbox("Tahun", sorted(hasil.tgl.dt.year.unique().tolist(), reverse=True))
    bl = None
    if jenis == "Per bulan":
        pilihan = sorted(hasil[hasil.tgl.dt.year == th].tgl.dt.month.unique().tolist(), reverse=True)
        bl = st.selectbox("Bulan", pilihan, format_func=lambda i: NAMA_BULAN[i - 1])
    nama = f"laporan-gas-{th}-{bl:02d}.pdf" if bl else f"laporan-gas-{th}.pdf"
    st.download_button("Download PDF", buat_pdf(hasil, th, bl), nama,
                       "application/pdf", type="primary")
