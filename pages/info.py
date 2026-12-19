"""Parenting Knowledge Hub: bacaan dari knowledge_base.csv dan risk_awareness.csv, bergaya portal berita."""

from datetime import date

import streamlit as st

from core.konten import article_categories, daily_pick, filter_articles, load_articles
from core.ui import age_limit_info, age_parts, article_card, page_header, usable_profile

page_header("Parenting Knowledge Hub", "Bacaan singkat dengan sumber yang bisa dicek.", "tippy_membaca")

artikel = load_articles()
profil = usable_profile()

cari = st.text_input("Cari bacaan", placeholder="Misalnya: MPASI, demam, stunting", key="cari_hub")
kategori = st.pills("Kategori", article_categories(artikel), key="kategori_hub", help="Ketuk lagi untuk melihat semua.",
                    width="stretch", wrap=False)
umur = None
if profil and not age_limit_info(profil, "Semua bacaan tetap bisa dibuka."):
    umur_bulan = age_parts(profil["tanggal_lahir"], date.today())[0]
    if st.toggle(f"Sesuai umur {profil['nama']} ({umur_bulan} bulan)", key="umur_hub"):
        umur = umur_bulan

hasil = filter_articles(artikel, kategori, cari, umur)
st.caption(f"{len(hasil)} dari {len(artikel)} bacaan")
if hasil:
    # Artikel unggulan berganti tiap hari; saat mencari atau memilih kategori, hasil pertama yang ditonjolkan
    unggulan = hasil[0]
    if not cari.strip() and not kategori:
        unggulan = daily_pick([a for a in hasil if not a["penting"]], date.today()) or unggulan
    article_card(unggulan, "unggulan")
    for a in hasil:
        if a is not unggulan:
            article_card(a)
else:
    st.info("Belum ada bacaan yang cocok. Coba kata lain, atau matikan saringannya.")

st.caption("Bacaan ini bersifat edukasi, bukan diagnosis. Untuk kondisi si kecil, tanyakan ke tenaga kesehatan.")
