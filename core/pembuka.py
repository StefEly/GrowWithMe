"""Layar pembuka (splash) dan pengenalan aplikasi (onboarding). Dipanggil app.py sebelum halaman digambar.

Statusnya hanya ada di st.session_state, jadi layar pembuka muncul lagi jika halaman browser dimuat ulang.
"""

import time
from html import escape

import streamlit as st

from core import storage
from core.profile_form import profile_form
from core.ui import UKURAN_ILUSTRASI, tippy, toast_saved

SPLASH_SELESAI, SPLASH_MULAI = "gwm_splash_selesai", "gwm_splash_mulai"
BATAS_DETIK = 3  # rerun setelah ini tidak lagi menggambar splash, yang sudah memudar di browser

LANGKAH, SELESAI, ULANG = "gwm_kenalan_langkah", "gwm_kenalan_selesai", "gwm_kenalan_ulang"
TOAST = "gwm_kenalan_toast"

# (ikon, warna latar ikon, nama, penjelasan)
FITUR = [
    ("📏", "#E3F0E3", "Pertumbuhan", "Catat tinggi badan dan lingkar kepala, lalu lihat grafik standar WHO."),
    ("🧩", "#FBE3D3", "Milestone", "Amati kemampuan si kecil sesuai usianya."),
    ("💉", "#E2ECF8", "Imunisasi", "Lihat jadwal dan catat dosis yang sudah diberikan."),
    ("💬", "#FBE3D3", "Wippy", "Teman bertanya seputar tumbuh kembang anak."),
    ("📚", "#FBF1D6", "Knowledge Hub", "Bacaan singkat dengan sumber yang bisa dicek."),
]


# ---------------------------------------------------------------- layar pembuka
def _tutup_splash():
    st.session_state[SPLASH_SELESAI] = True


def show_splash():
    """Lapisan pembuka di atas halaman, sekali per sesi browser.

    Memudar sendiri lewat animasi CSS (lihat .st-key-splash di style.css), yang baru mulai setelah isinya terpasang
    di browser. Halaman dimuat di belakangnya, jadi tidak ada yang menunggu.
    """
    mulai = st.session_state.setdefault(SPLASH_MULAI, time.monotonic())
    if time.monotonic() - mulai > BATAS_DETIK:
        _tutup_splash()
    # Wadahnya selalu dibuat, supaya posisi elemen di bawahnya tidak bergeser saat splash selesai
    with st.container(key="splash"):
        if st.session_state.get(SPLASH_SELESAI):
            return
        st.html(
            f'<div class="gwm-splash">{tippy("tippy_melambai", 180)}<h1>GrowWithMe!</h1>'
            "<p>Growing Together, Every Little Step.</p></div>"
        )
        st.button("Mulai", type="primary", key="splash_mulai", on_click=_tutup_splash)


# ---------------------------------------------------------------- pengenalan
def restart_intro():
    """Untuk tombol "Lihat pengenalan lagi" di halaman Profil."""
    st.session_state[ULANG], st.session_state[LANGKAH] = True, 0


def _pindah(geser):
    st.session_state[LANGKAH] = st.session_state.get(LANGKAH, 0) + geser


def _selesai():
    st.session_state[SELESAI], st.session_state[ULANG], st.session_state[LANGKAH] = True, False, 0


def _selamat_datang():
    st.html(
        f'<div class="gwm-kenalan">{tippy("tippy_peluk_bayi", UKURAN_ILUSTRASI)}'
        "<h1>Selamat datang di GrowWithMe!</h1>"
        "<p>Teman orang tua untuk mencatat, memahami, dan mendampingi tumbuh kembang si kecil, sedikit demi sedikit.</p>"
        '<p class="gwm-kecil">Aplikasi ini untuk edukasi dan pemantauan, bukan pengganti tenaga kesehatan.</p></div>'
    )


def _batas_usia():
    st.html(
        '<div class="gwm-kenalan"><h1>Khusus balita</h1>'
        '<div class="gwm-usia"><div class="gwm-usia-angka">0–5 tahun</div><div>0–60 bulan</div></div>'
        "<p>Grafik, milestone, jadwal, dan bacaan di sini disiapkan untuk anak sejak lahir sampai 60 bulan. "
        "Untuk anak yang lebih besar, hasil pertumbuhan belum tersedia.</p></div>"
    )


def _fitur():
    kartu = "".join(
        f'<div class="gwm-card gwm-icon-card gwm-fitur"><div class="gwm-icon" style="background:{warna}" '
        f'aria-hidden="true">{ikon}</div><div><div class="gwm-card-title">{escape(nama)}</div>'
        f'<div class="gwm-card-body">{escape(teks)}</div></div></div>'
        for ikon, warna, nama, teks in FITUR
    )
    st.html(f'<div class="gwm-kenalan"><h1>Yang bisa dilakukan</h1></div><div class="gwm-fitur-daftar">{kartu}</div>')


def _buat_profil():
    tempat = "di tab browser ini" if storage.public_mode() else "di perangkat yang menjalankan aplikasi ini"
    st.html(
        '<div class="gwm-kenalan"><h1>Buat profil anak</h1>'
        f"<p>Umurnya dipakai untuk menyesuaikan isi aplikasi. Data disimpan {tempat}.</p></div>"
    )
    if profile_form("Simpan dan mulai"):
        st.session_state[TOAST] = True
        _selesai()
        st.rerun()


def show_intro():
    """Hanya jika belum ada profil (dan belum dilewati), atau saat diminta lagi dari halaman Profil."""
    if st.session_state.pop(TOAST, False):  # toast sebelum st.rerun() bisa tidak sempat terlihat
        toast_saved()
    ada_profil = storage.get_profile() is not None
    if not st.session_state.get(ULANG) and (ada_profil or st.session_state.get(SELESAI)):
        return
    # Yang sudah punya profil tidak diminta membuatnya lagi
    langkah = [_selamat_datang, _batas_usia, _fitur] + ([] if ada_profil else [_buat_profil])
    i = min(st.session_state.get(LANGKAH, 0), len(langkah) - 1)
    with st.container(key=f"kenalan_{i}"):
        langkah[i]()
        titik = "".join(f'<span class="{"gwm-titik-aktif" if n == i else ""}"></span>' for n in range(len(langkah)))
        st.html(f'<div class="gwm-titik" role="img" aria-label="Langkah {i + 1} dari {len(langkah)}">{titik}</div>')
        with st.container(key="kenalan_tombol", horizontal=True, wrap=False):
            if i:
                st.button("Kembali", key="kenalan_kembali", width="stretch", on_click=_pindah, args=(-1,))
            if langkah[i] is not _buat_profil:
                akhir = i == len(langkah) - 1
                st.button("Selesai" if akhir else "Lanjut", key="kenalan_lanjut", type="primary", width="stretch",
                          on_click=_selesai if akhir else _pindah, args=() if akhir else (1,))
        st.button("Lewati", key="kenalan_lewati", type="tertiary", width="stretch", on_click=_selesai)
    st.stop()
