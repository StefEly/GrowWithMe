"""Data jadwal imunisasi, status tiap dosis, dan materi risiko dari data/konten/ (berbasis aturan)."""

import re
from pathlib import Path

import pandas as pd

from core.storage import DOSIS_BELUM, DOSIS_SUDAH

KONTEN_DIR = Path(__file__).resolve().parent.parent / "data" / "konten"
JADWAL_PATH = KONTEN_DIR / "imunisasi.csv"
RISIKO_PATH = KONTEN_DIR / "risk_awareness.csv"
DESKRIPSI_PATH = KONTEN_DIR / "vaksin_deskripsi.csv"  # opsional: vaksin, deskripsi_singkat, sumber

# Status tampilan, dihitung dari status yang disimpan dan umur anak
SUDAH = "Sudah diberikan"
BULAN_INI = "Jadwal bulan ini"
AKAN_DATANG = "Akan datang"
TINDAK_LANJUT = "Perlu tindak lanjut"  # ditandai belum diberikan, dan usia jadwalnya sudah lewat
BELUM_TERCATAT = "Belum tercatat"  # belum diisi dan usia jadwalnya sudah lewat; bukan berarti belum diberikan

KOLOM_RISIKO = [
    "id", "usia_bulan_min", "usia_bulan_max", "judul", "penjelasan_risiko", "langkah_selanjutnya",
    "kapan_ke_tenaga_kesehatan", "tingkat_urgensi", "sumber", "url",
]
# Kalimat yang menyebut fitur yang belum ada di aplikasi tidak ditampilkan
FITUR_BELUM_ADA = "pengingat aplikasi"


def load_schedule():
    """Daftar dosis (dict), urut menurut usia pemberian."""
    df = pd.read_csv(JADWAL_PATH, encoding="utf-8-sig").sort_values(["usia_bulan", "id"])
    df["cara"] = df["cara_pemberian"].map(lambda c: "tetes" if c == "Oral" else "suntik")
    return df.to_dict("records")


def dose_name(d):
    return f"{d['vaksin']} dosis ke-{d['dosis_ke']}"


def is_past(d, umur_bulan, umur_hari):
    """True jika usia jadwal dosis sudah lewat, memakai batas atas kolom usia_pemberian.

    umur_bulan: bulan penuh; umur_hari: total hari sejak lahir. '0-1 bulan' baru lewat pada umur 2 bulan;
    '< 24 jam' lewat setelah umur 1 hari.
    """
    angka = [int(n) for n in re.findall(r"\d+", d["usia_pemberian"])]
    if "jam" in d["usia_pemberian"]:
        return umur_hari * 24 > angka[-1]
    return umur_bulan > (angka[-1] if angka else d["usia_bulan"])


def dose_status(d, umur_bulan, umur_hari, catatan):
    """Status tampilan satu dosis. catatan: hasil storage.get_immunizations()."""
    simpanan = catatan.get(d["id"], {}).get("status")
    if simpanan == DOSIS_SUDAH:
        return SUDAH
    if is_past(d, umur_bulan, umur_hari):
        return TINDAK_LANJUT if simpanan == DOSIS_BELUM else BELUM_TERCATAT
    return AKAN_DATANG if d["usia_bulan"] > umur_bulan else BULAN_INI


def next_doses(jadwal, status):
    """Semua dosis bulan ini, atau dosis pada usia jadwal terdekat berikutnya. status: {id dosis: status tampilan}."""
    bulan_ini = [d for d in jadwal if status[d["id"]] == BULAN_INI]
    nanti = [d for d in jadwal if status[d["id"]] == AKAN_DATANG]
    return bulan_ini or [d for d in nanti if d["usia_bulan"] == nanti[0]["usia_bulan"]]


def _tanpa_fitur_belum_ada(teks):
    kalimat = re.split(r"(?<=\.)\s+", teks)
    return " ".join(k for k in kalimat if FITUR_BELUM_ADA not in k.lower())


def load_risks():
    """Materi risk_awareness.csv sebagai {id: dict}; kolom kosong menjadi teks kosong."""
    df = pd.read_csv(RISIKO_PATH, encoding="utf-8-sig", usecols=KOLOM_RISIKO).fillna("")
    for kolom in ("penjelasan_risiko", "langkah_selanjutnya", "kapan_ke_tenaga_kesehatan"):
        df[kolom] = df[kolom].map(_tanpa_fitur_belum_ada)
    return {r["id"]: r for r in df.to_dict("records")}


def load_descriptions():
    """{vaksin: (deskripsi, sumber)}; kosong jika file opsional tidak ada atau tidak bisa dibaca."""
    try:
        df = pd.read_csv(DESKRIPSI_PATH, encoding="utf-8-sig", dtype=str).fillna("")
        return {
            v.strip(): (d.strip(), s.strip())
            for v, d, s in zip(df["vaksin"], df["deskripsi_singkat"], df["sumber"]) if d.strip()
        }
    except (OSError, ValueError, KeyError):
        return {}


def find_description(deskripsi, vaksin):
    """Deskripsi vaksin, atau None. Dosis booster memakai deskripsi vaksin dasarnya jika tidak punya sendiri."""
    return deskripsi.get(vaksin) or deskripsi.get(vaksin.removesuffix(" (booster)"))
