"""Formulir profil dan foto anak beserta validasinya, dipakai halaman Profil dan pengenalan aplikasi."""

from datetime import date, timedelta

import streamlit as st

from core import storage
from core.foto import JENIS, MAKS_MB, FotoDitolak, process_photo
from core.ui import format_date, photo_html, saving

JENIS_KELAMIN = ["laki-laki", "perempuan"]
FORM_KE = "gwm_form_profil_ke"


def fresh_form():
    """Mulai formulir dari awal. Dipanggil saat formulir dibuka, supaya isian yang dulu batal disimpan tidak muncul lagi."""
    st.session_state[FORM_KE] = st.session_state.get(FORM_KE, 0) + 1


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


def _pilih_foto(label, kunci):
    """Kolom unggah foto dan keterangan tempat penyimpanannya."""
    file = st.file_uploader(label, type=JENIS, max_upload_size=MAKS_MB, key=f"profil_foto_{kunci}")
    tempat = "Foto hanya tersimpan di tab browser ini." if storage.public_mode() else "Foto disimpan di perangkat ini."
    st.caption(f"JPG, PNG, atau WEBP, paling besar {MAKS_MB} MB. {tempat}")
    return file


def profile_form(label="Simpan profil", baru=False, tunda=False):
    """Formulir profil anak aktif, atau formulir kosong untuk anak tambahan jika baru=True.

    Mengembalikan True jika baru saja tersimpan. Jika ada yang perlu diperbaiki, isiannya tetap di formulir.
    tunda: lihat saving() di core/ui.py.
    """
    hari_ini = date.today()
    profil = None if baru else storage.get_profile()
    # Isian anak lain, dan isian dari formulir yang dibuka sebelumnya, tidak ikut terbawa
    kunci = f"{'baru' if baru else storage.active_id() or 'pertama'}_{st.session_state.get(FORM_KE, 0)}"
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
        ada_foto = not baru and storage.get_photo(storage.active_id()) is not None
        file = _pilih_foto("Ganti foto (opsional)" if ada_foto else "Foto (opsional)", kunci)
        simpan = st.form_submit_button(label, type="primary", width="stretch")

    if not simpan:
        return False
    masalah = profile_problems(nama, lahir, jenis_kelamin, [] if baru else storage.get_measurements(), hari_ini)
    foto = None
    if file is not None:
        try:
            foto = process_photo(file.getvalue())
        except FotoDitolak as e:
            masalah.append(str(e))
    if masalah:
        st.warning("\n".join(f"- {m}" for m in masalah) if len(masalah) > 1 else masalah[0])
        return False
    tersimpan = False
    with saving(tunda):
        (storage.add_child if baru else storage.save_profile)(nama.strip(), lahir, jenis_kelamin, foto)
        tersimpan = True
    return tersimpan


def photo_form(nama):
    """Pilih foto baru untuk anak aktif, dengan pratinjau. Mengembalikan True jika baru saja tersimpan."""
    file = _pilih_foto("Pilih foto", f"saja_{st.session_state.get(FORM_KE, 0)}")
    foto = None
    if file is not None:
        try:
            foto = process_photo(file.getvalue())
        except FotoDitolak as e:
            st.warning(str(e))
        else:
            st.html(f'<div class="gwm-pratinjau">{photo_html(foto, nama)}<span>Fotonya akan tampil seperti ini.</span></div>')
    tersimpan = False
    if st.button("Simpan foto", type="primary", width="stretch", key="foto_simpan", disabled=foto is None):
        with saving(tunda=True):
            storage.save_photo(foto)
            tersimpan = True
    return tersimpan
