"""Halaman Profil: pilih, ubah, tambah, dan hapus profil anak."""

from datetime import date

import streamlit as st

from core import storage
from core.pembuka import restart_intro
from core.profile_form import profile_form
from core.ui import (
    CATEGORY_COLORS, GAGAL_SIMPAN, age_limit_info, child_picker, format_age, format_date, icon_card, page_header, toast_later,
)


@st.dialog("Tambah anak")
def tambah_anak():
    if profile_form("Simpan anak baru", baru=True, tunda=True):
        st.rerun()


@st.dialog("Hapus profil anak?")
def hapus_anak(id_anak, nama):
    st.text(f"Profil {nama} beserta catatan pertumbuhan, imunisasi, dan milestone-nya akan dihapus. "
            "Catatan anak lain tidak berubah. Data yang dihapus tidak bisa dikembalikan lewat aplikasi.")
    if st.button("Ya, hapus", type="primary", width="stretch", key="anak_hapus_ya"):
        try:
            storage.delete_child(id_anak)
        except OSError:
            st.error(GAGAL_SIMPAN)
        else:
            toast_later("Profil anak sudah dihapus")
            st.rerun()
    if st.button("Batal", width="stretch", key="anak_hapus_batal"):
        st.rerun()


page_header("Profil Anak", "Data ini dipakai untuk menghitung umur dan hasil pemantauan.", "wajah_gembira")
icon_card(
    "🌱", "Untuk anak usia 0–60 bulan",
    "GrowWithMe! disiapkan untuk balita, sejak lahir sampai 5 tahun.", CATEGORY_COLORS["Kesehatan"],
)

child_picker()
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

if profil:
    penuh = len(storage.get_children()) >= storage.MAKS_ANAK
    if st.button("Tambah anak", icon=":material/person_add:", key="tambah_anak", width="stretch", disabled=penuh):
        tambah_anak()
    if penuh:
        st.caption(f"Sudah ada {storage.MAKS_ANAK} anak, jumlah terbanyak yang bisa dicatat.")
    if st.button("Hapus profil ini", icon=":material/delete:", key="anak_hapus", width="stretch"):
        hapus_anak(storage.active_id(), profil["nama"])
st.button("Lihat pengenalan lagi", icon=":material/replay:", key="kenalan_ulang", width="stretch", on_click=restart_intro)
