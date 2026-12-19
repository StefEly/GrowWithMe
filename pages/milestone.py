"""Halaman Milestone: checklist perkembangan CDC per usia, ringkasan per domain, dan riwayat check-in."""

from datetime import date

import streamlit as st

from core import storage
from core.immunization import load_risks
from core.konten import (
    first_sentence, load_activities, load_consultation, load_milestones, milestone_article, milestone_for_age,
    milestone_progress, risk_sections,
)
from core.storage import BELUM_TERLIHAT, TERLIHAT
from core.ui import (
    CATEGORY_COLORS, age_limit_info, age_parts, article_dialog, format_age, format_date, icon_card, milestone_summary, notice_card,
    page_header, require_profile, saving, source_links, text_card,
)

LABEL = {TERLIHAT: "Sudah terlihat", BELUM_TERLIHAT: "Belum terlihat"}
RIWAYAT_TAMPIL = 5

page_header("Milestone", "Amati kemampuan si kecil, sedikit demi sedikit.", "tippy_peluk_bayi")

profil = require_profile()
hari_ini = date.today()
umur_bulan = age_parts(profil["tanggal_lahir"], hari_ini)[0]
st.markdown(f"**{profil['nama']}** · {format_age(profil['tanggal_lahir'], hari_ini)}")
age_limit_info(profil, "Daftar terakhir di sini adalah usia 5 tahun.")

# ---------------------------------------------------------------- kelompok usia
semua = load_milestones()
label_usia = {k["usia_bulan"]: k["usia_label"] for k in semua}
sesuai = milestone_for_age(semua, umur_bulan)  # None jika umur anak di bawah kelompok pertama
usia_sesuai = sesuai["usia_bulan"] if sesuai else None

usia = st.selectbox(
    "Kelompok usia", list(label_usia), index=list(label_usia).index(usia_sesuai) if sesuai else 0,
    format_func=lambda u: label_usia[u] + (" (sesuai umur sekarang)" if u == usia_sesuai else ""),
)
kelompok = next(k for k in semua if k["usia_bulan"] == usia)
teks_milestone = [m for _, isi in kelompok["per_domain"] for m in isi]
jawaban = storage.get_milestone_checklist().get(usia, {})


def kunci(i):
    return f"ms_{usia}_{i}"


def simpan():
    isi = {m: st.session_state.get(kunci(i)) for i, m in enumerate(teks_milestone)}
    isi = {m: s for m, s in isi.items() if s}
    if not isi and not jawaban:
        st.toast("Belum ada yang diisi. Pilih minimal satu milestone dulu, ya.", icon="📝")
        return
    with saving():
        storage.save_checkin(usia, isi, len(teks_milestone), hari_ini)


def kartu_konsultasi():
    """Dua kartu ringkas; isi lengkapnya dari data/konten/ ada di pop up."""
    risiko = load_risks()
    patokan = risiko["RISK022"]
    if notice_card("milestone", "🌱", patokan["judul"], first_sentence(patokan["penjelasan_risiko"])):
        article_dialog(*milestone_article())
    skrining = [
        r for r in (risiko["RISK024"], risiko["RISK025"]) if r["usia_bulan_min"] <= umur_bulan <= r["usia_bulan_max"]
    ]
    judul = "Kapan perlu konsultasi?"
    if notice_card("konsultasi", "🩺", judul, daftar=[r["kapan_ke_tenaga_kesehatan"] for r in (patokan, *skrining)]):
        konsultasi = load_consultation()
        article_dialog(
            judul,
            [*((k["topik"], k["isi"]) for k in konsultasi), *((r["judul"], r["penjelasan_risiko"]) for r in skrining),
             *(risk_sections(*skrining) if skrining else [])],
            [(r["sumber"], r["url"]) for r in (*konsultasi, *skrining)],
        )


# ---------------------------------------------------------------- checklist
ada_belum = usia <= umur_bulan and BELUM_TERLIHAT in jawaban.values()
if usia > umur_bulan:
    icon_card(
        "🌱",
        f"Untuk usia {kelompok['usia_label']} nanti",
        f"{profil['nama']} belum sampai di usia ini, jadi daftarnya cukup dibaca dulu dan belum perlu diisi.",
        CATEGORY_COLORS["Perkembangan"],
    )
    text_card(f"Milestone usia {kelompok['usia_label']}", kelompok["per_domain"])
else:
    milestone_summary(
        f"Ringkasan usia {kelompok['usia_label']}", milestone_progress(kelompok["per_domain"], jawaban),
    )
    st.header("Checklist")
    with st.form("form_milestone"):
        st.caption("Pilih yang sesuai, lalu simpan. Ketuk lagi untuk mengosongkan.")
        i = 0
        for domain, isi in kelompok["per_domain"]:
            st.subheader(domain, anchor=False)
            for m in isi:
                # Diisi dari data tersimpan hanya saat pertama tampil, supaya pilihan yang belum disimpan tidak hilang
                if kunci(i) not in st.session_state:
                    st.session_state[kunci(i)] = jawaban.get(m)
                st.segmented_control(m, list(LABEL), format_func=LABEL.get, key=kunci(i), width="stretch")
                i += 1
        st.form_submit_button("Simpan check-in", type="primary", width="stretch", on_click=simpan)

    if ada_belum:
        with st.container(key="ms_konsultasi"):
            st.header("Ada yang belum terlihat?")
            kartu_konsultasi()

# ---------------------------------------------------------------- aktivitas (file opsional)
aktivitas = load_activities(umur_bulan)
if aktivitas:
    st.header("Ide aktivitas")
    text_card(f"Untuk umur {umur_bulan} bulan", *aktivitas)

# ---------------------------------------------------------------- riwayat
riwayat = [
    f"{format_date(r['tanggal'])} · usia {label_usia.get(r['usia_bulan'], str(r['usia_bulan']) + ' bulan')}: "
    f"{r['terlihat']} dari {r['total']} sudah terlihat, {r['belum']} belum terlihat"
    for r in storage.get_checkins()
]
if riwayat:
    st.header("Riwayat check-in")
    text_card("Check-in terakhir", [("", riwayat[:RIWAYAT_TAMPIL])])
    if riwayat[RIWAYAT_TAMPIL:]:
        with st.expander(f"Check-in sebelumnya ({len(riwayat) - RIWAYAT_TAMPIL})"):
            text_card("Check-in sebelumnya", [("", riwayat[RIWAYAT_TAMPIL:])])

sumber = "<br>".join(source_links(nama, url) for nama, url in kelompok["sumber"])
# Kalimat ini sudah ada di kartu "Ada yang belum terlihat?", jadi tidak diulang saat kartunya tampil
patokan_singkat = "" if ada_belum else (
    "<b>Milestone adalah patokan, bukan diagnosis. Setiap anak berkembang dengan kecepatan berbeda.</b><br>"
)
st.html(f'<div class="gwm-kecil">{patokan_singkat}{sumber}</div>')
