"""GrowWithMe! — titik masuk aplikasi.

Jalankan dari folder proyek:
    .venv\\Scripts\\python.exe -m streamlit run app.py
"""

import logging
from pathlib import Path

import streamlit as st

from core.pembuka import show_intro, show_splash
from core.ui import back_link, bottom_nav, error_card, footer, page_transition

ROOT = Path(__file__).resolve().parent

st.set_page_config(page_title="GrowWithMe!", page_icon="🌱", layout="centered")
st.html(ROOT / "assets" / "style.css")

# Lima halaman di navigasi bawah.
HALAMAN = [
    st.Page("pages/beranda.py", title="Beranda", icon=":material/home:", default=True),
    st.Page("pages/pertumbuhan.py", title="Tumbuh", icon=":material/monitoring:"),
    st.Page("pages/wippy.py", title="Wippy", icon=":material/chat:"),
    st.Page("pages/imunisasi.py", title="Imunisasi", icon=":material/vaccines:"),
    st.Page("pages/profil.py", title="Profil", icon=":material/child_care:"),
]
# Halaman yang dibuka dari Beranda atau dari chat, tanpa tombol di navigasi bawah.
HALAMAN_LAIN = [
    st.Page("pages/milestone.py", title="Milestone", icon=":material/checklist:"),
    st.Page("pages/info.py", title="Knowledge Hub", icon=":material/menu_book:"),
]

halaman = st.navigation(HALAMAN + HALAMAN_LAIN, position="hidden")
page_transition(halaman.title)
show_splash()
footer()  # tampil paling bawah lewat CSS; dibuat di sini supaya tetap ada saat halaman memanggil st.stop()
try:
    show_intro()
except Exception:  # st.stop() dan st.rerun() bukan turunan Exception, jadi tidak ikut tertangkap
    logging.getLogger("growwithme").exception("Pengenalan gagal dimuat")
    error_card()
    st.stop()

# Sebelum halaman.run(), supaya navigasi tetap ada saat halaman memanggil st.stop()
bottom_nav(HALAMAN, halaman)
if halaman.title != HALAMAN[0].title:  # Beranda adalah halaman awal, jadi tidak punya tombol Kembali
    back_link(HALAMAN[0])
try:
    halaman.run()
except Exception:
    logging.getLogger("growwithme").exception("Halaman %s gagal dimuat", halaman.title)
    error_card()
