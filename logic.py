import pandas as pd


def hitung(df):
    """df: tgl, arman, mardiah, datang. Semua hitungan diulang dari tgl 1 tiap bulan."""
    df = df.copy()
    df["tgl"] = pd.to_datetime(df["tgl"])
    df = df.sort_values("tgl").reset_index(drop=True)
    harian, total = [], []
    bulan, belum, kumulatif = None, 0, 0
    for r in df.itertuples():
        if (r.tgl.year, r.tgl.month) != bulan:
            bulan, belum, kumulatif = (r.tgl.year, r.tgl.month), 0, 0
        kuota = r.arman + r.mardiah
        belum += kuota                      # kuota sejak kedatangan terakhir
        kumulatif += r.datang - kuota       # sejak tgl 1
        if r.datang > 0:
            harian.append(r.datang - belum)
            belum = 0
        else:
            harian.append(None)             # gas belum datang
        total.append(kumulatif)
    df["gap"] = pd.array(harian, dtype="Int64")
    df["gap_total"] = total
    return df
