"""Transkripsi bacaan Al-Qur'an dengan model Whisper khusus Quran (Tarteel AI).

Transkripsi utama aplikasi memakai Groq Whisper (gratis). Modul ini hanya cadangan.

Mode (atur lewat secrets ASR_MODE):
  - "api"   : Hugging Face Inference Providers (butuh HF_TOKEN dan kredit Hugging Face)
  - "local" : jalankan model di server sendiri (butuh transformers + torch, lihat README)
  - "off"   : lewati Whisper, transkripsi dilakukan Gemini
"""
from __future__ import annotations

import io

import streamlit as st

DEFAULT_MODEL = "tarteel-ai/whisper-base-ar-quran"
FALLBACK_MODELS = ["openai/whisper-large-v3-turbo", "openai/whisper-large-v3"]


def _alasan_singkat(err: Exception) -> tuple[str, bool]:
    """Ringkas galat Hugging Face. Return (alasan, berhenti) — berhenti=True bila model lain pasti sama."""
    teks = str(err)
    kecil = teks.lower()
    kode = getattr(getattr(err, "response", None), "status_code", None)
    if kode == 402 or "402" in teks or "payment required" in kecil or "pre-paid credits" in kecil:
        return ("kredit Hugging Face habis / tidak ada (402). Inference Providers kini berbayar; "
                "beli kredit atau langganan PRO di huggingface.co"), True
    if kode in (401, 403) or "401" in teks or "403" in teks or "sufficient permissions" in kecil:
        return ("token ditolak (401/403). Buat token fine-grained dengan izin "
                "\"Make calls to Inference Providers\""), True
    if "not supported by provider" in kecil or kode == 404:
        return "model tidak dilayani Hugging Face", False
    return teks.split("\n")[0][:160], False


def _via_api(audio: bytes, token: str, model: str) -> tuple[str, str]:
    from huggingface_hub import InferenceClient

    client = InferenceClient(provider="hf-inference", api_key=token, timeout=90)
    errors = []
    for m in [model] + [x for x in FALLBACK_MODELS if x != model]:
        try:
            out = client.automatic_speech_recognition(audio, model=m)
            text = getattr(out, "text", None) or (out.get("text") if isinstance(out, dict) else "")
            if text and text.strip():
                return text.strip(), m
            errors.append(f"{m}: hasil kosong")
        except Exception as e:  # model sedang loading / tidak tersedia -> coba berikutnya
            alasan, berhenti = _alasan_singkat(e)
            if berhenti:  # masalah akun/token: model lain pasti ditolak juga
                raise RuntimeError(f"Hugging Face: {alasan}") from None
            errors.append(f"{m}: {alasan}")
    raise RuntimeError("Hugging Face: " + ("; ".join(errors) or "transkripsi kosong"))


@st.cache_resource(show_spinner="Memuat model Whisper Quran (sekali saja)...")
def _local_pipeline(model: str):
    from transformers import pipeline

    return pipeline("automatic-speech-recognition", model=model, device="cpu")


def _via_local(audio: bytes, model: str) -> tuple[str, str]:
    import librosa

    y, _ = librosa.load(io.BytesIO(audio), sr=16000, mono=True)
    out = _local_pipeline(model)({"raw": y, "sampling_rate": 16000},
                                 generate_kwargs={"language": "arabic", "task": "transcribe"})
    return out["text"].strip(), model


def transcribe(audio: bytes, mode: str, token: str | None, model: str = DEFAULT_MODEL):
    """Return (teks, model_dipakai) atau (None, alasan_gagal)."""
    mode = (mode or "api").lower()
    if mode == "off":
        return None, "Whisper dimatikan (ASR_MODE=off)"
    try:
        if mode == "local":
            return _via_local(audio, model)
        if not token:
            return None, "HF_TOKEN belum diisi"
        return _via_api(audio, token, model)
    except Exception as e:
        return None, f"Whisper gagal: {e}"
