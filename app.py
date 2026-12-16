"""Tahsin AI — Koreksi Makharijul Huruf bacaan Al-Qur'an (Groq / Gemini / berbasis aturan)."""
from __future__ import annotations

import html
import os
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

from data.makhraj import HURUF, MAKHRAJ_UMUM, info_huruf
from utils import ai_feedback, asr, groq_ai, laporan_docx, quran_api, rule_feedback
from utils.text_utils import compare_words

st.set_page_config(page_title="Tahsin AI — Koreksi Makhraj", page_icon="📖", layout="wide")


# ---------------------------------------------------------------- konfigurasi
def secret(name: str, default=None):
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass
    return os.environ.get(name, default)


ASR_MODE = secret("ASR_MODE", "api")
ASR_MODEL = secret("HF_ASR_MODEL", asr.DEFAULT_MODEL)
GEMINI_MODEL = secret("GEMINI_MODEL", ai_feedback.DEFAULT_GEMINI_MODEL)
GROQ_ASR_MODEL = secret("GROQ_ASR_MODEL", groq_ai.DEFAULT_ASR_MODEL)
GROQ_MODEL = secret("GROQ_MODEL", groq_ai.DEFAULT_LLM_MODEL)

PROVIDERS = ["Groq", "Gemini", "Tanpa AI (aturan)"]
_default_provider = secret("AI_PROVIDER") or ("Gemini" if secret("GEMINI_API_KEY") and not secret("GROQ_API_KEY")
                                               else "Groq")
_default_idx = next((i for i, p in enumerate(PROVIDERS) if p.lower().startswith(str(_default_provider).lower()[:4])), 0)

WIB = timezone(timedelta(hours=7), "WIB")
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

MIME = {"wav": "audio/wav", "mp3": "audio/mp3", "ogg": "audio/ogg", "flac": "audio/flac",
        "aac": "audio/aac", "webm": "audio/webm"}

STATUS_STYLE = {
    "benar": ("#16a34a", "rgba(22,163,74,.12)", "Benar"),
    "mirip": ("#d97706", "rgba(217,119,6,.14)", "Kurang tepat"),
    "salah": ("#dc2626", "rgba(220,38,38,.13)", "Salah"),
    "terlewat": ("#6b7280", "rgba(107,114,128,.15)", "Terlewat"),
    "tanda": ("inherit", "transparent", ""),
}

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Amiri+Quran&family=Amiri:wght@400;700&display=swap');
.ayat-box{font-family:'Amiri Quran','Amiri',serif;font-size:2.3rem;line-height:2.5;direction:rtl;
  text-align:right;padding:1rem 1.4rem;border-radius:14px;background:rgba(16,185,129,.07);
  border:1px solid rgba(16,185,129,.25)}
