"""Ambil daftar surah, teks ayat (Utsmani), terjemahan Indonesia, transliterasi & audio qari."""
from __future__ import annotations

import requests
import streamlit as st

from utils.text_utils import strip_basmala

BASE_URL = "https://api.alquran.cloud/v1"
AUDIO_URL = "https://cdn.islamic.network/quran/audio/128/{qari}/{number}.mp3"

QARI = {
    "Mishary Rashid Alafasy": "ar.alafasy",
    "Mahmoud Khalil Al-Husary": "ar.husary",
    "Al-Husary (Muallim / pelan)": "ar.husarymujawwad",
    "Abdul Basit (Murattal)": "ar.abdulbasitmurattal",
    "Muhammad Siddiq Al-Minshawi": "ar.minshawi",
}

EDITIONS = "quran-uthmani,id.indonesian,en.transliteration"


@st.cache_data(ttl=60 * 60 * 24, show_spinner=False)
def get_surah_list() -> list[dict]:
    r = requests.get(f"{BASE_URL}/surah", timeout=20)
    r.raise_for_status()
    return r.json()["data"]


@st.cache_data(ttl=60 * 60 * 24, show_spinner=False)
def get_surah(number: int) -> list[dict]:
    """Return list ayat: {nomor, nomor_global, arab, terjemahan, latin}."""
    r = requests.get(f"{BASE_URL}/surah/{number}/editions/{EDITIONS}", timeout=30)
    r.raise_for_status()
    editions = {e["edition"]["identifier"]: e["ayahs"] for e in r.json()["data"]}
    arab = editions["quran-uthmani"]
    terj = editions.get("id.indonesian", [])
    latin = editions.get("en.transliteration", [])

    ayat = []
    for i, a in enumerate(arab):
        text = a["text"]
        if a["numberInSurah"] == 1 and number not in (1, 9):
            text = strip_basmala(text)
        ayat.append({
            "nomor": a["numberInSurah"],
            "nomor_global": a["number"],
            "arab": text,
            "terjemahan": terj[i]["text"] if i < len(terj) else "",
            "latin": latin[i]["text"] if i < len(latin) else "",
        })
    return ayat


def audio_url(nomor_global: int, qari: str = "ar.alafasy") -> str:
    return AUDIO_URL.format(qari=qari, number=nomor_global)
