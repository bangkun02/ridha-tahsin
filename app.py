"""Tahsin AI — Koreksi Makharijul Huruf bacaan Al-Qur'an.

Titik masuk Streamlit: halaman pembuka (beranda) lalu halaman latihan.
"""
from __future__ import annotations

import ast
import hashlib
import importlib
import sys
import threading
from pathlib import Path

import streamlit as st

AKAR = Path(__file__).parent
HALAMAN = AKAR / "halaman"
PAKET = ("utils", "data")


@st.cache_resource
def _kunci_muat_ulang() -> threading.Lock:
    return threading.Lock()


def _sidik(path: str) -> str:
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()


def _bergantung(path: str) -> set[str]:
    """Nama modul utils/data yang di-import oleh file ini."""
    hasil = set()
    for node in ast.walk(ast.parse(Path(path).read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in PAKET:
            if node.module in PAKET:  # from utils import tampilan
                hasil.update(f"{node.module}.{a.name}" for a in node.names)
            else:
                hasil.add(node.module)
        elif isinstance(node, ast.Import):
            hasil.update(a.name for a in node.names if a.name.split(".")[0] in PAKET)
    return hasil


def muat_ulang_modul_berubah():
    """Muat ulang modul utils/ dan data/ yang isinya berubah sejak di-import.

    Setelah pembaruan dari GitHub, Streamlit Cloud menjalankan ulang halaman dengan kode baru,
    tetapi modul yang sudah di-import tetap versi lama di memori, sehingga halaman baru bisa
    memanggil fungsi yang belum ada (AttributeError). app.py selalu dibaca ulang, jadi
    pemeriksaan di sini memperbaikinya tanpa perlu Reboot app.
    """
    modul = {n: m for n, m in list(sys.modules.items())
             if n.split(".")[0] in PAKET and "." in n and getattr(m, "__file__", None)
             and Path(m.__file__).resolve().is_relative_to(AKAR.resolve())}
    try:
        sidik = {n: _sidik(m.__file__) for n, m in modul.items()}
    except OSError:
        return
    # Modul tanpa tanda bisa jadi dimuat oleh versi app.py sebelumnya: muat ulang sekali.
    if all(getattr(m, "__sidik_sumber__", None) == sidik[n] for n, m in modul.items()):
        return
    with _kunci_muat_ulang():
        # Semua dimuat ulang, dependensi lebih dulu, agar `from x import y` ikut memakai versi baru.
        sisa = {n: _bergantung(m.__file__) & set(modul) for n, m in modul.items()}
        urutan = []
        while sisa:
            siap = sorted(n for n, d in sisa.items() if not d - set(urutan)) or sorted(sisa)[:1]
            for n in siap:
                urutan.append(n)
                del sisa[n]
        for n in urutan:
            try:
                importlib.reload(modul[n])
            except Exception:  # biarkan halaman menampilkan galat aslinya bila ada
                pass
            modul[n].__sidik_sumber__ = sidik[n]


muat_ulang_modul_berubah()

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
