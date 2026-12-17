"""Tahsin AI — Koreksi Makharijul Huruf bacaan Al-Qur'an.

Titik masuk Streamlit: halaman pembuka (beranda) lalu halaman latihan.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

HALAMAN = Path(__file__).parent / "halaman"

st.set_page_config(page_icon="📖", layout="wide")

# Streamlit menghapus nilai widget yang tidak tampil di halaman yang sedang dibuka.
# Tulis ulang setiap kali agar pilihan surah, ayat, dan kunci API tetap ada setelah
# pengguna kembali ke beranda lalu masuk lagi ke halaman latihan.
for _k in ("surah", "dari", "sampai", "qari", "provider", "groq_key", "gemini_key", "hf_token",
           "tampil_terjemahan", "catatan_pembimbing"):
    if _k in st.session_state:
        st.session_state[_k] = st.session_state[_k]

halaman = st.navigation([
    st.Page(HALAMAN / "beranda.py", title="Fashohah AI — Tahsin Al-Qur'an", default=True),
    st.Page(HALAMAN / "latihan.py", title="Tahsin AI — Koreksi Makhraj", url_path="latihan"),
], position="hidden")
halaman.run()
