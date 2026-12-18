"""Halaman latihan: koreksi makharijul huruf bacaan Al-Qur'an (Groq / Gemini / berbasis aturan)."""
from __future__ import annotations

import html
import os
from pathlib import Path
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from data.makhraj import HURUF, MAKHRAJ_UMUM, info_huruf
from utils import ai_feedback, asr, groq_ai, laporan_docx, quran_api, rule_feedback, tampilan
from utils.text_utils import compare_words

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
MAKS_AYAT = 20  # batas ayat per sekali rekam agar rekaman & analisis tetap ringan


def baris_transkripsi(groq_key, hf_token, tanda_kosong: str) -> str:
    """Satu baris status layanan yang mengubah rekaman menjadi teks."""
    if groq_key:
        return f"✅ Transkripsi: Groq {GROQ_ASR_MODEL} (gratis)"
    if ASR_MODE == "local":
        return f"✅ Transkripsi: Whisper Quran lokal ({ASR_MODEL})"
    if ASR_MODE == "api" and hf_token:
        return "✅ Transkripsi: Hugging Face (butuh kredit)"
    return f"{tanda_kosong} Transkripsi: belum ada (isi GROQ_API_KEY)"

MIME = {"wav": "audio/wav", "mp3": "audio/mp3", "ogg": "audio/ogg", "flac": "audio/flac",
        "aac": "audio/aac", "webm": "audio/webm"}

BERANDA = str(Path(__file__).with_name("beranda.py"))

st.html(tampilan.CSS)

st.session_state.setdefault("hasil", {})
st.session_state.setdefault("riwayat", [])
st.session_state.setdefault("dari", 1)
st.session_state.setdefault("sampai", 7)


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.html('<div class="merek"><div class="logo" lang="ar">ت</div>'
            '<div><b>Tahsin AI</b><span>Koreksi makharijul huruf</span></div></div>')
    st.page_link(BERANDA, label="Kembali ke beranda", icon=":material/arrow_back:")

    try:
        surah_list = quran_api.get_surah_list()
    except Exception as e:
        st.error(f"Daftar surah tidak bisa dimuat ({e}). Periksa koneksi internet, lalu muat ulang halaman.")
        st.stop()
    surah_map = {s["number"]: s for s in surah_list}

    def _ganti_surah():
        n = surah_map[st.session_state.surah]["numberOfAyahs"]
        st.session_state.dari = 1
        st.session_state.sampai = n if n <= 10 else 5

    st.subheader("Bacaan", divider="gray")
    surah_no = st.selectbox(
        "Surah", list(surah_map), key="surah", on_change=_ganti_surah,
        format_func=lambda n: f"{n}. {surah_map[n]['englishName']} ({surah_map[n]['name']})",
    )
    jumlah_ayat = surah_map[surah_no]["numberOfAyahs"]

    # jaga rentang tetap sah sebelum widget digambar
    st.session_state.dari = min(max(1, st.session_state.dari), jumlah_ayat)
    st.session_state.sampai = min(max(st.session_state.dari, st.session_state.sampai),
                                  jumlah_ayat, st.session_state.dari + MAKS_AYAT - 1)
    c_dari, c_sampai = st.columns(2)
    c_dari.number_input("Dari ayat", 1, jumlah_ayat, key="dari")
    c_sampai.number_input("Sampai ayat", st.session_state.dari,
                          min(jumlah_ayat, st.session_state.dari + MAKS_AYAT - 1), key="sampai")
    st.caption(f"Surah ini berisi {jumlah_ayat} ayat. Sekali rekam paling banyak {MAKS_AYAT} ayat.")
    qari_nama = st.selectbox("Suara contoh (qari)", list(quran_api.QARI), key="qari")

    st.subheader("Penilaian AI", divider="gray")
    provider = st.radio("Penyedia AI", PROVIDERS, index=_default_idx, key="provider", label_visibility="collapsed")
    groq_key = gemini_key = None
    groq_rahasia = secret("GROQ_API_KEY")
    if provider == "Groq":
        groq_key = groq_rahasia or st.text_input(
            "Groq API Key", type="password", key="groq_key", help="Gratis di https://console.groq.com/keys")
        hf_token = secret("HF_TOKEN")  # opsional: cadangan transkripsi
        st.caption(f"{'✅' if groq_key else '⚠️'} Transkripsi: {GROQ_ASR_MODEL}  \n"
                   f"{'✅' if groq_key else '⚠️'} Penjelasan: {GROQ_MODEL}")
    elif provider == "Gemini":
        gemini_key = secret("GEMINI_API_KEY") or st.text_input(
            "Gemini API Key", type="password", key="gemini_key", help="Gratis di https://aistudio.google.com/apikey")
        groq_key = groq_rahasia  # transkripsi pembantu gratis dengan Groq Whisper bila tersedia
        hf_token = secret("HF_TOKEN") or (st.text_input(
            "Hugging Face Token (opsional)", type="password", key="hf_token",
            help="Cadangan transkripsi. Hugging Face kini meminta kredit berbayar untuk model Whisper.")
            if ASR_MODE == "api" and not groq_key else None)
        st.caption(f"{'✅' if gemini_key else '⚠️'} Gemini: {GEMINI_MODEL}  \n{baris_transkripsi(groq_key, hf_token, '➖')}")
    else:
        groq_key = groq_rahasia or st.text_input(
            "Groq API Key (untuk transkripsi)", type="password", key="groq_key",
            help="Gratis di https://console.groq.com/keys. Dipakai hanya untuk mengubah rekaman menjadi teks.")
        hf_token = secret("HF_TOKEN")
        st.caption(f"{baris_transkripsi(groq_key, hf_token, '⚠️')}  \n"
                   "Koreksi dari perbandingan huruf dan data makhraj, tanpa LLM.")


