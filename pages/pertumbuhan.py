"""Halaman Pertumbuhan: catat pengukuran, status H/A dari model, lingkar kepala (rumus WHO), grafik, dan riwayat."""

from datetime import date

import pandas as pd
import streamlit as st

from core import lingkar_kepala, storage
from core.growth_chart import growth_chart, head_chart
from core.konten import first_sentence
from core.models import get_growth_predictor, predict_growth
from core.ui import (
    GAGAL_SIMPAN, age_limit_info, empty_card, format_age, format_date, format_number, history_header, history_row,
    icon_card, page_header, require_profile, saving, status_card, toast_later,
)
from growth_predictor import DAYS_PER_MONTH, DISCLAIMER, STATUS_INFO

STANDAR = "Standar: WHO Child Growth Standards 2006"
CARA_UKUR_KEPALA = (
    "Cara mengukur lingkar kepala: pakai pita ukur yang tidak melar, lingkarkan di bagian kepala yang paling lebar (di atas "
    "alis dan telinga, melewati tonjolan belakang kepala), lalu baca sampai 0,1 cm."
)
BERAT_DICATAT = "Berat badan hanya dicatat sebagai riwayat, belum dinilai atau dikelompokkan oleh aplikasi."

page_header("Pertumbuhan", "Catat dan pantau tinggi badan serta lingkar kepala si kecil.", "tippy_bermain")

profil = require_profile()
lahir = profil["tanggal_lahir"]
hari_ini = date.today()


def umur_hari(tanggal):
    return (tanggal - lahir).days


def prediksi(tanggal, tinggi_cm):
    return predict_growth(profil["jenis_kelamin"], tinggi_cm, umur_hari(tanggal))


def nilai_kepala(tanggal, lingkar_cm):
    return lingkar_kepala.assess(profil["jenis_kelamin"], lingkar_cm, umur_hari(tanggal))


@st.dialog("Hapus pengukuran?")
def konfirmasi_hapus(m):
    st.write(f"{format_date(m['tanggal'])}, {format_number(m['tinggi_cm'])} cm. Data ini tidak bisa dikembalikan.")
    if st.button("Ya, hapus", type="primary", width="stretch"):
        try:
            storage.delete_measurement(m["id"])
        except storage.AnakTidakAda as e:
            toast_later(str(e))
            st.rerun()
        except OSError:
            st.error(GAGAL_SIMPAN)
        else:
            st.rerun()


# ---------------------------------------------------------------- form
st.markdown(f"**{profil['nama']}** · {format_age(lahir, hari_ini)}")

lewat_usia = age_limit_info(profil, "Pengukuran dan prediksi baru dinonaktifkan; riwayat yang ada tetap bisa dilihat.")

# Nomor di kunci formulir bertambah setelah data tersimpan, sehingga kolomnya kosong lagi. Jika ditolak, isiannya tetap ada.
form_ke = st.session_state.setdefault("ukur_form_ke", 0)
kirim = False
if not lewat_usia:
    with st.form(f"form_pengukuran_{form_ke}"):
        tanggal = st.date_input("Tanggal pengukuran", value=hari_ini, min_value=lahir,
                                max_value=hari_ini, format="DD/MM/YYYY", key=f"ukur_tanggal_{form_ke}")
        tinggi = st.number_input(
            "Tinggi/panjang badan (cm)", value=None, min_value=0.0, max_value=250.0, step=0.1, format="%.1f",
            help="Di bawah 2 tahun diukur berbaring (panjang badan). Mulai 2 tahun diukur berdiri (tinggi badan).",
            key=f"ukur_tinggi_{form_ke}",
        )
        berat = st.number_input("Berat badan (kg, opsional)", value=None, min_value=0.5, max_value=60.0,
                                step=0.1, format="%.1f", help=BERAT_DICATAT, key=f"ukur_berat_{form_ke}")
        kepala = st.number_input(
            "Lingkar kepala (cm)" if lingkar_kepala.WAJIB_LINGKAR_KEPALA else "Lingkar kepala (cm, opsional)",
            value=None, min_value=0.0, max_value=100.0, step=0.1, format="%.1f", key=f"ukur_kepala_{form_ke}",
        )
        st.caption(CARA_UKUR_KEPALA)
        kirim = st.form_submit_button("Simpan dan lihat hasil", type="primary", width="stretch")

