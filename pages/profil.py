"""Halaman Profil: nama, tanggal lahir, dan jenis kelamin anak."""

from datetime import date

import streamlit as st

from core import storage
from core.pembuka import restart_intro
from core.profile_form import profile_form
from core.ui import CATEGORY_COLORS, age_limit_info, format_age, format_date, icon_card, page_header

page_header("Profil Anak", "Data ini dipakai untuk menghitung umur dan hasil pemantauan.", "wajah_gembira")
icon_card(
    "🌱", "Untuk anak usia 0–60 bulan",
    "GrowWithMe! disiapkan untuk balita, sejak lahir sampai 5 tahun.", CATEGORY_COLORS["Kesehatan"],
)

profile_form()

profil = storage.get_profile()
if profil and profil["tanggal_lahir"] <= date.today():
    icon_card(
        "👶",
        profil["nama"],
        f"Umur: {format_age(profil['tanggal_lahir'], date.today())}\n"
        f"Tanggal lahir: {format_date(profil['tanggal_lahir'])}\n"
        f"Jenis kelamin: {profil['jenis_kelamin'].capitalize()}",
    )
    age_limit_info(profil, "Prediksi pertumbuhan dinonaktifkan; catatan yang sudah ada tetap bisa dilihat.")
elif profil:
    st.warning("Tanggal lahir yang tersimpan ada di masa depan. Mohon perbaiki di formulir di atas.")

st.button("Lihat pengenalan lagi", icon=":material/replay:", key="kenalan_ulang", width="stretch", on_click=restart_intro)
