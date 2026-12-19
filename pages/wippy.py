"""Halaman Wippy: tanya jawab seputar tumbuh kembang.

Urutan menjawab: tanda bahaya (core/darurat.py) -> deteksi darurat bawaan chatbot -> lapisan konteks aplikasi (core/wippy_context.py) -> chatbot FAQ v3.
Percakapan hanya ada di st.session_state dan tidak pernah ditulis ke file.
"""

from datetime import date

import streamlit as st

from chatbot.chatbot import SUGGEST_INTRO, SUGGEST_OUTRO, detect_emergency
from core import darurat, storage, wippy_context
from core.models import get_chatbot
from core.ui import (
    age_limit_info, age_parts, avatar, chat_details, chat_text, emergency_card, format_age, page_header, usable_profile,
)

REKOMENDASI = [
    "Bagaimana cara memantau pertumbuhan anak?",
    "Apa saja milestone anak sesuai usianya?",
    "Mengapa imunisasi penting?",
    "Apa arti hasil pertumbuhan anakku?",
    "Kapan jadwal imunisasi berikutnya?",
]
PESAN, ANTREAN = "wippy_pesan", "wippy_antrean"
TANYA_HASIL = "wippy_tanya_hasil"  # id pengukuran, diisi tombol "Tanya Wippy tentang hasil ini"

pesan = st.session_state.setdefault(PESAN, [])
profil = usable_profile()


def kirim(teks, faq_id=None):
    """Catat pesan orang tua; jawabannya disusun saat halaman digambar ulang."""
    pesan.append({"jenis": "ortu", "teks": teks})
    st.session_state[ANTREAN] = (teks, faq_id)


def mulai_baru():
    st.session_state[PESAN] = []
    st.session_state.pop(ANTREAN, None)


def jelaskan_hasil(id_pengukuran):
    """Pertanyaan dari kartu hasil: yang dijelaskan adalah pengukuran di kartu itu, bukan selalu yang terbaru."""
    pengukuran = [m for m in storage.get_measurements() if m["id"] == id_pengukuran]
    if profil and pengukuran:
        pesan.append({"jenis": "ortu", "teks": "Apa arti hasil pertumbuhan anakku?"})
        pesan.append(wippy_context.answer_intent(wippy_context.PERTUMBUHAN, profil, pengukuran, {}))


def susun_jawaban(teks, faq_id):
    if faq_id is None:
        umur = age_parts(profil["tanggal_lahir"], date.today())[0] if profil else None
        bahaya = darurat.answer(teks, umur)
        if bahaya:
            return bahaya
    bot = get_chatbot()
    if faq_id is not None:  # orang tua memilih salah satu saran
        return {**bot.answer_by_id(faq_id), "jenis": "faq"}
    if not detect_emergency(teks):
        # Tawaran hanya berlaku untuk balasan tepat setelahnya (pesan terakhir adalah pesan orang tua ini)
        tawaran = pesan[-2].get("tawaran") if len(pesan) > 1 else None
        konteks = wippy_context.answer(
            teks, profil, storage.get_measurements(), storage.get_immunizations(), tawaran,
            checklist=storage.get_milestone_checklist(),
        )
        if konteks:
            return konteks
    r = bot.ask(teks)  # ask() menjalankan deteksi darurat bawaannya lebih dulu
    if r["type"] == "darurat":
        return {"jenis": "darurat", "teks": darurat.ANJURAN,
                "tanda": [t[0].upper() + t[1:] for t in r["emergency_triggers"]], "sumber": []}
    return {**r, "jenis": r["type"]}


def tombol_saran(i, saran):
    for s in saran:
        st.button(s["pertanyaan"], key=f"saran_{i}_{s['faq_id']}", width="stretch",
                  on_click=kirim, args=(s["pertanyaan"], s["faq_id"]))


def tampilkan(i, p):
    if p["jenis"] == "darurat":
        emergency_card(p["teks"], p["tanda"], p["sumber"])
        return
    if p["jenis"] == "ortu":
        with st.container(key=f"balon_ortu_{i}"), st.chat_message("user", avatar=":material/person:"):
            chat_text(p["teks"])
        return
    wajah = {"saran": "wajah_bingung", "cadangan": "wajah_sedih"}.get(p["jenis"], p.get("wajah", "wajah_senyum"))
    with st.container(key=f"balon_wippy_{i}"), st.chat_message("assistant", avatar=avatar(wajah)):
        if p["jenis"] == "konteks":
            chat_text(p["teks"])
            chat_details(p["daftar"], p["catatan"], p["sumber"], p["ajakan"])
            tombol_saran(i, p["saran"])
            for halaman, label in p["tautan"]:
                st.page_link(halaman, label=label, icon=":material/arrow_forward:")
        elif p["jenis"] == "saran":
            chat_text(SUGGEST_INTRO)
            tombol_saran(i, p["suggestions"])
            chat_details(catatan=SUGGEST_OUTRO)
        else:  # faq, cadangan, kosong
            chat_text(p["answer"])
            if p["source"]:
                chat_details(sumber=[(p["source"], "")])
            if p["jenis"] == "cadangan":
                halaman, label = wippy_context.KE_INFO
                st.page_link(halaman, label=label, icon=":material/menu_book:")


page_header("Wippy", "Teman bertanya seputar tumbuh kembang anak.", "wajah_senyum")
if profil:
    age_limit_info(profil, "Jawaban Wippy mungkin kurang sesuai untuk umurnya.")
if TANYA_HASIL in st.session_state:
    jelaskan_hasil(st.session_state.pop(TANYA_HASIL))

with st.container(key="percakapan"):
    with st.container(key="balon_wippy_sapaan"), st.chat_message("assistant", avatar=avatar("wajah_senyum")):
        sapaan = "Hai, Parents! Aku Wippy 🌱 Ada yang ingin ditanyakan tentang tumbuh kembang si kecil hari ini?"
        if profil:
            sapaan += f"\n\n{profil['nama']} sekarang berumur {format_age(profil['tanggal_lahir'], date.today())}."
        chat_text(sapaan)

    if not pesan:
        with st.container(key="chip_wippy", gap="small"):
            for i, tanya in enumerate(REKOMENDASI):
                st.button(tanya, key=f"rekomendasi_{i}", on_click=kirim, args=(tanya,))

    for i, p in enumerate(pesan):
        tampilkan(i, p)

    if ANTREAN in st.session_state:
        teks, faq_id = st.session_state.pop(ANTREAN)
        with st.spinner("Wippy sedang mencari jawaban…"):
            jawaban = susun_jawaban(teks, faq_id)
        pesan.append(jawaban)
        tampilkan(len(pesan) - 1, jawaban)

if pesan:
    st.button("Percakapan baru", icon=":material/add_comment:", on_click=mulai_baru)
st.caption("Wippy bukan dokter. Jawabannya bersifat edukasi, bukan diagnosis.")

tulisan = st.chat_input("Tulis pertanyaan Parents di sini…", max_chars=500)
if tulisan and tulisan.strip():
    kirim(tulisan.strip())
    st.rerun()
