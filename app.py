import calendar
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text

import bulk
from logic import hitung
from pdf import NAMA_BULAN, buat_pdf

st.set_page_config(page_title="Catatan Gas Toko", page_icon="🔥", layout="centered")
st.markdown("""<style>
.block-container{padding:3.5rem .7rem 3rem}
h1{font-size:1.35rem!important} h2,h3{font-size:1.1rem!important}
input{font-size:18px!important}
.stButton button,.stFormSubmitButton button,.stDownloadButton button{min-height:46px}
button[data-baseweb="tab"] p{font-size:15px}
table{font-size:13px!important;width:100%} th,td{padding:6px 3px!important;text-align:center!important;white-space:nowrap}
.st-key-kal [data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important;gap:4px}
.st-key-kal [data-testid="stColumn"]{min-width:0!important;width:0!important;flex:1 1 0!important}
.st-key-kal button{min-height:40px!important;padding:0!important}
.st-key-kal [class*="st-key-k1"] button{background:#2e7d32;color:#fff;border-color:#2e7d32}
.st-key-kal [class*="st-key-k01"] button,.st-key-kal [class*="st-key-k11"] button{border:3px solid #ff9800}
.st-key-hapus button{background:#c62828;color:#fff;border-color:#c62828}
</style>""", unsafe_allow_html=True)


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
    st.warning("Data masih di file lokal. Isi DATABASE_URL di Secrets.")

data = pd.read_sql("SELECT * FROM gas", db())
hari_ini = datetime.now(ZoneInfo("Asia/Jakarta")).date()
st.session_state.setdefault("tgl", hari_ini)


def pilih(t):
    st.session_state.tgl = t


def geser(n):
    t = st.session_state.tgl
    y, m = divmod(t.year * 12 + t.month - 1 + n, 12)
    pilih(date(y, m + 1, 1))


def kalender(tgl, terisi):
    with st.container(key="kal"):
        a, b, c = st.columns([1, 4, 1])
        a.button("◀", on_click=geser, args=(-1,), width="stretch")
        b.markdown(f"<h3 style='text-align:center'>{NAMA_BULAN[tgl.month - 1]} {tgl.year}</h3>",
                   unsafe_allow_html=True)
        c.button("▶", on_click=geser, args=(1,), width="stretch")
        for kolom, h in zip(st.columns(7), ["Sn", "Sl", "Rb", "Km", "Jm", "Sb", "Mg"]):
            kolom.markdown(f"<center><b>{h}</b></center>", unsafe_allow_html=True)
        for minggu in calendar.monthcalendar(tgl.year, tgl.month):
            for kolom, n in zip(st.columns(7), minggu):
                if n:
                    t = date(tgl.year, tgl.month, n)
                    tanda = f"k{int(t.isoformat() in terisi)}{int(t == tgl)}"
                    kolom.button(str(n), key=f"{tanda}-{t}", on_click=pilih, args=(t,), width="stretch")
    st.caption("🟩 sudah diisi · bingkai oranye = tanggal dipilih")


tab_input, tab_rekap, tab_bulan, tab_pdf = st.tabs(["✏️ Input", "📋 Rekap", "📊 Bulanan", "📄 PDF"])

with tab_input:
    tgl = st.session_state.tgl
    kalender(tgl, set(data.tgl))
    key = tgl.isoformat()
    lama = data[data.tgl == key]
    ada = not lama.empty
    nilai = [int(lama.iloc[0][k]) for k in ("arman", "mardiah", "datang")] if ada else [0, 0, 0]
    st.subheader(f"{tgl.day} {NAMA_BULAN[tgl.month - 1]} {tgl.year}")
    if "pesan" in st.session_state:
        st.success(st.session_state.pop("pesan"), icon="✅")
    if ada:
        st.info(f"Sudah diisi. Arman {nilai[0]}, Mardiah {nilai[1]}, gas datang {nilai[2]}.")
    versi = f"{key}-{ada}-{nilai}"
    with st.form(f"form-{versi}"):
        isian = [st.number_input(label, min_value=0, step=1, value=v or None,
                                 placeholder="Kosong", key=f"{label}-{versi}")
                 for label, v in zip(["Kuota Arman", "Kuota Mardiah", "Gas datang"], nilai)]
        if st.form_submit_button("💾 Simpan perubahan" if ada else "💾 Simpan",
                                 type="primary", width="stretch"):
            if all(x is None for x in isian):
                st.warning("Isi minimal satu kolom.")
            else:
                a, m, d = [int(x or 0) for x in isian]
                jalankan("INSERT INTO gas VALUES (:t,:a,:m,:d) ON CONFLICT (tgl) DO UPDATE SET "
                         "arman=excluded.arman, mardiah=excluded.mardiah, datang=excluded.datang",
                         t=key, a=a, m=m, d=d)
                st.session_state.pesan = f"Berhasil tersimpan untuk {tgl:%d/%m/%Y}."
                st.rerun()
    if ada:
        with st.expander("🗑️ Hapus data tanggal ini"):
            st.write("Data yang dihapus tidak bisa dikembalikan.")
            if st.button("Ya, hapus", key="hapus", width="stretch"):
                jalankan("DELETE FROM gas WHERE tgl=:t", t=key)
                st.session_state.pesan = f"Data {tgl:%d/%m/%Y} sudah dihapus."
                st.rerun()
    with st.expander("📥 Upload banyak data"):
        bulk.tampilkan(db())

if data.empty:
    for t in (tab_rekap, tab_bulan, tab_pdf):
        t.info("Belum ada data. Isi dulu di tab Input.")
    st.stop()

hasil = hitung(data)
hasil["bulan"] = hasil.tgl.dt.strftime("%Y-%m")
daftar = sorted(hasil.bulan.unique(), reverse=True)


def pendek(x):
    if pd.isna(x):
        return "Belum"
    return status(x).replace("Kurang ", "-").replace("Lebih ", "+")


def warna_pendek(s):
    return warna("Kurang" if s.startswith("-") else "Lebih" if s.startswith("+") else s)


with tab_rekap:
    bln = st.selectbox("Bulan", daftar)
    d = hasil[hasil.bulan == bln]
    st.markdown(f"**Kuota {int(d.arman.sum() + d.mardiah.sum())} · Datang {int(d.datang.sum())} · "
                f"{status(int(d.gap_total.iloc[-1]))}**")
    tabel = pd.DataFrame({
        "Tgl": d.tgl.dt.strftime("%d/%m"), "Arman": d.arman, "Mardiah": d.mardiah,
        "Datang": d.datang, "Gap": d.gap.map(pendek), "Total": d.gap_total.map(pendek),
    })
    st.table(tabel.style.map(warna_pendek, subset=["Gap", "Total"]).hide(axis="index"))
    st.caption("Gap = sejak kedatangan sebelumnya. Total = sejak tgl 1. (-) kurang, (+) lebih.")
    st.download_button("Unduh CSV", tabel.to_csv(index=False), f"rekap-{bln}.csv", width="stretch")
    st.subheader("Kuota vs gas datang")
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