# ---------------------------------------------------------------- data ayat
try:
    ayat_list = quran_api.get_surah(surah_no)
except Exception as e:
    st.error(f"Ayat tidak bisa dimuat ({e}). Periksa koneksi internet, lalu muat ulang halaman.")
    st.stop()

dari, sampai = st.session_state.dari, st.session_state.sampai
items = ayat_list[dari - 1:sampai]
label = tampilan.label_ayat(dari, sampai)
teks_target = tampilan.susun_teks(items)
latin_gabung = " ".join(f"({a['nomor']}) {a['latin']}" for a in items if a["latin"])
terj_gabung = " ".join(f"({a['nomor']}) {a['terjemahan']}" for a in items if a["terjemahan"])
surah_info = surah_map[surah_no]
surah_nama = surah_info["englishName"]
kunci = f"{surah_no}:{dari}-{sampai}"


def geser(arah: int):
    rentang = st.session_state.sampai - st.session_state.dari + 1
    baru = min(max(1, st.session_state.dari + arah * rentang), jumlah_ayat)
    st.session_state.dari = baru
    st.session_state.sampai = min(jumlah_ayat, baru + rentang - 1)


IDENTITAS = {  # kunci: label isian di formulir Data pembaca
    "nama": "Nama pembaca", "nis": "Nomor induk (opsional)", "kelas": "Kelas / halaqah",
    "pembimbing": "Pembimbing / ustadz(ah)", "lembaga": "Lembaga", "tempat": "Kota (untuk tanda tangan)",
}
CONTOH = {"nama": "Contoh: Ahmad Fauzan", "kelas": "Contoh: Halaqah Tahsin B",
          "lembaga": "Contoh: Rumah Qur'an Al-Hikmah"}


def identitas_laporan() -> dict:
    # disimpan terpisah dari widget agar tidak ikut terhapus saat halaman digambar ulang
    simpanan = st.session_state.get("identitas", {})
    return {k: (simpanan.get(k) or "").strip() for k in IDENTITAS}


def metode_penilaian(hasil: dict) -> str:
    if provider == "Groq":
        teks = f"Groq {GROQ_ASR_MODEL} + {hasil.get('groq_model') or GROQ_MODEL}"
    elif provider == "Gemini":
        teks = f"Gemini {hasil.get('gemini_model') or GEMINI_MODEL} (mendengar audio)"
    else:
        teks = "Berbasis aturan (tanpa LLM)"
    if hasil.get("gemini_error") and hasil.get("feedback"):
        teks += " — cadangan: koreksi berbasis aturan"
    return teks


