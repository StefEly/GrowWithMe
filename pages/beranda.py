"""Halaman Beranda: ringkasan anak, grid menu, hal yang perlu diperhatikan, tips hari ini, artikel sesuai umur anak, dan FAQ."""

from datetime import date

import streamlit as st

from core import storage
from core.dashboard import development, development_text, milestone_notice, summary
from core.faq_aplikasi import app_faq
from core.konten import first_sentence, home_articles, load_articles, milestone_article
from core.ui import (
    age_limit_info, age_parts, article_body, article_card, article_thumb, category_chips, child_dashboard, child_picker,
    development_card, faq_list, format_age, notice_card, open_article, page_header, require_profile, tippy_icon,
)

# (kunci CSS, ikon, judul, keterangan, halaman tujuan)
MENU = [
    ("pertumbuhan", "📏", "Pertumbuhan", "Ukur dan pantau", "pages/pertumbuhan.py"),
    ("profil", "👶", "Profil", "Data si kecil", "pages/profil.py"),
    ("wippy", "🐻", "Tanya Wippy", "Teman bertanya", "pages/wippy.py"),
    ("milestone", "🧩", "Milestone", "Cek kemampuan", "pages/milestone.py"),
    ("imunisasi", "💉", "Imunisasi", "Jadwal dan catatan", "pages/imunisasi.py"),
    ("info", "📚", "Knowledge Hub", "Bacaan tepercaya", "pages/info.py"),
]
# Chip di Beranda -> kategori di Knowledge Hub
KATEGORI_HUB = {
    "Pertumbuhan": "Pertumbuhan Anak",
    "Perkembangan": "Tahapan Perkembangan",
    "Imunisasi": "Imunisasi",
    "Kesehatan": "Kesehatan Anak",
}


@st.dialog("Milestone si kecil")
def milestone_dialog(alasan):
    """Pop up sebelum halaman Milestone, hanya jika ada kemampuan yang ditandai belum terlihat. Gayanya netral."""
    judul, bagian, sumber = milestone_article()
    notice_card("milestone_beranda", "🧩", judul, alasan, tombol=None, sumber=sumber[0][0])
    # Expander, karena st.dialog tidak bisa dibuka dari dalam st.dialog
    with st.expander("Baca selengkapnya"):
        article_body("", bagian, sumber)
    if st.button("Buka Milestone", type="primary", width="stretch", key="dialog_buka_milestone"):
        st.switch_page("pages/milestone.py")


def tampilkan_faq():
    faq_list(app_faq(storage.public_mode()))


page_header("GrowWithMe!", "Teman orang tua baru dalam memantau tumbuh kembang anak.", "tippy_melambai")

child_picker()
profil = require_profile(tampilkan_faq)
hari_ini = date.today()
st.session_state.pop("ms_tab", None)  # menu Milestone membuka tab Checklist

age_limit_info(profil, "Prediksi pertumbuhan dinonaktifkan; catatan yang sudah ada tetap bisa dilihat.")

baris, perhatian = summary(profil, hari_ini)
child_dashboard(profil["nama"], format_age(profil["tanggal_lahir"], hari_ini), baris,
                storage.get_photo(storage.active_id()))

hasil = development(profil, hari_ini)
if hasil and development_card(development_text(hasil), hasil["tingkat"]):
    st.session_state["ms_tab"] = "Hasil Perkembangan"  # dibaca pages/milestone.py
    st.switch_page("pages/milestone.py")

st.header("Mau lihat apa hari ini?")
dipilih = category_chips(KATEGORI_HUB)
if dipilih:
    st.session_state["kategori_hub"] = KATEGORI_HUB[dipilih]
    st.switch_page("pages/info.py")

umur_bulan = age_parts(profil["tanggal_lahir"], hari_ini)[0]
tippy_icon("menu_wippy", "wajah_senyum")
with st.container(key="menu"):
    for awal in range(0, len(MENU), 2):
        for kolom, (kunci, ikon, judul, keterangan, tujuan) in zip(st.columns(2), MENU[awal:awal + 2]):
            if kolom.button(f"{judul} :small[{keterangan}]", icon=ikon, key=f"menu_{kunci}", width="stretch"):
                alasan = milestone_notice(umur_bulan) if kunci == "milestone" else ""
                if alasan:
                    milestone_dialog(alasan)
                else:
                    st.switch_page(tujuan)

# ---------------------------------------------------------------- perlu diperhatikan
artikel = {a["id"]: a for a in load_articles()}
if perhatian:
    st.header("Perlu diperhatikan")
    for kode, ikon, alasan, merah in perhatian:
        a = artikel[kode]
        # Deskripsinya dari materi yang sama dengan judul; keadaan anak ada di baris sendiri supaya tidak tercampur
        langkah = first_sentence(dict(a["bagian"])["Langkah selanjutnya"])
        if notice_card(f"perhatian_{kode}", ikon, a["judul"], langkah, sumber=a["sumber"], merah=merah, status=alasan):
            open_article(a)

# ---------------------------------------------------------------- bacaan
dipakai = {p[0] for p in perhatian}  # tidak diulang sebagai tips atau artikel
tips, untukmu = home_articles(
    [a for a in artikel.values() if a["id"] not in dipakai], umur_bulan, hari_ini,
)
if tips:
    st.header("Tahukah kamu?")
    if notice_card("tips", "💡", tips["judul"], tips["ringkas"], "Baca", sumber=tips["sumber"],
                   gambar=article_thumb(tips)):
        open_article(tips)
if untukmu:
    st.header("Artikel untukmu")
    with st.container(key="untukmu", horizontal=True, wrap=False):
        for a in untukmu:
            article_card(a, "geser")

tampilkan_faq()
