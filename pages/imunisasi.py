"""Halaman Imunisasi: ringkasan, garis waktu dosis per usia, imunisasi kejar, dan info KIPI."""

from datetime import date
from itertools import groupby

import streamlit as st

from core import storage
from core.immunization import (
    AKAN_DATANG, BELUM_TERCATAT, BULAN_INI, SUDAH, TINDAK_LANJUT, dose_name, dose_status, find_description,
    load_descriptions, load_risks, load_schedule, next_doses,
)
from core.dashboard import next_dose_text
from core.storage import DOSIS_BELUM, DOSIS_SUDAH
from core.ui import (
    CATEGORY_COLORS, age_limit_info, age_parts, article_dialog, date_at_age, dose_card, dose_info, dose_summary, format_age,
    format_date, icon_card, notice_card, page_header, require_profile, risk_card, saving, source_links,
)

BANYAK_BELUM_TERCATAT = 3  # mulai jumlah ini, pemberitahuan untuk melengkapi catatan ditampilkan
TANYA_PETUGAS = "Tanyakan ke Puskesmas/dokter dengan membawa Buku KIA."

# Info saja: jadwal dan aturan status tetap mengikuti data/konten/imunisasi.csv (Kepmenkes 1098/2024)
HEKSAVALEN = (
    "Sejak 2025–2026 Kemenkes memperluas vaksin heksavalen secara bertahap. Vaksin ini menggabungkan DPT-HB-Hib dan IPV "
    "dalam satu suntikan pada usia 2, 3, dan 4 bulan, tetap disertai polio tetes (bOPV). Jika anak mendapat heksavalen, "
    "dosis DPT-HB-Hib dan IPV pada usia tersebut sudah tercakup. Ikuti jadwal dari tenaga kesehatan dan Buku KIA."
)
SUMBER_HEKSAVALEN = [
    ("Kemenkes, Satu Langkah, Enam Perlindungan: Kemenkes Canangkan Imunisasi Heksavalen Nasional",
     "https://kemkes.go.id/id/satu-langkah-enam-perlindungan-kemenkes-canangkan-imunisasi-heksavalen-nasional"),
    ("Kemenkes, Pemerintah Perkuat Perlindungan Anak melalui Imunisasi Heksavalen",
     "https://www.kemkes.go.id/id/pemerintah-perkuat-perlindungan-anak-melalui-imunisasi-heksavalen"),
]

# Status yang disimpan -> pilihan yang dilihat orang tua
PILIHAN = {None: "Belum tercatat", DOSIS_SUDAH: "Sudah diberikan", DOSIS_BELUM: "Belum diberikan"}

page_header("Imunisasi", "Lihat jadwal dan catat imunisasi si kecil.", "tippy_hati")

profil = require_profile()
lahir = profil["tanggal_lahir"]
hari_ini = date.today()
umur_bulan = age_parts(lahir, hari_ini)[0]

jadwal = load_schedule()
risiko = load_risks()
deskripsi = load_descriptions()
catatan = storage.get_immunizations()
status = {d["id"]: dose_status(d, umur_bulan, (hari_ini - lahir).days, catatan) for d in jadwal}
berikutnya = next_doses(jadwal, status)
per_usia = {usia: list(isi) for usia, isi in groupby(jadwal, key=lambda d: d["usia_bulan"])}


def jumlah(s):
    return list(status.values()).count(s)


def simpan_status(id_dosis):
    with saving():
        storage.set_immunization(id_dosis, st.session_state[f"imun_status_{id_dosis}"])


def simpan_tanggal(id_dosis):
    with saving():
        storage.set_immunization(id_dosis, DOSIS_SUDAH, st.session_state[f"imun_tgl_{id_dosis}"])


def kunci_usia(usia):
    return f"imun_usia_{usia}"


def relevan(usia):
    """Kelompok yang terbuka otomatis: jadwal bulan ini, jadwal berikutnya, atau perlu tindak lanjut."""
    return any(d in berikutnya or status[d["id"]] == TINDAK_LANJUT for d in per_usia[usia])


# Kelompok yang sedang terbuka, {usia: bool}. Disimpan sendiri karena Streamlit menganggap expander sebagai
# widget baru (dan menutupnya) setiap kali judulnya berubah, misalnya dari "0 sudah" menjadi "1 sudah".
terbuka = st.session_state.setdefault(f"imun_terbuka_{lahir}_{hari_ini}", {u: relevan(u) for u in per_usia})


def catat_buka(usia):
    terbuka[usia] = st.session_state[kunci_usia(usia)]


def lompat():
    """Buka hanya kelompok usia yang dipilih; jika pilihannya dikosongkan, kembali ke kelompok yang relevan."""
    pilihan = st.session_state["imun_lompat"]
    terbuka.update({u: relevan(u) if pilihan is None else u == pilihan for u in per_usia})


def judul_usia(usia):
    isi = [status[d["id"]] for d in per_usia[usia]]
    teks = f"**{usia} bulan** · {len(isi)} dosis · {isi.count(SUDAH)} sudah"
    return teks + (f" · 📌 {isi.count(TINDAK_LANJUT)}" if TINDAK_LANJUT in isi else "")


def tindakan(d):
    """Langkah selanjutnya untuk satu dosis, sesuai status tampilannya."""
    s = status[d["id"]]
    if s == SUDAH:
        return ("Tidak ada. Simpan Buku KIA sebagai catatan resmi." if catatan[d["id"]]["tanggal"]
                else "Isi tanggalnya jika tercantum di Buku KIA.")
    if s == AKAN_DATANG:
        return f"Siapkan Buku KIA untuk sekitar {format_date(date_at_age(lahir, d['usia_bulan']))}."
    if s == BULAN_INI:
        return "Tanyakan hari pelayanannya ke Posyandu, Puskesmas, atau dokter."
    return TANYA_PETUGAS if s == TINDAK_LANJUT else "Cocokkan dengan Buku KIA, lalu isi statusnya."