def analisis(audio_bytes: bytes, ext: str, mime: str) -> dict:
    """Transkripsi + perbandingan + penjelasan AI untuk rentang ayat yang sedang dilatih."""
    sekarang = datetime.now(WIB)
    hasil = {"waktu": sekarang.strftime("%H.%M"), "dt": sekarang}
    with st.status("Menganalisis bacaan…", expanded=True) as status:
        teks_whisper, info, res, skor_kata = None, "", None, None
        if groq_key:
            st.write(f"Mentranskripsi rekaman dengan Groq {GROQ_ASR_MODEL}…")
            try:
                teks_whisper = groq_ai.transcribe(audio_bytes, f"rekaman.{ext}", groq_key, GROQ_ASR_MODEL)
                info = f"Groq {GROQ_ASR_MODEL}"
            except Exception as e:
                info = f"Groq Whisper gagal: {e}"
        if not teks_whisper and ((ASR_MODE == "api" and hf_token) or ASR_MODE == "local"):
            st.write("Mentranskripsi rekaman dengan Whisper Quran…")
            teks_whisper, info2 = asr.transcribe(audio_bytes, ASR_MODE, hf_token, ASR_MODEL)
            info = f"{info} | {info2}" if info else info2
        if not teks_whisper and not info:
            info = "Belum ada layanan transkripsi (isi GROQ_API_KEY)"
        hasil["whisper"], hasil["whisper_info"] = teks_whisper, info
        diff_txt = None
        if teks_whisper:
            res, extra, skor_kata = compare_words(teks_target, teks_whisper)
            hasil.update(kata=res, extra=extra, skor_kata=skor_kata)
            salah = [f"{r.word}→{r.heard or '∅'}" for r in res if r.status in ("salah", "mirip", "terlewat")]
            hasil["huruf_err"] = rule_feedback.find_letter_errors(res)
            diff_txt = (f"kecocokan {skor_kata}%; kata bermasalah: {', '.join(salah) or 'tidak ada'}; "
                        f"huruf tertukar: {rule_feedback.describe_errors(hasil['huruf_err'])}")
        else:
            st.write(f"Transkripsi gagal: {info}")

        prompt = ai_feedback.build_prompt(surah_nama, label, teks_target, latin_gabung, teks_whisper, diff_txt)
        if provider == "Groq" and teks_whisper:
            st.write(f"Menyusun penjelasan makhraj dengan Groq {GROQ_MODEL}…")
            try:
                hasil["feedback"], hasil["groq_model"] = groq_ai.analyze(prompt, groq_key, GROQ_MODEL)
            except Exception as e:
                hasil["gemini_error"] = f"Penjelasan AI gagal ({e}). Ditampilkan koreksi berbasis aturan."
                hasil["feedback"] = rule_feedback.build_feedback(res, hasil["huruf_err"], skor_kata)
        elif provider.startswith("Tanpa") and teks_whisper:
            st.write("Menyusun koreksi dari perbandingan huruf…")
            hasil["feedback"] = rule_feedback.build_feedback(res, hasil["huruf_err"], skor_kata)
        elif provider == "Gemini" and gemini_key:
            st.write("Menilai makhraj dan tajwid dengan Gemini…")
            try:
                fb, hasil["gemini_model"] = ai_feedback.analyze(audio_bytes, mime, prompt, gemini_key,
                                                                GEMINI_MODEL)
                hasil["feedback"] = fb
                if not teks_whisper and fb.audio_valid and fb.transkripsi:
                    res, extra, skor_kata = compare_words(teks_target, fb.transkripsi)
                    hasil.update(kata=res, extra=extra, skor_kata=skor_kata)
            except Exception as e:
                hasil["gemini_error"] = f"Gemini gagal: {e}"
        status.update(label="Analisis selesai", state="complete", expanded=False)

    fb = hasil.get("feedback")
    # data lengkap satu latihan, dipakai untuk tabel riwayat & laporan Word
    hasil["record"] = {
        "waktu": sekarang, "surah_no": surah_no, "surah": surah_nama, "surah_arab": surah_info["name"],
        "ayat": label, "arab": teks_target, "latin": latin_gabung, "terjemahan": terj_gabung,
        "metode": metode_penilaian(hasil), "whisper": hasil.get("whisper"),
        "skor_kata": hasil.get("skor_kata"), "feedback": fb.model_dump() if fb else None,
        "kata": [{"word": r.word, "status": r.status, "heard": r.heard} for r in hasil.get("kata", [])],
        "extra": list(hasil.get("extra") or []), "error": hasil.get("gemini_error"),
    }
    return hasil


