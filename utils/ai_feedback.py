"""Analisis makharijul huruf & tajwid dengan Google Gemini (audio + teks ayat)."""
from __future__ import annotations

import json
import re

from pydantic import BaseModel, Field

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash"
# dicoba berurutan bila model pilihan sudah dihentikan / tidak tersedia untuk API key ini
FALLBACK_GEMINI_MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-flash-latest",
                          "gemini-flash-lite-latest"]
# model yang tidak cocok untuk menilai audio + keluaran JSON
_BUKAN_ANALISIS = ("tts", "image", "live", "embedding", "native-audio", "robotics", "computer-use", "veo")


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


def _model_hilang(err: Exception) -> bool:
    """True bila galat berarti model ini tidak bisa dipakai (dihentikan, tidak ada, atau kuotanya 0)."""
    kode = getattr(err, "code", None)
    teks = str(err).lower()
    if kode == 404 or "not_found" in teks or "no longer available" in teks or "is not found" in teks:
        return True
    # kuota gratis model tertentu bisa 0 / habis: model lain punya kuota sendiri
    return kode == 429 or "resource_exhausted" in teks


def _model_saran(err: Exception) -> list[str]:
    """Ambil model pengganti yang disarankan pesan galat Google, mis. 'use models/gemini-3.5-flash-lite'."""
    teks = str(err)
    i = teks.lower().find("use ")
    return re.findall(r"models/(gemini[\w.\-]*\w)", teks[i:]) if i >= 0 else []


def _model_tersedia(client) -> list[str]:
    """Model Gemini yang masih bisa generateContent untuk API key ini (stabil lebih dulu)."""
    try:
        nama = [(m.name or "").removeprefix("models/") for m in client.models.list()
                if "generateContent" in (getattr(m, "supported_actions", None) or ["generateContent"])]
    except Exception:
        return []
    nama = [n for n in nama if n.startswith("gemini") and not any(b in n for b in _BUKAN_ANALISIS)]
    return sorted(nama, key=lambda n: ("flash" not in n, "preview" in n or "exp" in n))


def analyze(audio: bytes, mime_type: str, prompt: str, api_key: str,
            model: str = DEFAULT_GEMINI_MODEL) -> tuple[Feedback, str]:
    """Nilai rekaman dengan Gemini. Return (feedback, model yang benar-benar dipakai).

    Bila model pilihan sudah dihentikan Google atau kuotanya habis, otomatis mencoba model yang
    disarankan pesan galat, lalu model cadangan, lalu model Gemini apa pun yang masih tersedia.
    """
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    contents = [types.Part.from_bytes(data=audio, mime_type=mime_type), prompt]
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=Feedback,
        temperature=0.2,
    )
    kandidat = [model] + [m for m in FALLBACK_GEMINI_MODELS if m != model]
    dicoba: list[str] = []
    galat: Exception | None = None
    resp = None
    sudah_daftar = False
    while kandidat:
        m = kandidat.pop(0)
        if m in dicoba:
            continue
        dicoba.append(m)
        try:
            resp = client.models.generate_content(model=m, contents=contents, config=config)
            model = m
            break
        except Exception as e:
            if not _model_hilang(e):
                raise
            galat = e
            kandidat = [x for x in _model_saran(e) if x not in dicoba] + kandidat
            if not kandidat and not sudah_daftar:  # cadangan habis: ambil yang masih ada di akun ini
                sudah_daftar = True
                kandidat = [x for x in _model_tersedia(client) if x not in dicoba][:3]
    if resp is None:
        raise RuntimeError(f"Tidak ada model Gemini yang bisa dipakai (dicoba: {', '.join(dicoba)}). {galat}")
    if getattr(resp, "parsed", None) is not None:
        parsed = resp.parsed
        fb = parsed if isinstance(parsed, Feedback) else Feedback.model_validate(parsed)
        return fb, model
    text = (resp.text or "").strip().removeprefix("```json").removesuffix("```")
    return Feedback.model_validate(json.loads(text)), model
