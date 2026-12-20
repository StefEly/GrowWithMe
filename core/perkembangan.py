"""Hasil Perkembangan: kesimpulan checklist milestone, panduan per butir, dan kegiatan stimulasi (berbasis aturan).

Aturannya:
- Milestone CDC adalah kemampuan yang sudah dicapai sebagian besar anak (sekitar 75%) pada usia kelompoknya.
- Lima butir gerak punya batas atas dari WHO Motor Development Study (persentil 99). Selama umur anak belum melewatinya,
  butir yang belum terlihat dianggap masih dalam rentang wajar.
- Butir lain tidak punya batas bulan. Belum terlihat di kelompok usia sekarang = perlu dipantau; masih belum terlihat
  di kelompok usia sebelumnya = disarankan konsultasi.
- Kehilangan kemampuan yang dulu sudah bisa = disarankan konsultasi, pada usia berapa pun.

Ini alat bantu pemantauan, bukan diagnosis. Datanya ada di referensi/, lihat referensi/SUMBER.md.
"""

from functools import lru_cache
from pathlib import Path

import pandas as pd

from core import konten
from core.storage import BELUM_TERLIHAT, HILANG, TERLIHAT
from growth_predictor import DAYS_PER_MONTH

REFERENSI_DIR = Path(__file__).resolve().parent.parent / "referensi"

# Tingkat kesimpulan, dari yang paling ringan. BELUM_LENGKAP bukan kesimpulan: masih ada butir yang belum dicek.
SESUAI, BELUM_LENGKAP, PANTAU, KONSULTASI = "sesuai", "belum_lengkap", "pantau", "konsultasi"
URUTAN = [SESUAI, BELUM_LENGKAP, PANTAU, KONSULTASI]
LABEL = {
    SESUAI: "Sesuai usia",
    BELUM_LENGKAP: "Belum lengkap",
    PANTAU: "Perlu dipantau",
    KONSULTASI: "Disarankan konsultasi",
}


@lru_cache
def load_guides():
    """(panduan butir gerak {(usia, teks): baris}, aturan umum {jenis: baris}) dari milestone_panduan.csv."""
    df = pd.read_csv(REFERENSI_DIR / "milestone_panduan.csv", encoding="utf-8-sig")
    gerak = df[(df["jenis"] == "gerak_who") & df["milestone"].notna()]
    return (
        {(int(r["usia_bulan"]), r["milestone"]): r for r in gerak.to_dict("records")},
        {r["jenis"]: r for r in df[df["jenis"] != "gerak_who"].to_dict("records")},
    )


@lru_cache
def _stimulasi_cdc():
    hasil = {}
    for r in pd.read_csv(REFERENSI_DIR / "stimulasi_milestone.csv", encoding="utf-8-sig").to_dict("records"):
        per_domain, sumber = hasil.setdefault(int(r["kelompok_usia"]), ({}, []))
        per_domain.setdefault(konten.DOMAIN[r["domain"]], []).append(r["kegiatan"])
        if (r["sumber"], r["url"]) not in sumber:
            sumber.append((r["sumber"], r["url"]))
    return hasil


def stimulation(usia):
    """({nama domain: [kegiatan]}, [(sumber, url)]) untuk satu kelompok usia.

    aktivitas_stimulasi.csv dari tim didahulukan jika ada; domain yang tidak diisinya tetap memakai data CDC.
    """
    per_domain, sumber = _stimulasi_cdc().get(usia, ({}, []))
    tim = konten.load_activities(usia)
    if tim is None:
        return per_domain, sumber
    return {**per_domain, **dict(tim[0])}, [*tim[1], *(s for s in sumber if s not in tim[1])]


def exact_age(umur_hari):
    """Umur dalam bulan desimal, dengan aturan yang sama seperti growth_predictor.py."""
    return umur_hari / DAYS_PER_MONTH


def upper_limit(usia, teks):
    """Batas atas rentang WHO (bulan) untuk satu butir, atau None jika tidak ada sumbernya."""
    r = load_guides()[0].get((usia, teks))
    return float(r["batas_wajar_bulan"]) if r else None