# ---------------------------------------------------------------- tabs
tab_latihan, tab_panduan, tab_riwayat = st.tabs(["Latihan membaca", "Panduan makhraj", "Riwayat & laporan"])

with tab_latihan:
    jenis = {"Meccan": "Makkiyah", "Medinan": "Madaniyah"}.get(surah_info.get("revelationType"), "")
    ket = (f"Ayat {label} dari {jumlah_ayat}" + (f", surah {jenis}" if jenis else ""))
    st.html(tampilan.render_kepala(f"{surah_no}. {surah_nama}", surah_info["name"], ket))

    hasil = st.session_state.hasil.get(kunci)
    terjemahan = st.toggle("Tampilkan terjemahan", key="tampil_terjemahan",
                           help="Transliterasi dan terjemahan Indonesia di bawah setiap ayat")

    # panel mushaf: berwarna sesuai hasil koreksi terakhir bila ada
    st.html(tampilan.render_mushaf(items, hasil.get("kata") if hasil and "kata" in hasil else None,
                                   dengan_terjemahan=terjemahan))
    if hasil and "kata" in hasil:
        st.html(tampilan.render_legenda(hasil["kata"]))

    pemutar = tampilan.render_pemutar(
        [(a["nomor"], quran_api.audio_url(a["nomor_global"], quran_api.QARI[qari_nama])) for a in items], qari_nama)
    if hasattr(st, "iframe"):  # Streamlit baru: st.components.v1.html sudah usang
        st.iframe(pemutar, height=64)
    else:
        components.html(pemutar, height=64)

    with st.container(key="rekam"):
        st.html(f'<p class="rekam-judul">Rekam bacaan ayat {label}</p>'
                '<p class="rekam-ket">Tekan mikrofon, baca dengan tartil sambil melihat ayat di atas, '
                'lalu tekan lagi untuk berhenti.</p>')
        with st.container(key="sinyal"):
            sinyal = tampilan.render_sinyal()
            if hasattr(st, "iframe"):
                st.iframe(sinyal, height=62)
            else:
                components.html(sinyal, height=62)
        rekaman = st.audio_input("Rekam bacaan", key=f"rec_{kunci}", label_visibility="collapsed")
        aksi = st.container(horizontal=True, vertical_alignment="center", gap="small")
        with aksi.popover("Unggah file audio", icon=":material/upload_file:"):
            unggahan = st.file_uploader("File audio (wav, mp3, ogg, flac, aac)", type=list(MIME),
                                        key=f"up_{kunci}")
        sumber = rekaman or unggahan
        koreksi = aksi.button("Koreksi bacaan", type="primary", icon=":material/fact_check:",
                              disabled=sumber is None, width="stretch")

    rentang = sampai - dari + 1
    nav = st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center")
    nav.button("‹ Ayat sebelumnya", on_click=geser, args=(-1,), disabled=dari <= 1,
               help=f"Pindah ke {rentang} ayat sebelumnya")
    nav.button("Ayat berikutnya ›", on_click=geser, args=(1,), disabled=sampai >= jumlah_ayat,
               help=f"Pindah ke {rentang} ayat berikutnya")

    if koreksi:
        if provider == "Groq" and not groq_key:
            st.error("Masukkan Groq API Key di sidebar, bagian Penilaian AI.")
            st.stop()
        if provider == "Gemini" and not gemini_key:
            st.error("Masukkan Gemini API Key di sidebar, bagian Penilaian AI.")
            st.stop()
        if provider.startswith("Tanpa") and not (groq_key or (ASR_MODE == "api" and hf_token) or ASR_MODE == "local"):
            st.error("Mode tanpa AI butuh Groq API Key (gratis) di sidebar untuk mengubah rekaman menjadi teks.")
            st.stop()
        ext = (sumber.name.rsplit(".", 1)[-1] if "." in sumber.name else "wav").lower()
        hasil = analisis(sumber.getvalue(), ext, MIME.get(ext, sumber.type or "audio/wav"))
        st.session_state.hasil[kunci] = hasil
        st.session_state.riwayat.append(hasil["record"])
        st.rerun()  # gambar ulang panel mushaf dengan warna hasil koreksi

    # ------------------------------------------------------------ hasil koreksi
    if hasil:
        fb = hasil.get("feedback")
        st.subheader(f"Hasil koreksi ayat {label}", anchor=False)
        if hasil.get("gemini_error"):
            st.warning(hasil["gemini_error"])
        if fb and not fb.audio_valid:
            st.warning(f"Rekaman kurang jelas atau tidak sesuai ayat. {fb.ringkasan}")

        n = laporan_docx.nilai(hasil["record"])
        st.html(tampilan.render_nilai(
            fb.skor if fb else None, laporan_docx.predikat(n), hasil.get("skor_kata"),
            len(fb.kesalahan) if fb else None,
            f"Dinilai pukul {hasil['waktu']} WIB dengan {metode_penilaian(hasil).split(' — ')[0]}"))

        if fb and fb.audio_valid:
            st.markdown(fb.ringkasan)
            if fb.kesalahan:
                st.markdown(f"**Yang perlu diperbaiki ({len(fb.kesalahan)})**")
                for k in fb.kesalahan:
                    with st.container(border=True):
                        a, b = st.columns([1, 7], vertical_alignment="top")
                        a.html(f'<div class="huruf" lang="ar">{html.escape(k.huruf)}</div>'
                               f'<div style="text-align:center"><span class="jenis">'
                               f'{html.escape(k.jenis.capitalize())}</span></div>')
                        b.markdown(f"Pada kata <span class='arab'>{html.escape(k.kata)}</span>",
                                   unsafe_allow_html=True)
                        b.markdown(f"{k.deskripsi}  \n**Makhraj yang benar:** {k.makhraj_benar}  \n"
                                   f"**Latihan:** {k.saran}")
                        ref = info_huruf(k.huruf)
                        if ref:
                            with b.expander(f"Tentang huruf {ref['huruf']} ({ref['nama']})"):
                                st.markdown(f"- **Kelompok:** {ref['kelompok']}\n- **Letak:** {ref['letak']}\n"
                                            f"- **Sifat:** {ref['sifat']}\n- **Tips:** {ref['tips']}"
                                            + (f"\n- **Sering tertukar dengan:** {ref['tertukar']}"
                                               if ref['tertukar'] else ""))
            else:
                st.success("Masyaa Allah, tidak ditemukan kesalahan makhraj yang berarti.")
            k1, k2 = st.columns(2)
            if fb.poin_baik:
                k1.markdown("**Yang sudah baik**\n" + "\n".join(f"- {p}" for p in fb.poin_baik))
            if fb.saran_latihan:
                k2.markdown("**Saran latihan**\n" + "\n".join(f"- {p}" for p in fb.saran_latihan))

        with st.expander("Lihat transkripsi"):
            st.markdown(f"<div class='arab'>{html.escape(hasil.get('whisper') or '—')}</div>"
                        f"<small>{html.escape(str(hasil.get('whisper_info')))}</small>", unsafe_allow_html=True)
            if hasil.get("extra"):
                st.caption("Kata tambahan yang terdengar: " + " ".join(hasil["extra"]))
            if fb and fb.transkripsi and fb.transkripsi != hasil.get("whisper"):
                st.markdown(f"**Menurut AI:** <span class='arab'>{html.escape(fb.transkripsi)}</span>",
                            unsafe_allow_html=True)

        ident = identitas_laporan()
        st.download_button(
            f"Unduh laporan ayat {label} (Word)",
            laporan_docx.buat_laporan([hasil["record"]], ident, dibuat=datetime.now(WIB)),
            laporan_docx.nama_file(ident, datetime.now(WIB)), DOCX_MIME, key=f"docx_{kunci}",
            icon=":material/description:")
        st.caption(("Laporan dicetak atas nama " + ident["nama"] + ". " if ident["nama"] else
                    "Nama pembaca bisa diisi di tab Riwayat & laporan. ")
                   + "Koreksi AI adalah alat bantu belajar dan bisa keliru. "
                   "Tetap talaqqi (belajar langsung) kepada guru Al-Qur'an yang bersanad.")