if kirim:
    if tanggal is None or tinggi is None:
        st.warning("Mohon isi tanggal pengukuran dan tinggi/panjang badan anak.")
    elif kepala is None and lingkar_kepala.WAJIB_LINGKAR_KEPALA:
        st.warning("Lingkar kepala belum diisi. Ukur dulu, ya, karena perlu dipantau bersama tinggi dan berat badan.")
    elif any(m["tanggal"] == tanggal for m in storage.get_measurements()):
        st.warning(
            f"Sudah ada pengukuran untuk {format_date(tanggal)}. "
            "Jika ingin memperbaikinya, hapus dulu yang lama di riwayat."
        )
    else:
        try:
            prediksi(tanggal, tinggi)
            if kepala is not None:
                nilai_kepala(tanggal, kepala)
        except ValueError as e:  # bukan InputError: kelasnya bisa berbeda setelah Streamlit memuat ulang modul
            st.warning(f"{e} Pengukuran ini belum disimpan.")
        else:
            tersimpan = False
            with saving(tunda=True):
                st.session_state["pengukuran_terakhir"] = storage.add_measurement(tanggal, tinggi, berat, kepala)
                tersimpan = True
            if tersimpan:
                st.session_state["ukur_form_ke"] += 1
                st.session_state["ukur_info"] = f"Pengukuran {format_date(tanggal)} sudah tersimpan. Hasilnya ada di bawah."
                st.rerun()
if info := st.session_state.pop("ukur_info", None):
    st.success(info, icon="✅")

riwayat = storage.get_measurements()
if not riwayat:
    if lewat_usia:
        st.stop()  # formulirnya tidak ada, dan info di atas sudah menjelaskan alasannya
    empty_card("Belum ada pengukuran", "Isi formulir di atas untuk melihat hasil pertama.")

# ---------------------------------------------------------------- hasil
for m in riwayat:
    try:
        m["hasil"] = prediksi(m["tanggal"], m["tinggi_cm"])
    except ValueError as e:  # bisa terjadi jika tanggal lahir/jenis kelamin di profil diubah
        m["hasil"], m["masalah"] = None, str(e)
    m["kepala"] = None  # None: tidak diukur, atau tidak bisa dinilai
    if m["lingkar_kepala_cm"] is not None:
        try:
            m["kepala"] = nilai_kepala(m["tanggal"], m["lingkar_kepala_cm"])
        except ValueError as e:
            m["masalah_kepala"] = str(e)

if riwayat and not lewat_usia:
    # Yang baru saja disimpan; jika tidak ada, pengukuran dengan tanggal terbaru
    dipilih = next((m for m in riwayat if m["id"] == st.session_state.get("pengukuran_terakhir")), riwayat[-1])
    hasil = dipilih["hasil"]
    st.header("Hasil")
    if hasil is None:
        st.warning(dipilih["masalah"])
    else:
        arti = first_sentence(hasil["pesan"])
        status_card(
            hasil["status"],
            hasil["status_label"],
            [("Artinya", arti), ("Saran", hasil["pesan"][len(arti):].strip())],
            f"Tinggi menurut umur\n{format_date(dipilih['tanggal'])} · "
            f"{format_age(lahir, dipilih['tanggal'])} · {format_number(dipilih['tinggi_cm'])} cm",
            f"{STANDAR}\n{DISCLAIMER}",
        )
        if st.button("Tanya Wippy tentang hasil ini", icon=":material/chat:", key="tanya_wippy", width="stretch"):
            st.session_state["wippy_tanya_hasil"] = dipilih["id"]
            st.switch_page("pages/wippy.py")
        pendukung = (
            f"Z-Score WHO tinggi badan menurut umur: {format_number(hasil['zscore_who'], 2)}\n"
            f"Keyakinan model: {format_number(hasil['keyakinan_model'] * 100, 0)}%"
        )
        if not hasil["sesuai_who"]:
            pendukung += (
                f"\n\nMenurut rumus WHO, hasilnya: {STATUS_INFO[hasil['status_who']]['label']}. "
                "Karena berbeda dari hasil model, sebaiknya ukur ulang dan tanyakan ke tenaga kesehatan."
            )
        icon_card("📊", "Informasi pendukung", pendukung)

    if dipilih["kepala"]:
        k = dipilih["kepala"]
        status_card(
            "kepala_normal" if k["kategori"] == lingkar_kepala.NORMAL else "kepala_luar",
            k["kategori"].capitalize(),
            [("Artinya", k["arti"]), ("Saran", k["saran"])],
            f"Lingkar kepala menurut umur\n{format_date(dipilih['tanggal'])} · "
            f"{format_age(lahir, dipilih['tanggal'])} · {format_number(dipilih['lingkar_kepala_cm'])} cm",
            f"Z-Score WHO: {format_number(k['z'], 2)}. Dihitung dengan rumus WHO, bukan model machine learning.\n"
            f"{STANDAR}\n{DISCLAIMER}",
        )
    elif "masalah_kepala" in dipilih:
        st.warning(dipilih["masalah_kepala"])

