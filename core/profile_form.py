"""Formulir profil anak beserta validasinya, dipakai halaman Profil dan pengenalan aplikasi."""

from datetime import date, timedelta

import streamlit as st

from core import storage
from core.ui import format_date, saving

JENIS_KELAMIN = ["laki-laki", "perempuan"]


def profile_problems(nama, lahir, jenis_kelamin, pengukuran, hari_ini):
    """Daftar pesan untuk isian yang perlu diperbaiki; kosong jika semuanya valid."""
    masalah = []
    if not nama.strip():
        masalah.append("Nama anak belum diisi.")
    if lahir is None:
        masalah.append("Tanggal lahir wajib diisi, karena dipakai untuk menghitung umur.")
    elif lahir > hari_ini:
        masalah.append(f"Tanggal lahir tidak boleh di masa depan (hari ini {format_date(hari_ini)}).")
    elif pengukuran and pengukuran[0]["tanggal"] < lahir:
        masalah.append(
            f"Ada pengukuran tertanggal {format_date(pengukuran[0]['tanggal'])}, sebelum tanggal lahir ini. "
            "Mohon cek tanggal lahirnya, atau hapus pengukuran tersebut di halaman Pertumbuhan."
        )
    if jenis_kelamin is None:
        masalah.append("Jenis kelamin belum dipilih.")
    return masalah


def profile_form(label="Simpan profil", baru=False, tunda=False):
    """Formulir profil anak aktif, atau formulir kosong untuk anak tambahan jika baru=True.

    Mengembalikan True jika baru saja tersimpan. tunda: lihat saving() di core/ui.py.
    """
    hari_ini = date.today()
    profil = None if baru else storage.get_profile()
    kunci = "baru" if baru else storage.active_id() or "pertama"  # isian anak lain tidak ikut terbawa
    lahir_lama = profil["tanggal_lahir"] if profil else None

    with st.form(f"form_profil_{kunci}"):
        nama = st.text_input("Nama anak", value=profil["nama"] if profil else "", max_chars=50, key=f"profil_nama_{kunci}")
        lahir = st.date_input(
            "Tanggal lahir",
            value=lahir_lama,
            min_value=min(date(hari_ini.year - 10, 1, 1), lahir_lama or hari_ini),
            # Tanggal masa depan bisa dipilih, lalu ditolak dengan pesan berbahasa Indonesia di bawah
            max_value=max(hari_ini + timedelta(days=366), lahir_lama or hari_ini),
            format="DD/MM/YYYY",
            key=f"profil_lahir_{kunci}",
        )
        jenis_kelamin = st.radio(
            "Jenis kelamin",
            JENIS_KELAMIN,
            index=JENIS_KELAMIN.index(profil["jenis_kelamin"]) if profil else None,
            format_func=str.capitalize,
            horizontal=True,
            key=f"profil_kelamin_{kunci}",
        )
        simpan = st.form_submit_button(label, type="primary", width="stretch")

    if not simpan:
        return False
    masalah = profile_problems(nama, lahir, jenis_kelamin, [] if baru else storage.get_measurements(), hari_ini)
    if masalah:
        st.warning("\n".join(f"- {m}" for m in masalah) if len(masalah) > 1 else masalah[0])
        return False
    tersimpan = False
    with saving(tunda):
        (storage.add_child if baru else storage.save_profile)(nama.strip(), lahir, jenis_kelamin)
        tersimpan = True
    return tersimpan
