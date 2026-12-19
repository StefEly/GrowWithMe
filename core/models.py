"""Memuat model sekali saja untuk seluruh sesi aplikasi (st.cache_resource)."""

from pathlib import Path

import streamlit as st

from growth_predictor import GrowthPredictor

ROOT = Path(__file__).resolve().parent.parent


@st.cache_resource(show_spinner="Menyiapkan model pertumbuhan…")
def get_growth_predictor():
    return GrowthPredictor(ROOT / "Notebook")


@st.cache_resource(show_spinner=False)  # halaman Wippy sudah menampilkan spinner sendiri
def get_chatbot():
    from chatbot.chatbot import FAQChatbot

    return FAQChatbot.load(ROOT / "chatbot" / "faq_chatbot.joblib")


@st.cache_data(show_spinner=False)
def predict_growth(gender, height_cm, age_days):
    """Hasil GrowthPredictor.predict. Melempar InputError jika input tidak wajar."""
    return get_growth_predictor().predict(gender=gender, height_cm=height_cm, age_days=age_days)