# ---------------------------------------------------------------- ringkasan
st.markdown(f"**{profil['nama']}** · {format_age(lahir, hari_ini)}")
age_limit_info(profil, "Jadwal di sini sampai usia 18 bulan, dan catatannya tetap bisa dilihat serta dilengkapi.")

kapan = next_dose_text(status, berikutnya, lahir)
dose_summary(jumlah(SUDAH), len(jadwal), kapan, [dose_name(d) for d in berikutnya], jumlah(TINDAK_LANJUT))

# Wadah tetap dibuat walaupun kosong, supaya posisi elemen di bawahnya tidak bergeser saat kartu ini hilang
with st.container():
    if jumlah(BELUM_TERCATAT) >= BANYAK_BELUM_TERCATAT:
        icon_card(
            "📝",
            "Yuk, lengkapi catatannya",
            f"{jumlah(BELUM_TERCATAT)} dosis belum tercatat, belum tentu belum diberikan. Cocokkan dengan Buku KIA.",
            CATEGORY_COLORS["Kesehatan"],
        )

icon_card("ℹ️", "Vaksin heksavalen", HEKSAVALEN, CATEGORY_COLORS["Imunisasi"], sumber=SUMBER_HEKSAVALEN)

# ---------------------------------------------------------------- garis waktu
st.header("Jadwal per usia")
st.pills("Lompat ke usia (bulan)", list(per_usia), key="imun_lompat", on_change=lompat, width="stretch", wrap=False)
for usia, kelompok in per_usia.items():
    st.session_state[kunci_usia(usia)] = terbuka[usia]
    with st.container(key=f"imun_garis_{usia}"), st.expander(
        judul_usia(usia), key=kunci_usia(usia), on_change=catat_buka, args=(usia,),
    ):
        for d in kelompok:
            kode = d["id"]
            simpanan = catatan.get(kode, {"status": None, "tanggal": None})
            tanggal = simpanan["tanggal"]
            with st.container(key=f"imun_dosis_{kode}"):
                rincian = [("Dosis ke-", str(d["dosis_ke"])), ("Usia pemberian", d["usia_pemberian"]), ("Cara", d["cara"])]
                if tanggal:
                    rincian.append(("Tanggal diberikan", format_date(tanggal)))
                dose_card(d["vaksin"], status[kode], rincian, tindakan(d))

                with st.expander("Ubah status dan info vaksin", key=f"imun_buka_{kode}"):
                    # Isi widget selalu mengikuti data tersimpan, bukan sebaliknya
                    st.session_state[f"imun_status_{kode}"] = simpanan["status"]
                    st.radio(
                        f"Status {dose_name(d)}", list(PILIHAN), format_func=PILIHAN.get, horizontal=True,
                        key=f"imun_status_{kode}", on_change=simpan_status, args=(kode,),
                    )
                    if simpanan["status"] == DOSIS_SUDAH:
                        st.session_state[f"imun_tgl_{kode}"] = tanggal
                        st.date_input(
                            "Tanggal diberikan (opsional)", key=f"imun_tgl_{kode}", format="DD/MM/YYYY",
                            # Tanggal tersimpan bisa di luar rentang jika tanggal lahir di profil diubah
                            min_value=min(lahir, hari_ini, tanggal or hari_ini),
                            max_value=max(hari_ini, tanggal or hari_ini),
                            on_change=simpan_tanggal, args=(kode,),
                        )
                    dose_info(d, find_description(deskripsi, d["vaksin"]))

# ---------------------------------------------------------------- imunisasi kejar
perlu = [d for d in jadwal if status[d["id"]] == TINDAK_LANJUT]
with st.container(key="imun_kejar"):
    if perlu:
        st.header("Imunisasi Kejar")
        if notice_card("kejar", "📌", "Dosis yang perlu ditanyakan", TANYA_PETUGAS, "Apa itu imunisasi kejar?",
                       chip=[dose_name(d) for d in perlu]):
            kejar, lengkapi = risiko["RISK019"], risiko["RISK018"]
            article_dialog(
                kejar["judul"],
                [("", kejar["penjelasan_risiko"]),
                 (lengkapi["judul"], lengkapi["penjelasan_risiko"]),
                 ("Langkah selanjutnya", [r["langkah_selanjutnya"] for r in (kejar, lengkapi)]),
                 ("Kapan ke tenaga kesehatan", [r["kapan_ke_tenaga_kesehatan"] for r in (kejar, lengkapi)]),
                 ("Jadwal kejar disusun oleh petugas", f"Aplikasi ini tidak menyusun jadwal kejar. {TANYA_PETUGAS}")],
                [(r["sumber"], r["url"]) for r in (kejar, lengkapi)],
            )

# ---------------------------------------------------------------- materi
info_usia = [
    risiko[k] for k in ("RISK020", "RISK021")
    if risiko[k]["usia_bulan_min"] <= umur_bulan <= risiko[k]["usia_bulan_max"]
]
if info_usia:
    with st.expander("Info imunisasi untuk usia ini"):
        for r in info_usia:
            risk_card(r)

with st.expander("Setelah imunisasi (KIPI)"):
    for kode in ("RISK008", "RISK009", "RISK010", "RISK011"):
        risk_card(risiko[kode])

st.html(
    '<div class="gwm-kecil">Jadwal mengikuti program pemerintah (Kepmenkes 1098/2024). '
    "Ikuti catatan di Buku KIA dan arahan tenaga kesehatan. "
    f"{source_links(jadwal[0]['sumber'], jadwal[0]['url'])}</div>"
)
