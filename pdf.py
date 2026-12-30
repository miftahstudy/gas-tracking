from io import BytesIO

import pandas as pd
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (CondPageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

NAMA_BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
              "Agustus", "September", "Oktober", "November", "Desember"]
BIRU, ORANYE = colors.HexColor("#1f4e79"), colors.HexColor("#e8710a")


def status(x):
    if pd.isna(x):
        return "Belum datang"
    if x < 0:
        return f"Kurang {-x}"
    return f"Lebih {x}" if x > 0 else "Pas"


def tabel(baris):
    t = Table(baris, repeatRows=1, hAlign="CENTER")
    gaya = [("BACKGROUND", (0, 0), (-1, 0), BIRU),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey)]
    for i, r in enumerate(baris[1:], 1):
        for j, v in enumerate(r):
            if str(v).startswith(("Kurang", "Lebih")):
                warna = colors.red if str(v).startswith("Kurang") else colors.blue
                gaya.append(("TEXTCOLOR", (j, i), (j, i), warna))
    t.setStyle(TableStyle(gaya))
    return t


def grafik(label, kuota, datang):
    g = Drawing(500, 230)
    c = VerticalBarChart()
    c.x, c.y, c.width, c.height = 35, 35, 455, 160
    c.data = [kuota, datang]
    c.categoryAxis.categoryNames = label
    c.categoryAxis.labels.fontSize = 7
    c.valueAxis.valueMin = 0
    c.bars[0].fillColor, c.bars[1].fillColor = BIRU, ORANYE
    g.add(c)
    ket = Legend()
    ket.x, ket.y, ket.alignment = 180, 220, "right"
    ket.columnMaximum, ket.deltax = 1, 90
    ket.colorNamePairs = [(BIRU, "Kuota"), (ORANYE, "Gas datang")]
    g.add(ket)
    return g


def buat_pdf(hasil, tahun, bulan=None):
    """bulan=None berarti laporan setahun. hasil = keluaran hitung()."""
    d = hasil[hasil.tgl.dt.year == tahun]
    if bulan:
        d = d[d.tgl.dt.month == bulan]
    periode = f"{NAMA_BULAN[bulan - 1]} {tahun}" if bulan else f"Tahun {tahun}"
    gaya = getSampleStyleSheet()

    def header(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(BIRU)
        canvas.setFont("Helvetica-Bold", 14)
        canvas.drawString(40, A4[1] - 40, "Laporan Kedatangan Gas Toko")
        canvas.setFont("Helvetica", 10)
        canvas.drawRightString(A4[0] - 40, A4[1] - 40, periode)
        canvas.setStrokeColor(BIRU)
        canvas.line(40, A4[1] - 48, A4[0] - 40, A4[1] - 48)
        canvas.drawRightString(A4[0] - 40, 25, f"Halaman {doc.page}")
        canvas.restoreState()

    kuota = int(d.arman.sum() + d.mardiah.sum())
    datang = int(d.datang.sum())
    isi = [Paragraph(f"Total kuota: <b>{kuota}</b>. Gas datang: <b>{datang}</b>. "
                     f"Hasil: <b>{status(datang - kuota)}</b>.", gaya["Normal"]), Spacer(1, 10)]
    baris = [["Tgl", "Kuota Arman", "Kuota Mardiah", "Gas datang",
              "Gap kedatangan", "Gap sejak tgl 1"]]
    for r in d.itertuples():
        baris.append([f"{r.tgl:%d/%m/%Y}", r.arman, r.mardiah, r.datang,
                      status(r.gap), status(r.gap_total)])
    isi.append(tabel(baris))

    if bulan:
        label = [f"{t.day}" for t in d.tgl]
        k, g = list(d.arman + d.mardiah), list(d.datang)
        judul = "Grafik harian (tanggal)"
    else:
        m = d.groupby(d.tgl.dt.month)[["arman", "mardiah", "datang"]].sum()
        label = [NAMA_BULAN[i - 1][:3] for i in m.index]
        k, g = list(m.arman + m.mardiah), list(m.datang)
        judul = "Grafik bulanan"
        rekap = [["Bulan", "Kuota Arman", "Kuota Mardiah", "Gas datang", "Hasil"]]
        for i, r in m.iterrows():
            rekap.append([NAMA_BULAN[i - 1], r.arman, r.mardiah, r.datang,
                          status(r.datang - r.arman - r.mardiah)])
        isi += [CondPageBreak(100), Paragraph("Rekap per bulan", gaya["Heading2"]), tabel(rekap)]
    isi += [CondPageBreak(280), Paragraph(judul, gaya["Heading2"]), grafik(label, k, g)]

    buf = BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, topMargin=65, bottomMargin=45,
                      title=f"Laporan Gas {periode}").build(
        isi, onFirstPage=header, onLaterPages=header)
    return buf.getvalue()
