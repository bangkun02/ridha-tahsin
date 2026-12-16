"""Groq: transkripsi Whisper large-v3 + analisis makhraj dengan LLM (Llama / GPT-OSS)."""
from __future__ import annotations

import json

from utils.ai_feedback import SYSTEM_PROMPT, Feedback

DEFAULT_ASR_MODEL = "whisper-large-v3"
# llama-3.3-70b-versatile dihentikan Groq pada 16 Agustus 2026; penggantinya gpt-oss-120b.
DEFAULT_LLM_MODEL = "openai/gpt-oss-120b"
# Dicoba berurutan bila model pilihan sudah dihentikan / tidak tersedia untuk API key ini.
FALLBACK_LLM_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.6-27b", "llama-3.1-8b-instant"]
_BUKAN_CHAT = ("whisper", "guard", "tts", "playai", "orpheus", "prompt-guard", "distil")

_JSON_SPEC = """Kembalikan HANYA JSON valid dengan struktur persis:
{"audio_valid": bool, "transkripsi": str, "skor": int 0-100, "ringkasan": str,
 "kesalahan": [{"kata": str, "huruf": str (satu huruf Arab), "jenis": "makhraj|sifat|harakat|mad|tajwid|kata",
                "deskripsi": str, "makhraj_benar": str, "saran": str}],
 "poin_baik": [str], "saran_latihan": [str]}"""

TEXT_NOTE = """PENTING: Anda TIDAK mendengar audio. Anda hanya menerima teks ayat, transkripsi Whisper,
dan daftar huruf yang tertukar hasil perbandingan otomatis. Nilai berdasarkan data itu saja:
jelaskan setiap huruf yang tertukar (makhraj yang benar, kenapa tertukar, cara latihan).
Jangan mengarang kesalahan sifat/mad yang tidak tampak dari data. Isi "transkripsi" dengan teks Whisper."""


def _client(api_key: str):
    from groq import Groq

    return Groq(api_key=api_key, timeout=90)


def transcribe(audio: bytes, filename: str, api_key: str, model: str = DEFAULT_ASR_MODEL) -> str:
    resp = _client(api_key).audio.transcriptions.create(
        file=(filename, audio),
        model=model,
        language="ar",
        temperature=0.0,
        response_format="json",
    )
    return (getattr(resp, "text", "") or "").strip()


def _model_hilang(err: Exception) -> bool:
    """True bila galat Groq berarti model tidak ada / sudah dihentikan (bukan masalah lain)."""
    teks = str(err).lower()
    return any(k in teks for k in ("model_not_found", "model_decommissioned", "does not exist",
                                   "decommissioned", "has been deprecated"))


def _model_tersedia(client) -> list[str]:
    try:
        ids = [m.id for m in client.models.list().data if getattr(m, "active", True) is not False]
    except Exception:
        return []
    return [i for i in ids if not any(b in i.lower() for b in _BUKAN_CHAT)]


def analyze(prompt: str, api_key: str, model: str = DEFAULT_LLM_MODEL) -> tuple[Feedback, str]:
    """Analisis makhraj dengan LLM Groq. Return (feedback, model yang benar-benar dipakai).

    Bila model pilihan sudah dihentikan Groq, otomatis mencoba model cadangan, lalu model chat
    apa pun yang masih aktif untuk API key ini.
    """
    client = _client(api_key)
    messages = [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n{TEXT_NOTE}\n\n{_JSON_SPEC}"},
        {"role": "user", "content": prompt},
    ]
    kandidat = [model] + [m for m in FALLBACK_LLM_MODELS if m != model]
    dicoba: list[str] = []
    galat: Exception | None = None
    resp = None
    while kandidat:
        m = kandidat.pop(0)
        dicoba.append(m)
        try:
            resp = client.chat.completions.create(
                model=m, messages=messages, response_format={"type": "json_object"}, temperature=0.2)
            model = m
            break
        except Exception as e:
            if not _model_hilang(e):
                raise
            galat = e
            if not kandidat:  # cadangan habis: ambil model chat yang masih aktif di akun ini
                kandidat = [i for i in _model_tersedia(client) if i not in dicoba][:3]
    if resp is None:
        raise RuntimeError(f"Tidak ada model Groq yang tersedia (dicoba: {', '.join(dicoba)}). {galat}")
    data = json.loads(resp.choices[0].message.content)
    data.setdefault("audio_valid", True)
    data.setdefault("transkripsi", "")
    data.setdefault("kesalahan", [])
    data.setdefault("poin_baik", [])
    data.setdefault("saran_latihan", [])
    data.setdefault("ringkasan", "")
    try:
        data["skor"] = max(0, min(100, int(float(data.get("skor", 0)))))
    except (TypeError, ValueError):
        data["skor"] = 0
    keys = ("kata", "huruf", "jenis", "deskripsi", "makhraj_benar", "saran")
    data["kesalahan"] = [{k: str(item.get(k, "") or "") for k in keys}
                         for item in data["kesalahan"] if isinstance(item, dict)]
    data["poin_baik"] = [str(x) for x in data["poin_baik"]]
    data["saran_latihan"] = [str(x) for x in data["saran_latihan"]]
    return Feedback.model_validate(data), model
