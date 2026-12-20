"""Halaman Milestone: checklist perkembangan CDC per usia, bantuan per butir, dan Hasil Perkembangan."""

from datetime import date

import streamlit as st

from core import storage
from core.dashboard import development
from core.immunization import load_risks
from core.konten import (
    first_sentence, load_activities, load_consultation, load_milestones, milestone_article, milestone_for_age,
    milestone_progress, risk_sections,
)
from core.perkembangan import (
    KONSULTASI, PANTAU, evaluate, exact_age, history_changes, load_guides, stimulation, upper_limit,
)
from core.storage import BELUM_TERLIHAT, HILANG, TERLIHAT
from core.ui import (
    CATEGORY_COLORS, age_limit_info, age_parts, article_dialog, development_domain, development_history,
    development_summary, format_age, format_date, format_number, icon_card, milestone_help, milestone_summary,
    notice_card, page_header, require_profile, saving, source_links, text_card,
)

LABEL = {TERLIHAT: "Sudah terlihat", BELUM_TERLIHAT: "Belum terlihat"}
TAB = ["Checklist", "Hasil Perkembangan"]
RIWAYAT_TAMPIL = 5

page_header("Milestone", "Amati kemampuan si kecil, sedikit demi sedikit.", "tippy_peluk_bayi")

profil = require_profile()
hari_ini = date.today()
umur_bulan = age_parts(profil["tanggal_lahir"], hari_ini)[0]
umur = exact_age((hari_ini - profil["tanggal_lahir"]).days)
st.markdown(f"**{profil['nama']}** · {format_age(profil['tanggal_lahir'], hari_ini)}")
age_limit_info(profil, "Daftar terakhir di sini adalah usia 5 tahun.")

semua = load_milestones()
label_usia = {k["usia_bulan"]: k["usia_label"] for k in semua}
sesuai = milestone_for_age(semua, umur_bulan)  # None jika umur anak di bawah kelompok pertama
usia_sesuai = sesuai["usia_bulan"] if sesuai else None
aturan = load_guides()[1]

# Tab yang terbuka pertama kali ditentukan oleh tombol di Beranda; setelah itu perpindahannya diatur browser
tab_checklist, tab_hasil = st.tabs(TAB, default=st.session_state.get("ms_tab", TAB[0]))


# ---------------------------------------------------------------- checklist
def kunci(i):
    return f"ms_{usia}_{i}"


def pilihan_sekarang():
    """{teks: status} dari pilihan di layar, termasuk yang belum disimpan."""
    isi = {}
    for i, m in enumerate(teks_milestone):
        status = st.session_state.get(kunci(i))
        if status == BELUM_TERLIHAT and st.session_state.get(f"{kunci(i)}_hilang"):
            status = HILANG
        if status:
            isi[m] = status
    return isi


def simpan():
    isi = pilihan_sekarang()
    if not isi and not jawaban:
        st.toast("Belum ada yang diisi. Pilih minimal satu milestone dulu, ya.", icon="📝")
        return
    hasil = evaluate(semua, {**storage.get_milestone_checklist(), usia: isi}, umur_bulan, umur)
    with saving():
        storage.save_checkin(usia, isi, len(teks_milestone), hari_ini, hasil["tingkat"])


def bantuan(i, m, domain):
    """Di bawah butir yang ditandai belum terlihat: usia umum, rentang wajar, kegiatan, dan kapan konsultasi."""
    hilang = st.checkbox("Dulu sudah bisa, sekarang tidak lagi", key=f"{kunci(i)}_hilang")
    batas = upper_limit(usia, m)
    bagian = [("Usia umum", f"sebagian besar anak sudah bisa pada usia {kelompok['usia_label']}")]
    lewat = batas is not None and umur > batas
    if batas is not None:
        bagian.append(("Rentang wajar WHO", f"sampai ±{format_number(batas)} bulan" + (", dan sudah lewat" if lewat else "")))
    bagian.append(("Kegiatan yang bisa dicoba", stimulation(usia)[0].get(domain, [])))
    if hilang:
        kapan = aturan["kehilangan_kemampuan"]["aturan_konsultasi"]
    elif lewat or (batas is None and usia != usia_sesuai):
        kapan = "jika sekarang masih belum terlihat, bicarakan dengan tenaga kesehatan."
    elif batas is not None:
        kapan = f"jika belum terlihat setelah umur {format_number(batas)} bulan, atau kapan pun Parents khawatir."
    else:
        kapan = ("jika masih belum terlihat pada check-in kelompok usia berikutnya, atau kapan pun Parents khawatir."
                 if usia != semua[-1]["usia_bulan"] else
                 "jika masih belum terlihat pada check-in berikutnya, atau kapan pun Parents khawatir.")
    bagian.append(("Kapan konsultasi", kapan))
    milestone_help(bagian, konsultasi=hilang or lewat)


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


