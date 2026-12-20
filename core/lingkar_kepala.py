"""Lingkar kepala menurut umur: Z-Score dan kategori dari rumus LMS WHO. Bukan model machine learning.

Tabelnya ada di referensi/who_hcfa_0_5_lms.csv (WHO Child Growth Standards), lihat referensi/SUMBER.md.
Umur dihitung dari tanggal lahir dengan aturan yang sama seperti growth_predictor.py: hari / 30,4375, lalu
parameter LMS diinterpolasi di antara dua bulan.
"""

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from growth_predictor import AGE_MAX_MONTH, DAYS_PER_MONTH

TABEL_PATH = Path(__file__).resolve().parent.parent / "referensi" / "who_hcfa_0_5_lms.csv"

# Ubah menjadi False supaya lingkar kepala boleh dikosongkan. Pengukuran lama tanpa lingkar kepala selalu diterima.
WAJIB_LINGKAR_KEPALA = True

BATAS_Z = 5  # di luar ini dianggap salah ukur (batas flag WHO Anthro)
NORMAL, DI_BAWAH, DI_ATAS = "dalam rentang normal", "di bawah rentang normal", "di atas rentang normal"
PERIKSA = "Ukur ulang dengan tenang, lalu periksakan ke posyandu, puskesmas, atau dokter anak supaya bisa dinilai langsung."
PESAN = {
    NORMAL: ("Lingkar kepala si kecil sesuai dengan rentang anak seusianya.",
             "Ukur lagi secara berkala supaya perubahannya terlihat."),
    DI_BAWAH: ("Lingkar kepala si kecil lebih kecil daripada rentang anak seusianya. Satu hasil saja belum tentu berarti "
               "ada masalah.", PERIKSA),
    DI_ATAS: ("Lingkar kepala si kecil lebih besar daripada rentang anak seusianya. Satu hasil saja belum tentu berarti "
              "ada masalah.", PERIKSA),
}


@lru_cache
def load_table():
    """{"laki-laki" | "perempuan": DataFrame Month, L, M, S, dan garis SD}."""
    df = pd.read_csv(TABEL_PATH)
    return {jk: df[df["sex"] == sex].reset_index(drop=True) for jk, sex in (("laki-laki", "boys"), ("perempuan", "girls"))}


def zscore(jenis_kelamin, lingkar_cm, umur_bulan):
    """Z-Score WHO untuk umur dalam bulan desimal (0–60)."""
    t = load_table()[jenis_kelamin]
    umur = min(max(umur_bulan, 0.0), float(AGE_MAX_MONTH))
    L, M, S = (float(np.interp(umur, t["Month"], t[k])) for k in "LMS")
    return float(np.log(lingkar_cm / M) / S if L == 0 else ((lingkar_cm / M) ** L - 1) / (L * S))


def category(z):
    return DI_BAWAH if z < -2 else DI_ATAS if z > 2 else NORMAL


def assess(jenis_kelamin, lingkar_cm, umur_hari):
    """{"z", "kategori", "arti", "saran"}. Melempar ValueError jika umur di luar cakupan atau ukurannya tidak wajar."""
    umur = umur_hari / DAYS_PER_MONTH
    if not 0 <= umur < AGE_MAX_MONTH + 1:
        raise ValueError("Lingkar kepala hanya dinilai untuk anak usia 0–60 bulan.")
    z = zscore(jenis_kelamin, lingkar_cm, umur) if lingkar_cm > 0 else -np.inf
    if abs(z) > BATAS_Z:
        raise ValueError("Lingkar kepala ini tidak wajar untuk umurnya. Kemungkinan salah ukur, ulangi pengukuran.")
    arti, saran = PESAN[category(z)]
    return {"z": z, "kategori": category(z), "arti": arti, "saran": saran}