.latin{font-style:italic;opacity:.85;margin:.4rem 0}
.terjemah{opacity:.9}
.kata{display:inline-block;padding:0 .35rem;margin:.15rem;border-radius:8px}
.huruf-besar{font-family:'Amiri',serif;font-size:3.2rem;text-align:center;line-height:1.3}
.arab{font-family:'Amiri',serif;font-size:1.5rem;direction:rtl}
.legend span{margin-right:.9rem;font-size:.85rem}
</style>
""", unsafe_allow_html=True)

st.session_state.setdefault("hasil", {})
st.session_state.setdefault("riwayat", [])
st.session_state.setdefault("ayat", 1)


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("📖 Tahsin AI")
    st.caption("Koreksi makharijul huruf dengan AI")

    try:
        surah_list = quran_api.get_surah_list()
    except Exception as e:
        st.error(f"Gagal memuat daftar surah: {e}")
        st.stop()

    surah_map = {s["number"]: s for s in surah_list}
    surah_no = st.selectbox(
        "Surah", list(surah_map),
        format_func=lambda n: f"{n}. {surah_map[n]['englishName']} ({surah_map[n]['name']})",
        key="surah", on_change=lambda: st.session_state.update(ayat=1),
    )
    jumlah_ayat = surah_map[surah_no]["numberOfAyahs"]
    st.session_state.ayat = min(st.session_state.ayat, jumlah_ayat)
    st.number_input(f"Ayat (1–{jumlah_ayat})", 1, jumlah_ayat, key="ayat")

    qari_nama = st.selectbox("Qari contoh", list(quran_api.QARI))
    show_latin = st.toggle("Tampilkan transliterasi", True)
    show_terj = st.toggle("Tampilkan terjemahan", True)

    st.divider()
    st.subheader("🤖 Penyedia AI")
    provider = st.radio("Penyedia AI", PROVIDERS, index=_default_idx, label_visibility="collapsed")
    groq_key = gemini_key = None
    if provider == "Groq":
        groq_key = secret("GROQ_API_KEY") or st.text_input(
            "Groq API Key", type="password", help="Gratis di https://console.groq.com/keys")
        hf_token = secret("HF_TOKEN")  # opsional: cadangan Whisper Quran
        st.markdown(f"{'✅' if groq_key else '⚠️'} Groq Whisper ({GROQ_ASR_MODEL})  \n"
                    f"{'✅' if groq_key else '⚠️'} Groq LLM ({GROQ_MODEL})")
    elif provider == "Gemini":
        gemini_key = secret("GEMINI_API_KEY") or st.text_input(
            "Gemini API Key", type="password", help="Gratis di https://aistudio.google.com/apikey")
        hf_token = secret("HF_TOKEN") or (st.text_input(
            "Hugging Face Token (opsional)", type="password",
            help="Gratis di https://huggingface.co/settings/tokens") if ASR_MODE == "api" else None)
        st.markdown(f"{'✅' if gemini_key else '⚠️'} Gemini ({GEMINI_MODEL})  \n"
                    f"{'✅' if (hf_token or ASR_MODE != 'api') else '➖'} Whisper Quran (mode: {ASR_MODE})")
    else:
        hf_token = secret("HF_TOKEN") or (st.text_input(
            "Hugging Face Token", type="password",
            help="Gratis di https://huggingface.co/settings/tokens") if ASR_MODE == "api" else None)
        st.markdown(f"{'✅' if (hf_token or ASR_MODE != 'api') else '⚠️'} Whisper Quran (mode: {ASR_MODE})")
        st.caption("Koreksi dari perbandingan huruf + data makhraj, tanpa LLM.")

    st.divider()
    with st.expander("🧾 Identitas laporan (Word)"):
        st.caption("Dicetak di laporan Word. Boleh dikosongkan.")
        st.text_input("Nama peserta", key="id_nama")
        st.text_input("Kelas / halaqah", key="id_kelas")
        st.text_input("Pembimbing / ustadz(ah)", key="id_pembimbing")
        st.text_input("Lembaga", key="id_lembaga")
        st.text_input("Tempat (untuk tanda tangan)", key="id_tempat")


# ---------------------------------------------------------------- data ayat
try:
    ayat_list = quran_api.get_surah(surah_no)
except Exception as e:
    st.error(f"Gagal memuat ayat: {e}")
    st.stop()

nomor_ayat = st.session_state.ayat
ayat = ayat_list[nomor_ayat - 1]
surah_nama = surah_map[surah_no]["englishName"]
kunci = f"{surah_no}:{nomor_ayat}"


def geser(delta: int):
    st.session_state.ayat = min(max(1, st.session_state.ayat + delta), jumlah_ayat)


def identitas_laporan() -> dict:
    return {k: (st.session_state.get(f"id_{k}") or "").strip()
            for k in ("nama", "kelas", "pembimbing", "lembaga", "tempat")}


def metode_penilaian(hasil: dict) -> str:
    if provider == "Groq":
        teks = f"Groq {GROQ_ASR_MODEL} + {hasil.get('groq_model') or GROQ_MODEL}"
    elif provider == "Gemini":
        teks = f"Gemini {GEMINI_MODEL} (mendengar audio)"
    else:
        teks = "Berbasis aturan (tanpa LLM)"
    if hasil.get("gemini_error") and hasil.get("feedback"):
        teks += " — cadangan: koreksi berbasis aturan"
    return teks


def render_kata(results) -> str:
    spans = []
    for r in results:
        color, bg, label = STATUS_STYLE[r.status]
        title = f"{label}" + (f" — terdengar: {r.heard}" if r.heard and r.status != "benar" else "")
        deco = "text-decoration:line-through;" if r.status == "terlewat" else ""
        spans.append(f'<span class="kata" title="{html.escape(title)}" '
                     f'style="color:{color};background:{bg};{deco}">{html.escape(r.word)}</span>')
    return f'<div class="ayat-box">{" ".join(spans)}</div>'


# ---------------------------------------------------------------- tabs
tab_latihan, tab_panduan, tab_riwayat = st.tabs(["🎙️ Latihan Membaca", "📚 Panduan Makhraj", "📊 Riwayat"])

with tab_latihan:
    st.subheader(f"QS {surah_nama} ({surah_map[surah_no]['name']}) : {nomor_ayat}")
    st.markdown(f'<div class="ayat-box">{html.escape(ayat["arab"])}</div>', unsafe_allow_html=True)
    if show_latin and ayat["latin"]:
        st.markdown(f'<div class="latin">{html.escape(ayat["latin"])}</div>', unsafe_allow_html=True)
    if show_terj and ayat["terjemahan"]:
        st.markdown(f'<div class="terjemah">“{html.escape(ayat["terjemahan"])}”</div>', unsafe_allow_html=True)

    c1, c2, c3 = st.columns([1, 3, 1])
    c1.button("⬅️ Sebelumnya", on_click=geser, args=(-1,), disabled=nomor_ayat <= 1, width="stretch")
    with c2:
        st.caption(f"🔊 Dengarkan contoh — {qari_nama}")
        st.audio(quran_api.audio_url(ayat["nomor_global"], quran_api.QARI[qari_nama]))
    c3.button("Berikutnya ➡️", on_click=geser, args=(1,), disabled=nomor_ayat >= jumlah_ayat,
              width="stretch")

    st.divider()
    st.markdown("#### 🎙️ Rekam bacaan Anda")
    st.caption("Baca ayat di atas dengan tartil di tempat yang tenang, lalu tekan **Koreksi Bacaan**.")
    rekaman = st.audio_input("Tekan mikrofon untuk mulai/berhenti merekam", key=f"rec_{kunci}")
    with st.expander("…atau unggah file audio (wav, mp3, ogg, flac, aac)"):
        unggahan = st.file_uploader("File audio", type=list(MIME), key=f"up_{kunci}",
                                    label_visibility="collapsed")

    sumber = rekaman or unggahan
    if st.button("🔍 Koreksi Bacaan", type="primary", disabled=sumber is None, width="stretch"):
        audio_bytes = sumber.getvalue()
        ext = (sumber.name.rsplit(".", 1)[-1] if "." in sumber.name else "wav").lower()
        mime = MIME.get(ext, sumber.type or "audio/wav")

        if provider == "Groq" and not groq_key:
            st.error("Isi Groq API Key di sidebar.")
            st.stop()
        if provider == "Gemini" and not gemini_key:
            st.error("Isi Gemini API Key di sidebar.")
            st.stop()
        if provider.startswith("Tanpa") and not (hf_token or ASR_MODE != "api"):
            st.error("Mode tanpa AI butuh Hugging Face Token (atau ASR_MODE = \"local\").")
            st.stop()

        sekarang = datetime.now(WIB)
        hasil = {"waktu": sekarang.strftime("%H:%M:%S")}
        with st.status("Menganalisis bacaan…", expanded=True) as status:
            teks_whisper, info = None, ""
            if provider == "Groq":
                st.write(f"1️⃣ Mentranskripsi dengan Groq {GROQ_ASR_MODEL}…")
                try:
                    teks_whisper = groq_ai.transcribe(audio_bytes, f"rekaman.{ext}", groq_key, GROQ_ASR_MODEL)
                    info = f"Groq {GROQ_ASR_MODEL}"
                except Exception as e:
                    info = f"Groq Whisper gagal: {e}"
            if not teks_whisper and (provider != "Groq" or hf_token):
                st.write("1️⃣ Mentranskripsi dengan Whisper Quran…")
                teks_whisper, info2 = asr.transcribe(audio_bytes, ASR_MODE, hf_token, ASR_MODEL)
                info = f"{info} | {info2}" if info else info2
            hasil["whisper"], hasil["whisper_info"] = teks_whisper, info
            diff_txt = None
            if teks_whisper:
                res, extra, skor_kata = compare_words(ayat["arab"], teks_whisper)
                hasil.update(kata=res, extra=extra, skor_kata=skor_kata)
                salah = [f"{r.word}→{r.heard or '∅'}" for r in res if r.status in ("salah", "mirip", "terlewat")]
                huruf_err = rule_feedback.find_letter_errors(res)
                hasil["huruf_err"] = huruf_err
                diff_txt = (f"kecocokan {skor_kata}%; kata bermasalah: {', '.join(salah) or 'tidak ada'}; "
                            f"huruf tertukar: {rule_feedback.describe_errors(huruf_err)}")
            else:
                st.write(f"⚠️ {info}")

            if provider == "Groq" and teks_whisper:
                st.write(f"2️⃣ Menjelaskan koreksi makhraj dengan Groq {GROQ_MODEL}…")
                prompt = ai_feedback.build_prompt(surah_nama, nomor_ayat, ayat["arab"], ayat["latin"],
                                                  teks_whisper, diff_txt)
                try:
                    hasil["feedback"], hasil["groq_model"] = groq_ai.analyze(prompt, groq_key, GROQ_MODEL)
                except Exception as e:
                    hasil["gemini_error"] = f"Groq LLM gagal ({e}). Ditampilkan koreksi berbasis aturan."
                    hasil["feedback"] = rule_feedback.build_feedback(res, hasil["huruf_err"], skor_kata)
            elif provider.startswith("Tanpa") and teks_whisper:
                st.write("2️⃣ Menyusun koreksi dari perbandingan huruf…")
                hasil["feedback"] = rule_feedback.build_feedback(res, hasil["huruf_err"], skor_kata)
            elif provider == "Gemini" and gemini_key:
                st.write("2️⃣ Menilai makhraj & tajwid dengan Gemini…")
                prompt = ai_feedback.build_prompt(surah_nama, nomor_ayat, ayat["arab"], ayat["latin"],
                                                  teks_whisper, diff_txt)
                try:
                    fb = ai_feedback.analyze(audio_bytes, mime, prompt, gemini_key, GEMINI_MODEL)
                    hasil["feedback"] = fb
                    if not teks_whisper and fb.audio_valid and fb.transkripsi:
                        res, extra, skor_kata = compare_words(ayat["arab"], fb.transkripsi)
                        hasil.update(kata=res, extra=extra, skor_kata=skor_kata)
                except Exception as e:
                    hasil["gemini_error"] = f"Gemini gagal: {e}"
            status.update(label="Analisis selesai", state="complete", expanded=False)

        fb = hasil.get("feedback")
        # data lengkap satu latihan, dipakai untuk tabel riwayat & laporan Word
        hasil["record"] = {
            "waktu": sekarang, "surah_no": surah_no, "surah": surah_nama,
            "surah_arab": surah_map[surah_no]["name"], "ayat": nomor_ayat,
            "arab": ayat["arab"], "latin": ayat["latin"], "terjemahan": ayat["terjemahan"],
            "metode": metode_penilaian(hasil), "whisper": hasil.get("whisper"),
            "skor_kata": hasil.get("skor_kata"), "feedback": fb.model_dump() if fb else None,
            "kata": [{"word": r.word, "status": r.status, "heard": r.heard} for r in hasil.get("kata", [])],
            "extra": list(hasil.get("extra") or []), "error": hasil.get("gemini_error"),
        }
        st.session_state.hasil[kunci] = hasil
        st.session_state.riwayat.append(hasil["record"])

    # ------------------------------------------------------------ tampilkan hasil
    hasil = st.session_state.hasil.get(kunci)
    if hasil:
        st.divider()
        st.markdown(f"### 📝 Hasil koreksi  <small style='opacity:.6'>({hasil['waktu']})</small>",
                    unsafe_allow_html=True)
        fb = hasil.get("feedback")
        if hasil.get("gemini_error"):
            st.error(hasil["gemini_error"])
        if fb and not fb.audio_valid:
            st.warning(f"Audio kurang jelas atau tidak sesuai ayat. {fb.ringkasan}")

        m1, m2, m3 = st.columns(3)
        m1.metric("Skor makhraj (AI)", f"{fb.skor}/100" if fb else "—")
        m2.metric("Kecocokan kata", f"{hasil['skor_kata']}%" if "skor_kata" in hasil else "—")
        m3.metric("Catatan kesalahan", len(fb.kesalahan) if fb else "—")

        if "kata" in hasil:
            st.markdown(render_kata(hasil["kata"]), unsafe_allow_html=True)
            st.markdown('<div class="legend">' + "".join(
                f'<span style="color:{c}">■ {l}</span>' for c, _, l in
                (STATUS_STYLE[k] for k in ("benar", "mirip", "salah", "terlewat"))) + "</div>",
                unsafe_allow_html=True)
            if hasil.get("extra"):
                st.caption("Kata tambahan yang terdengar: " + " ".join(hasil["extra"]))

        with st.expander("Lihat transkripsi"):
            st.markdown(f"**Whisper:** {hasil.get('whisper') or '—'}  \n"
                        f"<small>{html.escape(str(hasil.get('whisper_info')))}</small>", unsafe_allow_html=True)
            if fb and fb.transkripsi and fb.transkripsi != hasil.get("whisper"):
                st.markdown(f"**AI:** <span class='arab'>{html.escape(fb.transkripsi)}</span>",
                            unsafe_allow_html=True)

        if fb and fb.audio_valid:
            st.info(fb.ringkasan)
            if fb.kesalahan:
                st.markdown("#### ❗ Koreksi makhraj & tajwid")
                for i, k in enumerate(fb.kesalahan, 1):
                    with st.container(border=True):
                        a, b = st.columns([1, 6])
                        a.markdown(f'<div class="huruf-besar">{html.escape(k.huruf)}</div>', unsafe_allow_html=True)
                        a.caption(k.jenis.capitalize())
                        b.markdown(f"**{i}. Pada kata** <span class='arab'>{html.escape(k.kata)}</span>",
                                   unsafe_allow_html=True)
                        b.markdown(f"🔎 {k.deskripsi}  \n✅ **Makhraj benar:** {k.makhraj_benar}  \n"
                                   f"💡 **Latihan:** {k.saran}")
                        ref = info_huruf(k.huruf)
                        if ref:
                            with b.expander(f"Referensi huruf {ref['huruf']} ({ref['nama']})"):
                                st.markdown(f"- **Kelompok:** {ref['kelompok']}\n- **Letak:** {ref['letak']}\n"
                                            f"- **Sifat:** {ref['sifat']}\n- **Tips:** {ref['tips']}"
                                            + (f"\n- **Sering tertukar dengan:** {ref['tertukar']}" if ref['tertukar'] else ""))
            else:
                st.success("Masyaa Allah, tidak ditemukan kesalahan makhraj yang berarti. 🎉")
            if fb.poin_baik:
                st.markdown("#### 👍 Yang sudah baik")
                st.markdown("\n".join(f"- {p}" for p in fb.poin_baik))
            if fb.saran_latihan:
                st.markdown("#### 🏋️ Saran latihan")
                st.markdown("\n".join(f"- {p}" for p in fb.saran_latihan))

        if hasil.get("record"):
            ident = identitas_laporan()
            st.download_button(
                "📄 Unduh laporan ayat ini (Word)",
                laporan_docx.buat_laporan([hasil["record"]], ident, dibuat=datetime.now(WIB)),
                laporan_docx.nama_file(ident, datetime.now(WIB)), DOCX_MIME, key=f"docx_{kunci}")

        st.caption("⚠️ Koreksi AI adalah alat bantu belajar dan bisa keliru. "
                   "Tetap talaqqi (belajar langsung) kepada guru Al-Qur'an yang bersanad.")

with tab_panduan:
    st.subheader("Lima tempat keluar huruf (Makharijul Huruf 'Ammah)")
    cols = st.columns(len(MAKHRAJ_UMUM))
    for col, m in zip(cols, MAKHRAJ_UMUM):
        with col.container(border=True):
            st.markdown(f"**{m['nama']}**")
            st.caption(m["letak"])
            st.markdown(f"<div class='arab' style='text-align:center'>{m['huruf']}</div>", unsafe_allow_html=True)
            st.write(m["keterangan"])

    st.subheader("Detail per huruf")
    pilih = st.selectbox("Pilih huruf", list(HURUF), format_func=lambda h: f"{h}  —  {HURUF[h][0]}")
    ref = info_huruf(pilih)
    with st.container(border=True):
        a, b = st.columns([1, 5])
        a.markdown(f'<div class="huruf-besar">{ref["huruf"]}</div>', unsafe_allow_html=True)
        b.markdown(f"**{ref['nama']}** · {ref['kelompok']}\n\n- **Letak:** {ref['letak']}\n"
                   f"- **Sifat:** {ref['sifat']}\n- **Tips:** {ref['tips']}"
                   + (f"\n- **Sering tertukar dengan:** {ref['tertukar']}" if ref["tertukar"] else ""))

    with st.expander("Tabel semua huruf"):
        st.dataframe(pd.DataFrame(
            [{"Huruf": h, "Nama": v[0], "Kelompok": v[1], "Letak": v[2], "Sering tertukar": v[5]}
             for h, v in HURUF.items()]), hide_index=True, width="stretch")

with tab_riwayat:
    if not st.session_state.riwayat:
        st.info("Belum ada latihan di sesi ini. Rekam bacaan di tab Latihan.")
    else:
        df = pd.DataFrame([{
            "Waktu": r["waktu"].strftime("%H:%M:%S"), "Surah": r["surah"], "Ayat": r["ayat"],
            "Skor AI": r["feedback"]["skor"] if r["feedback"] else None,
            "Kecocokan kata (%)": r["skor_kata"],
            "Jumlah kesalahan": len(r["feedback"]["kesalahan"]) if r["feedback"] else None,
            "Predikat": laporan_docx.predikat(laporan_docx.nilai(r)),
        } for r in st.session_state.riwayat])
        k1, k2, k3 = st.columns(3)
        k1.metric("Jumlah latihan", len(df))
        k2.metric("Rata-rata skor AI", f"{df['Skor AI'].dropna().mean():.0f}" if df["Skor AI"].notna().any() else "—")
        k3.metric("Rata-rata kecocokan kata",
                  f"{df['Kecocokan kata (%)'].dropna().mean():.0f}%" if df["Kecocokan kata (%)"].notna().any() else "—")
        if df["Skor AI"].notna().sum() > 1:
            st.line_chart(df["Skor AI"].reset_index(drop=True))
        st.dataframe(df, hide_index=True, width="stretch")

        st.markdown("#### 📄 Laporan Word")
        st.caption("Laporan berisi identitas peserta, ringkasan nilai & predikat, rekap per ayat, "
                   "huruf yang perlu diperbaiki, rincian koreksi tiap ayat, kesimpulan, dan kolom tanda tangan. "
                   "Isi identitas di sidebar (🧾 Identitas laporan).")
        catatan = st.text_area("Catatan pembimbing (opsional)", key="catatan_pembimbing",
                               placeholder="Kosongkan bila ingin ditulis tangan setelah dicetak.")
        ident = identitas_laporan()
        st.download_button(
            "⬇️ Unduh laporan lengkap (Word)",
            laporan_docx.buat_laporan(st.session_state.riwayat, ident, catatan, dibuat=datetime.now(WIB)),
            laporan_docx.nama_file(ident, datetime.now(WIB)), DOCX_MIME, type="primary")
        st.caption("Riwayat tersimpan selama sesi browser ini saja — unduh laporan sebelum menutup halaman.")