with tab_panduan:
    st.subheader("Lima tempat keluar huruf", anchor=False)
    st.caption("Makharijul huruf 'ammah menurut pembagian Imam Ibnul Jazari.")
    cols = st.columns(len(MAKHRAJ_UMUM))
    for col, m in zip(cols, MAKHRAJ_UMUM):
        with col.container(border=True, height="stretch"):
            st.markdown(f"**{m['nama']}**")
            st.caption(m["letak"])
            st.html(f"<div class='arab' style='text-align:center'>{m['huruf']}</div>")
            st.write(m["keterangan"])

    st.subheader("Detail per huruf", anchor=False)
    pilih = st.selectbox("Pilih huruf", list(HURUF), format_func=lambda h: f"{h}  —  {HURUF[h][0]}")
    ref = info_huruf(pilih)
    with st.container(border=True):
        a, b = st.columns([1, 5])
        a.html(f'<div class="huruf-besar">{ref["huruf"]}</div>')
        b.markdown(f"**{ref['nama']}**, kelompok {ref['kelompok']}\n\n- **Letak:** {ref['letak']}\n"
                   f"- **Sifat:** {ref['sifat']}\n- **Tips:** {ref['tips']}"
                   + (f"\n- **Sering tertukar dengan:** {ref['tertukar']}" if ref["tertukar"] else ""))

    with st.expander("Tabel semua huruf"):
        st.dataframe(pd.DataFrame(
            [{"Huruf": h, "Nama": v[0], "Kelompok": v[1], "Letak": v[2], "Sering tertukar": v[5]}
             for h, v in HURUF.items()]), hide_index=True, width="stretch")

