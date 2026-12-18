# 📖 Tahsin AI — Koreksi Makharijul Huruf

Aplikasi web Streamlit untuk melatih bacaan Al-Qur'an. Pengguna memilih ayat, mendengarkan contoh qari,
merekam bacaan sendiri (voice note), lalu AI mengoreksi **makharijul huruf**, sifat huruf, harakat, mad, dan tajwid.

## Fitur

- **Halaman pembuka (Fashohah AI)**: perkenalan singkat dengan contoh hasil koreksi yang bisa dipilih
  (Al-Fatihah, Al-Ikhlas, Al-'Asr), cara kerja, dan fitur. Tombol *Mulai latihan* membuka halaman latihan
  (`/latihan`) tanpa memuat ulang, dan sidebar latihan punya tautan *Kembali ke beranda*
  - Latar 3D huruf hijaiyah yang bergerak mengikuti kursor dan parallax saat digulir, kartu pratinjau yang
    miring 3D, animasi muncul saat digulir, dan pita angka (114 surah, 6.236 ayat, dll.)
  - **Peta makhraj interaktif**: pilih huruf, titik keluarnya menyala di skema kepala 3D beserta letak,
    sifat, latihan, dan huruf yang sering tertukar
  - Semua gerak dimatikan otomatis bila perangkat memakai pengaturan *kurangi gerakan*
- **Ayat Al-Qur'an langsung** dari API (teks Utsmani, transliterasi, terjemahan Indonesia) untuk 114 surah
- **Latihan beberapa ayat sekaligus** (hingga 20 ayat per rekaman): ayat tampil di panel mushaf berbingkai
  dengan penanda nomor ayat, bisa dengan transliterasi & terjemahan per ayat. Panel ayat menggulir sendiri dan
  perekam selalu tepat di bawahnya, jadi ayat tetap terlihat saat merekam (juga di HP)
- **Audio contoh qari** yang memutar ayat-ayat terpilih berurutan (Alafasy, Al-Husary, Abdul Basit, Al-Minshawi)
- **Rekam suara** langsung di browser (`st.audio_input`) atau unggah file audio
- **Indikator kualitas sinyal** di kartu rekam: mengukur ping (ms), jitter, dan permintaan yang gagal dari
  browser ke server aplikasi, lalu memberi status *Sinyal bagus* (≤150 ms, silakan rekam), *Sinyal cukup*
  (≤400 ms), *Sinyal lemah* (sebaiknya cari sinyal lebih baik), atau *Tidak terhubung*. Diukur ulang tiap
  20 detik dan bisa dicek ulang manual
- **Pilih penyedia AI** di sidebar:
  - **Groq** (default, gratis): Whisper large-v3 mentranskripsi → perbandingan kata & huruf → LLM (GPT-OSS 120B)
    menjelaskan koreksi makhraj dalam bahasa Indonesia
  - **Gemini**: mendengarkan audio langsung (bisa menilai sifat huruf & mad), dibantu transkripsi Groq Whisper
  - **Tanpa AI**: koreksi berbasis aturan dari huruf yang tertukar + data makhraj (transkripsi tetap memakai
    Groq Whisper, jadi tetap butuh Groq API Key)
- Setelah dikoreksi, kata di panel mushaf ditandai warna (hijau = benar, oranye = kurang tepat,
  merah = salah, abu-abu dicoret = terlewat) dan
  huruf yang tertukar dideteksi otomatis (mis. ح terdengar ه, ص terdengar س)
- **Panduan makhraj**: 5 makhraj umum dan detail 29 huruf hijaiyah (letak, sifat, tips, huruf yang sering tertukar)
- **Riwayat latihan** per sesi + **laporan Word (.docx)** yang rapi dan siap cetak:
  - kop laporan dengan basmalah, nomor laporan, dan identitas peserta/pembimbing/lembaga
  - ringkasan nilai, kecocokan kata, dan predikat (Mumtaz, Jayyid Jiddan, Jayyid, Maqbul, Perlu Bimbingan)
  - rekapitulasi per ayat dan daftar huruf yang paling sering perlu diperbaiki beserta letak makhrajnya
  - rincian koreksi tiap ayat: teks Arab, transliterasi, terjemahan, kata berwarna, tabel koreksi, saran latihan
  - kesimpulan & rekomendasi, catatan pembimbing, keterangan skala nilai, dan kolom tanda tangan
  - bisa diunduh untuk satu latihan (tab Latihan) atau seluruh sesi (tab Riwayat & laporan)
  - nama, nomor induk, kelas, pembimbing, lembaga, dan kota diisi langsung di formulir **Data pembaca**
    pada tab Riwayat & laporan, sehingga laporan yang diunduh sudah memuat data pembaca

## Alur kerja (Groq)

```
Rekaman ──► Groq Whisper large-v3 ──► transkripsi ──► perbandingan kata & huruf
                                                           │  (mis. ح → ه)
                                                           ▼
                                   Groq LLM (GPT-OSS 120B) ──► penjelasan makhraj + saran latihan
```

Jika LLM Groq gagal (mis. batas kuota), aplikasi otomatis menampilkan koreksi berbasis aturan.
Catatan: LLM Groq hanya membaca teks (tidak mendengar audio), jadi penilaian sifat huruf/panjang mad
lebih terbatas dibanding Gemini.

## Struktur

```
├── app.py                     # Titik masuk: navigasi beranda → latihan
├── halaman/
│   ├── beranda.py             # Halaman pembuka (landing page)
│   └── latihan.py             # Halaman latihan, panduan makhraj, riwayat & laporan
├── utils/
│   ├── quran_api.py           # api.alquran.cloud + audio qari
│   ├── groq_ai.py             # Groq Whisper + LLM
│   ├── asr.py                 # Whisper Quran (HF API / lokal)
│   ├── ai_feedback.py         # Prompt, skema hasil & Gemini
│   ├── rule_feedback.py       # Koreksi per huruf tanpa LLM
│   ├── laporan_docx.py        # Laporan Word (.docx) hasil latihan
│   ├── tampilan.py            # Gaya, panel mushaf & pemutar audio
│   ├── efek_beranda.py        # Efek 3D/parallax & peta makhraj di beranda
│   └── text_utils.py          # Normalisasi teks Arab & diff kata
├── data/makhraj.py            # Data referensi makharijul huruf
├── requirements.txt
├── requirements-local.txt     # opsional, untuk menjalankan Whisper di server
└── .streamlit/
    ├── config.toml
    └── secrets.toml.example
```

## 1. Siapkan API key (gratis)

**Groq (cukup ini saja):** daftar di https://console.groq.com → menu **API Keys** → *Create API Key*
→ salin kunci (diawali `gsk_`).

Opsional: Gemini key (https://aistudio.google.com/apikey) bila ingin memakai Gemini.

Hugging Face token **tidak diperlukan**. Transkripsi memakai Groq Whisper yang gratis. Hugging Face
Inference Providers kini meminta kredit berbayar (galat 402), dan model Tarteel tidak lagi dilayani di sana.
Token HF hanya berguna bila Anda punya kredit HF dan tidak memakai Groq.

## 2. Jalankan di komputer

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |  Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt

copy .streamlit\secrets.toml.example .streamlit\secrets.toml   # Windows
# cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # Mac/Linux
# lalu isi GROQ_API_KEY

streamlit run app.py
```

Tanpa secrets.toml pun bisa: masukkan key langsung di sidebar.

## 3. Upload ke GitHub

```bash
git init
git add .
git commit -m "Tahsin AI: koreksi makharijul huruf"
git branch -M main
git remote add origin https://github.com/USERNAME/tahsin-ai.git
git push -u origin main
```

> `.streamlit/secrets.toml` sudah ada di `.gitignore` — API key tidak ikut ter-upload.

## 4. Deploy ke Streamlit Community Cloud

1. Buka https://share.streamlit.io → **Create app** → pilih repo `tahsin-ai`, branch `main`, file `app.py`.
2. Klik **Advanced settings → Secrets**, tempel:
   ```toml
   GROQ_API_KEY = "gsk_..."
   ```
3. **Deploy**. Mikrofon berfungsi karena Streamlit Cloud memakai HTTPS (izinkan akses mikrofon di browser).

## Pengaturan opsional (secrets)

| Kunci | Default | Keterangan |
|---|---|---|
| `AI_PROVIDER` | `groq` | `groq`, `gemini`, atau `tanpa` (pilihan awal di sidebar) |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Bisa `openai/gpt-oss-20b` (lebih cepat). Bila model dihentikan Groq, aplikasi otomatis memakai model cadangan |
| `GROQ_ASR_MODEL` | `whisper-large-v3` | Bisa `whisper-large-v3-turbo` (lebih cepat) |
| `GEMINI_MODEL` | `gemini-3.5-flash` | Ganti ke model Gemini lain bila perlu (bila dihentikan Google, otomatis pindah ke model cadangan) |
| `HF_ASR_MODEL` | `tarteel-ai/whisper-base-ar-quran` | Model Whisper Quran |
| `ASR_MODE` | `api` | Cadangan transkripsi bila Groq tidak ada: `api` (HF Inference, berbayar), `local` (jalankan model sendiri), `off` |

Jika model Tarteel tidak tersedia di HF Inference, aplikasi otomatis mencoba `openai/whisper-large-v3-turbo`.
Bila Hugging Face menolak karena kredit habis (402) atau token salah (401/403), percobaan langsung dihentikan dengan pesan singkat.
Untuk `ASR_MODE = "local"`, pakai `requirements-local.txt` (butuh RAM ±2 GB; di Streamlit Cloud gratis bisa lambat).

## Catatan

Laporan Word memakai font Arab **Traditional Arabic** (bawaan Windows/Microsoft Office). Bila font itu
tidak ada, Word otomatis memakai font Arab pengganti. Font dapat diganti lewat `FONT_ARAB` di
`utils/laporan_docx.py`. Jam di laporan memakai WIB (UTC+7).

Koreksi AI adalah **alat bantu** belajar dan bisa keliru. Tetap talaqqi kepada guru Al-Qur'an yang bersanad.
Data ayat: [AlQuran.cloud](https://alquran.cloud) · Audio: Islamic Network CDN.