# ---------------------------------------------------------------- grafik
st.header("Grafik pertumbuhan")
titik = pd.DataFrame(
    [
        {
            "umur": umur_hari(m["tanggal"]) / DAYS_PER_MONTH,
            "tinggi": m["tinggi_cm"],
            "tanggal_teks": format_date(m["tanggal"]),
            "umur_teks": format_age(lahir, m["tanggal"]),
            "tinggi_teks": f"{format_number(m['tinggi_cm'])} cm",
            "z_teks": format_number(m["hasil"]["zscore_who"], 2) if m["hasil"] else "–",
        }
        for m in riwayat
    ],
    columns=["umur", "tinggi", "tanggal_teks", "umur_teks", "tinggi_teks", "z_teks"],
)
with st.container(key="kartu_grafik"):
    rentang = st.radio(
        "Rentang umur", [24, 60], format_func=lambda b: f"0–{b} bulan", horizontal=True,
        index=0 if umur_hari(hari_ini) / DAYS_PER_MONTH < 24 else 1, label_visibility="collapsed",
    )
    st.caption("Tinggi/panjang badan (cm)")
    st.altair_chart(
        growth_chart(get_growth_predictor().lms_tables, profil["jenis_kelamin"], titik, rentang),
        width="stretch", theme=None,
    )
    st.caption("Titik hijau tua: pengukuran anak. Garis: Z-Score standar WHO. Area berwarna: di bawah −2.")

st.header("Grafik lingkar kepala")
titik_kepala = pd.DataFrame(
    [
        {
            "umur": umur_hari(m["tanggal"]) / DAYS_PER_MONTH,
            "tinggi": m["lingkar_kepala_cm"],
            "tanggal_teks": format_date(m["tanggal"]),
            "umur_teks": format_age(lahir, m["tanggal"]),
            "tinggi_teks": f"{format_number(m['lingkar_kepala_cm'])} cm",
            "z_teks": format_number(m["kepala"]["z"], 2) if m["kepala"] else "–",
        }
        for m in riwayat if m["lingkar_kepala_cm"] is not None
    ],
    columns=titik.columns,
)
with st.container(key="kartu_grafik_kepala"):
    st.caption(f"Lingkar kepala (cm), umur 0–{rentang} bulan")
    st.altair_chart(
        head_chart(lingkar_kepala.load_table()[profil["jenis_kelamin"]], titik_kepala, rentang),
        width="stretch", theme=None,
    )
    st.caption("Titik hijau tua: pengukuran anak. Garis: median dan batas −2 serta +2 standar WHO. Area berwarna: di bawah −2.")

# ---------------------------------------------------------------- riwayat
if riwayat:
    st.header("Riwayat pengukuran")
    with st.container(key="riwayat", gap=None):
        history_header()
        for m in reversed(riwayat):
            if history_row(m["id"], [
                format_date(m["tanggal"]),
                format_number(m["tinggi_cm"]),
                format_number(m["berat_kg"]) if m["berat_kg"] is not None else "–",
                "–" if m["lingkar_kepala_cm"] is None else format_number(m["lingkar_kepala_cm"])
                + (f"\n{m['kepala']['kategori'].replace(' rentang normal', '').replace('dalam', 'normal')}" if m["kepala"] else ""),
                m["hasil"]["status_label"].split(" (")[0] if m["hasil"] else "–",
            ]):
                konfirmasi_hapus(m)
    st.caption(BERAT_DICATAT)