with tab_riwayat:
    st.subheader("Data pembaca", anchor=False)
    st.caption("Dicetak di laporan Word. Isi sekali, lalu tekan Simpan. Semua kolom boleh dikosongkan.")
    ident = identitas_laporan()
    with st.form("form_identitas"):
        isian, kunci_isian = {}, list(IDENTITAS)
        for i in range(0, len(kunci_isian), 2):  # per baris agar urutan tetap benar saat ditumpuk di HP
            for kol, k in zip(st.columns(2), kunci_isian[i:i + 2]):
                isian[k] = kol.text_input(IDENTITAS[k], value=ident[k], placeholder=CONTOH.get(k), max_chars=80)
        simpan = st.form_submit_button("Simpan data pembaca", icon=":material/save:")
    if simpan:
        st.session_state.identitas = {k: v.strip() for k, v in isian.items()}
        ident = identitas_laporan()
        st.success(f"Data tersimpan. Laporan akan dicetak atas nama {ident['nama']}." if ident["nama"]
                   else "Data tersimpan. Nama pembaca masih kosong, laporan akan memakai kolom isian kosong.")

    st.subheader("Riwayat latihan", anchor=False)
    if not st.session_state.riwayat:
        st.info("Belum ada latihan di sesi ini. Rekam bacaan di tab Latihan membaca, "
                "hasilnya akan tercatat di sini.")
    else:
        df = pd.DataFrame([{
            "Waktu": r["waktu"].strftime("%H.%M"), "Surah": r["surah"], "Ayat": str(r["ayat"]),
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
            st.line_chart(df["Skor AI"].reset_index(drop=True), color=tampilan.HIJAU)
        st.dataframe(df, hide_index=True, width="stretch")

        st.subheader("Laporan Word", anchor=False)
        st.caption("Berisi data pembaca, ringkasan nilai dan predikat, rekap per latihan, "
                   "huruf yang perlu diperbaiki, rincian koreksi, kesimpulan, dan kolom tanda tangan.")
        catatan = st.text_area("Catatan pembimbing (opsional)", key="catatan_pembimbing",
                               placeholder="Kosongkan bila ingin ditulis tangan setelah dicetak.")
        sekarang = datetime.now(WIB)
        st.download_button(
            f"Unduh laporan {ident['nama']} (Word)" if ident["nama"] else "Unduh laporan (Word)",
            laporan_docx.buat_laporan(st.session_state.riwayat, ident, catatan, dibuat=sekarang),
            laporan_docx.nama_file(ident, sekarang), DOCX_MIME, type="primary",
            icon=":material/download:")
        if not ident["nama"]:
            st.caption("Nama pembaca belum diisi. Isi formulir Data pembaca di atas agar nama tercetak di laporan.")
        st.caption("Riwayat tersimpan selama halaman ini terbuka. Unduh laporan sebelum menutup halaman.")
