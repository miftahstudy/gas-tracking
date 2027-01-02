from datetime import date
from io import BytesIO

import pandas as pd
import streamlit as st
from sqlalchemy import text

KOLOM = ["Tanggal", "Kuota Arman", "Kuota Mardiah", "Gas Datang"]


def template():
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame(columns=KOLOM).to_excel(w, index=False, sheet_name="Data")
        ws = w.sheets["Data"]
        for h in "ABCD":
            ws.column_dimensions[h].width = 18
        for i in range(2, 1001):
            ws[f"A{i}"].number_format = "DD/MM/YYYY"
    return buf.getvalue()


def baca(file):
    df = pd.read_excel(file).dropna(how="all")
    if any(k not in df.columns for k in KOLOM):
        raise ValueError("Judul kolom harus: " + ", ".join(KOLOM))
    baris = []
    for i, r in df[KOLOM].iterrows():
        no = i + 2
        try:
            t = r["Tanggal"]
            t = pd.to_datetime(t.strip(), format="%d/%m/%Y") if isinstance(t, str) else t
            if not isinstance(t, date) or pd.isna(t):
                raise ValueError
            angka = [0 if pd.isna(r[k]) else float(r[k]) for k in KOLOM[1:]]
            if any(x < 0 or x != int(x) for x in angka):
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError(f"Baris {no}: cek tanggal (DD/MM/YYYY) dan angkanya.")
        a, m, d = map(int, angka)
        baris.append({"t": f"{t:%Y-%m-%d}", "a": a, "m": m, "d": d})
    if not baris:
        raise ValueError("File masih kosong.")
    if len({b["t"] for b in baris}) < len(baris):
        raise ValueError("Ada tanggal yang dobel di file.")
    return baris


def tampilkan(engine):
    st.divider()
    st.subheader("📥 Upload banyak data")
    st.download_button("Unduh template Excel", template(), "template-gas.xlsx")
    file = st.file_uploader("Upload template yang sudah diisi", type="xlsx")
    if not file:
        return
    try:
        baris = baca(file)
    except Exception as e:
        st.error(f"File tidak bisa dipakai. {e}")
        return
    st.dataframe(pd.DataFrame(baris).set_axis(KOLOM, axis=1), hide_index=True)
    st.caption("Tanggal yang sudah ada di aplikasi akan ditimpa dengan isi file.")
    if st.button(f"Simpan {len(baris)} baris", type="primary"):
        with engine.begin() as c:
            c.execute(text("INSERT INTO gas VALUES (:t,:a,:m,:d) ON CONFLICT (tgl) DO UPDATE SET "
                           "arman=excluded.arman, mardiah=excluded.mardiah, datang=excluded.datang"), baris)
        st.session_state.pesan_bulk = f"{len(baris)} baris tersimpan."
        st.rerun()
    if "pesan_bulk" in st.session_state:
        st.success(st.session_state.pop("pesan_bulk"))
