"""Data edukasi dari data/konten/: artikel Knowledge Hub, milestone per usia, dan aktivitas (opsional)."""

import re
from itertools import groupby

import pandas as pd

from core.immunization import KONTEN_DIR, load_risks
from core.storage import BELUM_TERLIHAT, HILANG, TERLIHAT

KB_PATH = KONTEN_DIR / "knowledge_base.csv"
MILESTONE_PATH = KONTEN_DIR / "milestone_cdc_per_usia.csv"
KONSULTASI_PATH = KONTEN_DIR / "milestone_kapan_konsultasi.csv"
# Opsional: usia_bulan_min, usia_bulan_max, domain, aktivitas, sumber, url
AKTIVITAS_PATH = KONTEN_DIR / "aktivitas_stimulasi.csv"

# Nilai kategori/kelompok_risiko di CSV -> kategori yang ditampilkan (urutan ini dipakai di chip)
KATEGORI = {
    "pertumbuhan": "Pertumbuhan Anak",
    "nutrisi": "Nutrisi",
    "imunisasi": "Imunisasi",
    "perkembangan": "Tahapan Perkembangan",
    "kipi": "Kesehatan Anak",
    "tanda_bahaya": "Kapan harus segera ke fasilitas kesehatan",
    "tanda_bahaya_darurat": "Kapan harus segera ke fasilitas kesehatan",
}
KATEGORI_LAIN = "Lainnya"
# Kategori yang boleh menjadi "Tahukah kamu?" di Beranda (tanda bahaya dan imunisasi tidak ikut)
KATEGORI_TIPS = ("Nutrisi", "Pertumbuhan Anak", "Tahapan Perkembangan")
PANJANG_RINGKAS = 100

DOMAIN = {
    "sosial_emosional": "Sosial & Emosional",
    "bahasa": "Bahasa & Komunikasi",
    "kognitif": "Kognitif",
    "gerak": "Gerak (motorik kasar & halus)",  # data CDC tidak memisahkan keduanya
}


def parse_age_range(teks):
    """'bayi 6-24 bulan' -> (6, 24); 'anak 2 bulan-5 tahun' -> (2, 60). None jika tidak menyebut angka."""
    m = re.search(r"(\d+)\s*(bulan|tahun)?\s*-\s*(\d+)\s*(bulan|tahun)", teks)
    if not m:
        return None
    kali = {"bulan": 1, "tahun": 12}
    return int(m[1]) * kali[m[2] or m[4]], int(m[3]) * kali[m[4]]


def first_sentence(teks):
    return re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", teks.strip(), maxsplit=1)[0]


def shorten(teks, maks=PANJANG_RINGKAS):
    """Potong di batas kata dan akhiri dengan "…" jika lebih dari `maks` karakter."""
    if len(teks) <= maks:
        return teks
    return teks[:maks].rsplit(" ", 1)[0].rstrip(" ,;:.(") + "…"


def reading_minutes(teks):
    return max(1, round(len(teks.split()) / 200))


def load_articles():
    """Artikel Knowledge Hub dari kedua CSV.

    Sebagian besar isi knowledge_base.csv sudah disalin ke risk_awareness.csv dengan judul yang sama.
    Yang ganda hanya ditampilkan sekali, dari risk_awareness.csv karena kolomnya lebih lengkap.
    """
    kelompok = pd.read_csv(KONTEN_DIR / "risk_awareness.csv", encoding="utf-8-sig", usecols=["id", "kelompok_risiko"])
    kelompok = dict(zip(kelompok["id"], kelompok["kelompok_risiko"]))
    artikel = [
        {
            "id": r["id"],
            "kategori": KATEGORI.get(kelompok[r["id"]], KATEGORI_LAIN),
            "judul": r["judul"],
            "isi": r["penjelasan_risiko"],
            "bagian": [
                ("Langkah selanjutnya", r["langkah_selanjutnya"]),
                ("Kapan ke tenaga kesehatan", r["kapan_ke_tenaga_kesehatan"]),
            ],
            "usia": (int(r["usia_bulan_min"]), int(r["usia_bulan_max"])),
            "usia_teks": f"{int(r['usia_bulan_min'])}–{int(r['usia_bulan_max'])} bulan",
            "penting": r["tingkat_urgensi"] == "gawat" or kelompok[r["id"]].startswith("tanda_bahaya"),
            "sumber": r["sumber"],
            "url": r["url"],
        }
        for r in load_risks().values()
    ]
    judul_ada = {a["judul"] for a in artikel}
    kb = pd.read_csv(KB_PATH, encoding="utf-8-sig", dtype=str).fillna("")
    artikel += [
        {
            "id": r["id"],
            "kategori": KATEGORI.get(r["kategori"], KATEGORI_LAIN),
            "judul": r["judul"],
            "isi": r["isi"],
            "bagian": [("Langkah selanjutnya", r["tindakan"])],
            "usia": parse_age_range(r["usia_target"]),
            "usia_teks": r["usia_target"],
            "penting": r["tingkat_urgensi"] == "gawat" or r["kategori"].startswith("tanda_bahaya"),
            "sumber": r["sumber"],
            "url": r["url"],
        }
        for r in kb.to_dict("records") if r["judul"] not in judul_ada
    ]
    for a in artikel:
        a["bagian"] = [(label, teks) for label, teks in a["bagian"] if teks.strip() not in ("", "-")]
        a["deskripsi"] = first_sentence(a["isi"])
        a["ringkas"] = shorten(a["deskripsi"])
        a["menit"] = reading_minutes(" ".join([a["isi"], *(teks for _, teks in a["bagian"])]))
    return artikel


