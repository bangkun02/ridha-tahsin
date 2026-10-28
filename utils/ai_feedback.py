"""Analisis makharijul huruf & tajwid dengan Google Gemini (audio + teks ayat)."""
from __future__ import annotations

import json

from pydantic import BaseModel, Field

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


class Kesalahan(BaseModel):
    kata: str = Field(description="Kata dalam ayat (tulisan Arab) tempat kesalahan terjadi")
    huruf: str = Field(description="Satu huruf hijaiyah yang bermasalah, tulisan Arab, mis. 'ح'")
    jenis: str = Field(description="Salah satu: makhraj, sifat, harakat, mad, tajwid, kata")
    deskripsi: str = Field(description="Apa yang terdengar salah, bahasa Indonesia")
    makhraj_benar: str = Field(description="Cara/letak makhraj yang benar untuk huruf itu")
    saran: str = Field(description="Latihan singkat dan praktis untuk memperbaikinya")


class Feedback(BaseModel):
    audio_valid: bool = Field(description="False jika audio kosong, bising, atau bukan bacaan ayat ini")
    transkripsi: str = Field(description="Apa yang benar-benar terdengar, tulisan Arab berharakat")
    skor: int = Field(description="Skor kefasihan makhraj 0-100")
    ringkasan: str = Field(description="Ringkasan penilaian 2-3 kalimat, bahasa Indonesia, ramah")
    kesalahan: list[Kesalahan]
    poin_baik: list[str]
    saran_latihan: list[str]


SYSTEM_PROMPT = """Anda adalah ustadz/ustadzah ahli tahsin dan tajwid Al-Qur'an (riwayat Hafs 'an 'Ashim)
yang membimbing pelajar Indonesia. Tugas Anda: DENGARKAN rekaman audio dengan teliti lalu nilai
ketepatan MAKHARIJUL HURUF (tempat keluar huruf), sifatul huruf, harakat, panjang mad, dan hukum tajwid.

Perhatikan terutama kesalahan khas penutur Indonesia:
ح↔ه, ع↔ء, خ↔ك, ق↔ك, ث↔س, ذ↔ز/د, ظ↔ز, ض↔د/ل, ص↔س, ط↔ت, ش↔س, غ↔ك/ر, ف↔p,
huruf tebal (isti'la) dibaca tipis, qalqalah tidak memantul, ghunnah kurang, mad terlalu pendek/panjang.

Aturan:
- Jujur dan spesifik. Jangan mengarang kesalahan yang tidak terdengar; jangan pula memuji berlebihan.
- Jika audio hening, terlalu bising, atau bukan bacaan ayat yang diminta, set audio_valid=false,
  skor=0, dan jelaskan di ringkasan.
- Gunakan bahasa Indonesia yang sopan dan menyemangati.
- Maksimal 8 kesalahan paling penting, urutkan dari yang paling berpengaruh pada makna."""


def build_prompt(surah_name: str, ayat_no: int, ayat_text: str, latin: str,
                 whisper_text: str | None, diff_summary: str | None) -> str:
    parts = [
        f"Ayat yang seharusnya dibaca: QS {surah_name} ayat {ayat_no}",
        f"Teks Arab: {ayat_text}",
    ]
    if latin:
        parts.append(f"Transliterasi: {latin}")
    if whisper_text:
        parts.append(
            "Petunjuk tambahan — hasil transkripsi otomatis model Whisper Quran "
            f"(bisa keliru, gunakan hanya sebagai bantuan): {whisper_text}"
        )
    if diff_summary:
        parts.append(f"Perbandingan kata otomatis: {diff_summary}")
    parts.append("Nilai rekaman audio terlampir dan kembalikan JSON sesuai skema.")
    return "\n".join(parts)


def analyze(audio: bytes, mime_type: str, prompt: str, api_key: str,
            model: str = DEFAULT_GEMINI_MODEL) -> Feedback:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(
        model=model,
        contents=[types.Part.from_bytes(data=audio, mime_type=mime_type), prompt],
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=Feedback,
            temperature=0.2,
        ),
    )
    if getattr(resp, "parsed", None) is not None:
        parsed = resp.parsed
        return parsed if isinstance(parsed, Feedback) else Feedback.model_validate(parsed)
    text = (resp.text or "").strip().removeprefix("```json").removesuffix("```")
    return Feedback.model_validate(json.loads(text))