def _kemampuan(usia, teks):
    """Butir dengan kemampuan yang sama di kelompok usia berbeda dianggap satu kemampuan."""
    r = load_guides()[0].get((usia, teks))
    return r["kemampuan_who"] if r else teks


def evaluate(kelompok, checklist, umur_bulan, umur):
    """Hasil perkembangan dari checklist tersimpan, atau None jika umur anak di bawah kelompok pertama.

    kelompok: load_milestones(); checklist: get_milestone_checklist(); umur_bulan: bulan penuh; umur: bulan desimal.
    Tiap butir: {usia, teks, status, batas, alasan}. `wajar` = belum terlihat tetapi masih dalam rentang WHO.
    """
    sekarang = konten.milestone_for_age(kelompok, umur_bulan)
    if sekarang is None:
        return None
    usia_kini = sekarang["usia_bulan"]
    per_domain, terlihat_di = {}, {}
    for k in kelompok:
        if k["usia_bulan"] > usia_kini:
            break
        for domain, isi in k["per_domain"]:
            for teks in isi:
                status = checklist.get(k["usia_bulan"], {}).get(teks)
                per_domain.setdefault(domain, []).append((k["usia_bulan"], teks, status))
                if status == TERLIHAT:
                    terlihat_di[_kemampuan(k["usia_bulan"], teks)] = k["usia_bulan"]

    hasil = []
    for domain, _ in sekarang["per_domain"]:
        d = {"nama": domain, "terlihat": 0, "belum": 0, "belum_dicek": 0, "wajar": [], "pantau": [], "konsultasi": []}
        for usia, teks, status in per_domain[domain]:
            kini = usia == usia_kini
            if kini:
                d["terlihat"] += status == TERLIHAT
                d["belum"] += status in (BELUM_TERLIHAT, HILANG)
                d["belum_dicek"] += status is None
            if status not in (BELUM_TERLIHAT, HILANG):
                continue
            batas = upper_limit(usia, teks)
            butir = {"usia": usia, "teks": teks, "status": status, "batas": batas}
            if status == HILANG:
                d["konsultasi"].append({**butir, "alasan": "dulu sudah bisa, sekarang tidak lagi"})
            elif terlihat_di.get(_kemampuan(usia, teks), -1) > usia:
                continue  # sudah terlihat di checklist usia yang lebih tua, catatan lamanya hanya belum diperbarui
            elif batas is not None and umur <= batas:
                d["wajar"].append(butir)
            elif batas is not None:
                angka = f"{batas:.1f}".replace(".", ",")
                d["konsultasi"].append({**butir, "alasan": f"rentang WHO sampai {angka} bulan sudah lewat"})
            elif kini:
                d["pantau"].append(butir)
            else:
                d["konsultasi"].append({**butir, "alasan": f"masih tercatat belum terlihat dari checklist usia {usia} bulan"})
        d["tingkat"] = (KONSULTASI if d["konsultasi"] else PANTAU if d["pantau"]
                        else BELUM_LENGKAP if d["belum_dicek"] else SESUAI)
        hasil.append(d)
    return {
        "usia": usia_kini, "usia_label": sekarang["usia_label"], "domain": hasil,
        "tingkat": max((d["tingkat"] for d in hasil), key=URUTAN.index),
        **{k: sum(d[k] for d in hasil) for k in ("terlihat", "belum", "belum_dicek")},
        "konsultasi": [{**b, "domain": d["nama"]} for d in hasil for b in d["konsultasi"]],
    }


def history_changes(checkins):
    """[(tanggal, tingkat)] dari yang paling lama, satu per tanggal; check-in lama tanpa hasil dilewati."""
    per_tanggal = {}
    for r in sorted(checkins, key=lambda r: r["tanggal"]):
        if r.get("hasil") in LABEL:
            per_tanggal[r["tanggal"]] = r["hasil"]
    return list(per_tanggal.items())