def article_categories(artikel):
    """Kategori yang benar-benar punya isi."""
    ada = {a["kategori"] for a in artikel}
    return [k for k in dict.fromkeys([*KATEGORI.values(), KATEGORI_LAIN]) if k in ada]


def filter_articles(artikel, kategori=None, cari="", umur_bulan=None):
    """Saring artikel. Semua kata di `cari` harus ada; artikel tanpa rentang usia selalu lolos saringan umur."""
    kata = cari.casefold().split()

    def cocok(a):
        if kategori and a["kategori"] != kategori:
            return False
        if umur_bulan is not None and a["usia"] and not a["usia"][0] <= umur_bulan <= a["usia"][1]:
            return False
        teks = " ".join([a["judul"], a["kategori"], a["isi"], *(t for _, t in a["bagian"])]).casefold()
        return all(k in teks for k in kata)

    return [a for a in artikel if cocok(a)]


def daily_pick(artikel, hari):
    """Satu artikel yang berganti tiap hari; None jika daftarnya kosong."""
    return artikel[hari.toordinal() % len(artikel)] if artikel else None


def home_articles(artikel, umur_bulan, hari, jumlah=3):
    """(tips hari ini, daftar "Artikel untukmu") untuk Beranda: sesuai umur dan bukan tanda bahaya.

    "Artikel untukmu" mengambil satu artikel per kategori, supaya isinya beragam.
    """
    cocok = [a for a in filter_articles(artikel, umur_bulan=umur_bulan) if not a["penting"]]
    tips = daily_pick([a for a in cocok if a["kategori"] in KATEGORI_TIPS], hari)
    sisa = [a for a in cocok if a is not tips]
    per_kategori = [daily_pick(filter_articles(sisa, k), hari) for k in article_categories(sisa)]
    # Urutan kategori ikut berputar, supaya kategori terakhir juga mendapat giliran
    geser = hari.toordinal() % len(per_kategori) if per_kategori else 0
    return tips, (per_kategori[geser:] + per_kategori[:geser])[:jumlah]


def _per_domain(baris, kolom):
    """[(nama domain, [isi])] dengan urutan sesuai file."""
    hasil = {}
    for r in baris:
        hasil.setdefault(DOMAIN.get(r["domain"], r["domain"]), []).append(r[kolom])
    return list(hasil.items())


def _sumber(baris):
    return list(dict.fromkeys((r["sumber"], r["url"]) for r in baris))


def load_milestones():
    """Kelompok milestone urut usia: [{usia_bulan, usia_label, per_domain, sumber, catatan}]."""
    df = pd.read_csv(MILESTONE_PATH, encoding="utf-8-sig").fillna("").sort_values("usia_bulan", kind="stable")
    hasil = []
    for usia, baris in groupby(df.to_dict("records"), key=lambda r: r["usia_bulan"]):
        baris = list(baris)
        hasil.append({
            "usia_bulan": usia,
            "usia_label": baris[0]["usia_label"],
            "per_domain": _per_domain(baris, "milestone"),
            "sumber": _sumber(baris),
            "catatan": baris[0]["catatan"],
        })
    return hasil


def milestone_for_age(kelompok, umur_bulan):
    """Kelompok dengan usia terdekat yang tidak melebihi umur anak, atau None jika belum ada."""
    return next((k for k in reversed(kelompok) if k["usia_bulan"] <= umur_bulan), None)


def milestone_progress(per_domain, jawaban):
    """[(nama domain, terlihat, belum terlihat, jumlah)] dari jawaban {teks milestone: status}."""
    hasil = []
    for nama, isi in per_domain:
        status = [jawaban.get(m) for m in isi]
        hasil.append((nama, status.count(TERLIHAT), status.count(BELUM_TERLIHAT) + status.count(HILANG), len(isi)))
    return hasil


def risk_sections(*materi):
    """Langkah dan waktu konsultasi dari beberapa baris risk_awareness.csv, digabung menjadi dua bagian."""
    return [
        ("Langkah selanjutnya", [r["langkah_selanjutnya"] for r in materi]),
        ("Kapan ke tenaga kesehatan", [r["kapan_ke_tenaga_kesehatan"] for r in materi]),
    ]


def milestone_article():
    """(judul, bagian, sumber) gabungan RISK022 dan RISK023, untuk article_body() atau article_dialog()."""
    risiko = load_risks()
    patokan, alasan = risiko["RISK022"], risiko["RISK023"]
    return (
        patokan["judul"],
        [("", patokan["penjelasan_risiko"]), (alasan["judul"], alasan["penjelasan_risiko"]),
         *risk_sections(patokan, alasan)],
        [(r["sumber"], r["url"]) for r in (patokan, alasan)],
    )


def load_consultation():
    """Isi milestone_kapan_konsultasi.csv sebagai daftar dict (topik, isi, sumber, url)."""
    return pd.read_csv(KONSULTASI_PATH, encoding="utf-8-sig", dtype=str).fillna("").to_dict("records")


def load_activities(umur_bulan):
    """(per domain, sumber) untuk umur ini; None jika file opsional tidak ada, rusak, atau tidak ada yang cocok."""
    try:
        df = pd.read_csv(AKTIVITAS_PATH, encoding="utf-8-sig").fillna("")
        baris = df[(df["usia_bulan_min"] <= umur_bulan) & (df["usia_bulan_max"] >= umur_bulan)].to_dict("records")
        return (_per_domain(baris, "aktivitas"), _sumber(baris)) if baris else None
    except (OSError, ValueError, KeyError, TypeError):
        return None
