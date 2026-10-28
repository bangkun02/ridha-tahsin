"""Groq: transkripsi Whisper large-v3 + analisis makhraj dengan LLM (Llama / GPT-OSS)."""
from __future__ import annotations

import json

from utils.ai_feedback import SYSTEM_PROMPT, Feedback

DEFAULT_ASR_MODEL = "whisper-large-v3"
DEFAULT_LLM_MODEL = "llama-3.3-70b-versatile"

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


def analyze(prompt: str, api_key: str, model: str = DEFAULT_LLM_MODEL) -> Feedback:
    resp = _client(api_key).chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n{TEXT_NOTE}\n\n{_JSON_SPEC}"},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
    )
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
    return Feedback.model_validate(data)
