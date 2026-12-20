"""Halaman Profil: kartu profil anak, lalu ubah data, foto, tambah, dan hapus anak lewat pop up."""

from datetime import date

import streamlit as st

from core import storage
from core.pembuka import restart_intro
from core.profile_form import fresh_form, photo_form, profile_form
from core.ui import (
    CATEGORY_COLORS, GAGAL_SIMPAN, age_limit_info, child_picker, format_age, format_date, icon_card, page_header,
    photo_html, saving, toast_later,
)


def tombol_batal(key):
    if st.button("Batal", width="stretch", key=key):
        st.rerun()


@st.dialog("Ubah data anak")
def ubah_data():
    if profile_form(tunda=True):
        st.rerun()
    tombol_batal("profil_batal")


@st.dialog("Tambah anak")
def tambah_anak():
    if profile_form("Simpan anak baru", baru=True, tunda=True):
        st.rerun()
    tombol_batal("anak_batal")


@st.dialog("Ganti foto")
def ganti_foto(nama):
    if photo_form(nama):
        st.rerun()
    tombol_batal("foto_batal")


@st.dialog("Hapus profil anak?")
def hapus_anak(id_anak, nama):
    st.text(f"Profil {nama} beserta foto dan catatan pertumbuhan, imunisasi, dan milestone-nya akan dihapus. "
            "Catatan anak lain tidak berubah. Data yang dihapus tidak bisa dikembalikan lewat aplikasi.")
    if st.button("Ya, hapus", type="primary", width="stretch", key="anak_hapus_ya"):
        try:
            storage.delete_child(id_anak)
        except OSError:
            st.error(GAGAL_SIMPAN)
        else:
            toast_later("Profil anak sudah dihapus")
            st.rerun()
    tombol_batal("anak_hapus_batal")


def kartu_profil(profil, foto):
    hari_ini, lahir = date.today(), profil["tanggal_lahir"]
    icon_card(
        "👶",
        profil["nama"],
        f"Umur: {format_age(lahir, hari_ini) if lahir <= hari_ini else 'belum bisa dihitung'}\n"
        f"Tanggal lahir: {format_date(lahir)}\n"
        f"Jenis kelamin: {profil['jenis_kelamin'].capitalize()}",
        gambar=photo_html(foto, profil["nama"]),
    )
    if lahir > hari_ini:
        st.warning('Tanggal lahir yang tersimpan ada di masa depan. Perbaiki lewat "Ubah data", ya.')
    else:
        age_limit_info(profil, "Prediksi pertumbuhan dinonaktifkan; catatan yang sudah ada tetap bisa dilihat.")


def info_usia():
    icon_card(
        "🌱", "Untuk anak usia 0–60 bulan",
        "GrowWithMe! disiapkan untuk balita, sejak lahir sampai 5 tahun.", CATEGORY_COLORS["Kesehatan"],
    )


page_header("Profil Anak", "Data ini dipakai untuk menghitung umur dan hasil pemantauan.", "wajah_gembira")
child_picker()
profil = storage.get_profile()

if profil is None:
    info_usia()
    if profile_form(tunda=True):
        st.rerun()  # supaya yang tampil kartu profilnya, bukan formulir yang masih terisi
else:
    foto = storage.get_photo(storage.active_id())
    kartu_profil(profil, foto)
    if st.button("Ubah data", icon=":material/edit:", type="primary", key="ubah_data", width="stretch", on_click=fresh_form):
        ubah_data()
    with st.container(key="tombol_foto", horizontal=True, wrap=False):
        if st.button("Ganti foto", icon=":material/photo_camera:", key="ganti_foto", width="stretch", on_click=fresh_form):
            ganti_foto(profil["nama"])
        if foto and st.button("Hapus foto", icon=":material/hide_image:", key="foto_hapus", width="stretch"):
            terhapus = False
            with saving(tunda=True):
                storage.delete_photo()
                terhapus = True
            if terhapus:
                st.rerun()
    penuh = len(storage.get_children()) >= storage.MAKS_ANAK
    if st.button("Tambah anak", icon=":material/person_add:", key="tambah_anak", width="stretch", disabled=penuh,
                 on_click=fresh_form):
        tambah_anak()
    if penuh:
        st.caption(f"Sudah ada {storage.MAKS_ANAK} anak, jumlah terbanyak yang bisa dicatat.")
    if st.button("Hapus profil ini", icon=":material/delete:", key="anak_hapus", width="stretch"):
        hapus_anak(storage.active_id(), profil["nama"])
    info_usia()
st.button("Lihat pengenalan lagi", icon=":material/replay:", key="kenalan_ulang", width="stretch", on_click=restart_intro)