with tab_checklist:
    usia = st.selectbox(
        "Kelompok usia", list(label_usia), index=list(label_usia).index(usia_sesuai) if sesuai else 0,
        format_func=lambda u: label_usia[u] + (" (sesuai umur sekarang)" if u == usia_sesuai else ""),
    )
    kelompok = next(k for k in semua if k["usia_bulan"] == usia)
    teks_milestone = [m for _, isi in kelompok["per_domain"] for m in isi]
    jawaban = storage.get_milestone_checklist().get(usia, {})
    ada_belum = usia <= umur_bulan and any(s in (BELUM_TERLIHAT, HILANG) for s in jawaban.values())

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
        # Bukan st.form, supaya bantuan langsung muncul saat "Belum terlihat" dipilih. Data tetap baru disimpan lewat tombol.
        with st.container(key="kartu_checklist"):
            st.caption("Pilih yang sesuai, lalu simpan. Ketuk lagi untuk mengosongkan.")
            i = 0
            for domain, isi in kelompok["per_domain"]:
                st.subheader(domain, anchor=False)
                for m in isi:
                    # Diisi dari data tersimpan hanya saat pertama tampil, supaya pilihan yang belum disimpan tidak hilang
                    if kunci(i) not in st.session_state:
                        st.session_state[kunci(i)] = BELUM_TERLIHAT if jawaban.get(m) == HILANG else jawaban.get(m)
                        st.session_state[f"{kunci(i)}_hilang"] = jawaban.get(m) == HILANG
                    st.segmented_control(m, list(LABEL), format_func=LABEL.get, key=kunci(i), width="stretch")
                    if st.session_state[kunci(i)] == BELUM_TERLIHAT:
                        bantuan(i, m, domain)
                    i += 1
            if pilihan_sekarang() != jawaban:
                st.caption("Ada perubahan yang belum disimpan.")
            st.button("Simpan check-in", type="primary", width="stretch", key="simpan_checkin", on_click=simpan)

        if ada_belum:
            with st.container(key="ms_konsultasi"):
                st.header("Ada yang belum terlihat?")
                kartu_konsultasi()

    # aktivitas (file opsional dari tim)
    aktivitas = load_activities(umur_bulan)
    if aktivitas:
        st.header("Ide aktivitas")
        text_card(f"Untuk umur {umur_bulan} bulan", *aktivitas)

    sumber = "<br>".join(source_links(nama, url) for nama, url in kelompok["sumber"])
    # Kalimat ini sudah ada di kartu "Ada yang belum terlihat?", jadi tidak diulang saat kartunya tampil
    patokan_singkat = "" if ada_belum else (
        "<b>Milestone adalah patokan, bukan diagnosis. Setiap anak berkembang dengan kecepatan berbeda.</b><br>"
    )
    st.html(f'<div class="gwm-kecil">{patokan_singkat}{sumber}</div>')


# ---------------------------------------------------------------- hasil
def tampilkan_hasil(hasil):
    development_summary(hasil["tingkat"], f"{profil['nama']} · checklist usia {hasil['usia_label']}")
    if hasil["tingkat"] == KONSULTASI:
        text_card("Ceritakan ini ke tenaga kesehatan", [
            ("", [f"{b['teks']}: {b['alasan']}." for b in hasil["konsultasi"]]),
            ("", "Jika sekarang sudah bisa, perbarui jawabannya di tab Checklist pada kelompok usianya."),
        ])
    kegiatan, sumber_kegiatan = stimulation(hasil["usia"])
    for d in hasil["domain"]:
        development_domain(d, kegiatan.get(d["nama"], []))
    sumber = list(sumber_kegiatan) if any(d["pantau"] or d["wajar"] or d["konsultasi"] for d in hasil["domain"]) else []
    if any(b["batas"] for d in hasil["domain"] for k in ("wajar", "konsultasi") for b in d[k]):
        r = next(iter(load_guides()[0].values()))
        sumber.append((r["sumber"], r["url"]))
    ajakan = "Isi checklist lagi bulan depan untuk melihat perubahannya. " if hasil["tingkat"] == PANTAU else ""
    st.html(
        f'<div class="gwm-kecil"><b>{ajakan}Ini alat bantu pemantauan, bukan diagnosis. Setiap anak berkembang dengan '
        f'kecepatannya sendiri.</b><br>{aturan["prematur"]["aturan_konsultasi"]}<br>'
        + "<br>".join(source_links(nama, url) for nama, url in sumber) + "</div>"
    )


with tab_hasil:
    hasil = development(profil, hari_ini)
    if hasil is None:
        icon_card("🌱", "Belum ada hasil", "Daftar milestone dimulai dari usia 2 bulan.", CATEGORY_COLORS["Perkembangan"])
    elif not (hasil["terlihat"] or hasil["belum"] or hasil["konsultasi"]):
        icon_card(
            "📝", "Belum ada hasil",
            f"Isi checklist usia {hasil['usia_label']} dan simpan dulu. Hasilnya akan tampil di sini.",
            CATEGORY_COLORS["Perkembangan"],
        )
    else:
        tampilkan_hasil(hasil)

    checkins = storage.get_checkins()
    perubahan = history_changes(checkins)
    if perubahan:
        development_history(perubahan[-RIWAYAT_TAMPIL:])
    riwayat = [
        f"{format_date(r['tanggal'])} · usia {label_usia.get(r['usia_bulan'], str(r['usia_bulan']) + ' bulan')}: "
        f"{r['terlihat']} dari {r['total']} sudah terlihat, {r['belum']} belum terlihat"
        for r in checkins
    ]
    if riwayat:
        st.header("Riwayat check-in")
        text_card("Check-in terakhir", [("", riwayat[:RIWAYAT_TAMPIL])])
        if riwayat[RIWAYAT_TAMPIL:]:
            with st.expander(f"Check-in sebelumnya ({len(riwayat) - RIWAYAT_TAMPIL})"):
                text_card("Check-in sebelumnya", [("", riwayat[RIWAYAT_TAMPIL:])])
