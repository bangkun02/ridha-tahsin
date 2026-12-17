"""Halaman pembuka Fashohah AI: perkenalan singkat sebelum masuk ke halaman latihan."""
from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import streamlit as st

from data.makhraj import info_huruf
from utils import laporan_docx, tampilan
from utils.tampilan import EMAS, GARIS, HIJAU, KERTAS, PANEL, TINTA
from utils.text_utils import compare_words

LATIHAN = str(Path(__file__).with_name("latihan.py"))
REDUP = "#4B635C"      # teks sekunder, sama dengan keterangan di halaman latihan
HIJAU_TUA = "#0A4A3D"  # latar panel penutup

# Contoh nyata: transkripsi berisi kekeliruan umum, lalu dinilai dengan fungsi yang sama
# seperti di halaman latihan. (Nilai di sini dihitung, bukan angka karangan.)
CONTOH = {
    "Al-Fatihah 1–4": {
        "ayat": ["بِسْمِ ٱللَّهِ ٱلرَّحْمَٰنِ ٱلرَّحِيمِ", "ٱلْحَمْدُ لِلَّهِ رَبِّ ٱلْعَٰلَمِينَ",
                 "ٱلرَّحْمَٰنِ ٱلرَّحِيمِ", "مَٰلِكِ يَوْمِ ٱلدِّينِ"],
        "terdengar": "بسم الله الرحمن الرحيم الهمد لله رب العالمين الرحمن الرحيم مالك يوم الدين",
        "huruf": "ح", "kata": "ٱلْحَمْدُ", "keliru": "ه",
    },
    "Al-Ikhlas": {
        "ayat": ["قُلْ هُوَ ٱللَّهُ أَحَدٌ", "ٱللَّهُ ٱلصَّمَدُ", "لَمْ يَلِدْ وَلَمْ يُولَدْ",
                 "وَلَمْ يَكُن لَّهُۥ كُفُوًا أَحَدٌۢ"],
        "terdengar": "قل هو الله احد الله السمد لم يلد ولم يولد ولم يكن له كفوا احد",
        "huruf": "ص", "kata": "ٱلصَّمَدُ", "keliru": "س",
    },
    "Al-'Asr": {
        "ayat": ["وَٱلْعَصْرِ", "إِنَّ ٱلْإِنسَٰنَ لَفِى خُسْرٍ",
                 "إِلَّا ٱلَّذِينَ ءَامَنُوا۟ وَعَمِلُوا۟ ٱلصَّٰلِحَٰتِ وَتَوَاصَوْا۟ بِٱلْحَقِّ وَتَوَاصَوْا۟ بِٱلصَّبْرِ"],
        "terdengar": "والاصر ان الانسان لفي خسر الا الذين ءامنوا وعملوا الصالحات وتواصوا بالحق",
        "huruf": "ع", "kata": "وَٱلْعَصْرِ", "keliru": "ء",
    },
}

# st.html membuang elemen <svg>, jadi ikon dipasang lewat CSS (mask berisi data-URI SVG).
def _ikon(path: str) -> str:
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" '
           f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{path}</svg>')
    return 'url("data:image/svg+xml,' + quote(svg) + '")'


IKON = {
    "kata": _ikon('<path d="M4 7h16M4 12h10M4 17h7"/><path d="M15 17c1-1.3 2-1.3 3 0s2 1.3 3 0"/>'),
    "makhraj": _ikon('<path d="M12 3a6 6 0 0 0-6 6c0 2.2 1 3.6 2 4.6V18a3 3 0 0 0 3 3h1"/>'
                     '<path d="M12 3a6 6 0 0 1 6 6c0 1.3-.4 2.4-1 3.3l1.6 2.7H16v3"/><circle cx="12" cy="9" r="1.6"/>'),
    "qari": _ikon('<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3" y="14" width="4" height="6" rx="1.5"/>'
                  '<rect x="17" y="14" width="4" height="6" rx="1.5"/>'),
    "laporan": _ikon('<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h4"/>'),
}
IKON_CSS = "".join(f".lp-ikon.{k}::before {{ -webkit-mask-image:{v}; mask-image:{v}; }}\n" for k, v in IKON.items())

CSS = f"""
<style>
/* beranda: lebar sedikit lebih lega dan tanpa header bawaan Streamlit */
header[data-testid="stHeader"] {{ display:none; }}
.block-container {{ padding-top:1.2rem; max-width:1120px; }}
[data-testid="stMain"] {{ scroll-behavior:smooth; }}

/* bilah atas */
.st-key-lp_nav {{ padding:.35rem 0 .9rem; border-bottom:1px solid {GARIS}; margin-bottom:.4rem; }}
.lp-merek {{ display:flex; align-items:center; gap:.7rem; color:{TINTA}; }}
.lp-logo {{ position:relative; width:2.4rem; height:2.4rem; flex:none; display:grid; place-items:center; }}
.lp-logo::before, .lp-logo::after {{ content:""; position:absolute; inset:.34rem; background:{HIJAU};
  border:1.5px solid {EMAS}; border-radius:3px; }}
.lp-logo::after {{ transform:rotate(45deg); }}
.lp-logo i {{ position:relative; z-index:1; width:.5rem; height:.5rem; border-radius:50%; background:{EMAS}; }}
.lp-merek b {{ display:block; font-size:1.15rem; letter-spacing:-.01em; line-height:1.15; }}
.lp-merek .tag {{ display:block; font-size:.8rem; color:{REDUP}; }}
.lp-merek .ar {{ font-family:'Amiri',serif; color:{EMAS}; font-size:1.05rem; font-weight:700; margin-left:.35rem;
  display:inline; }}
.lp-tautan {{ display:flex; gap:1.6rem; font-size:.93rem; font-weight:500; }}
.lp-tautan a, .lp-tautan a:visited {{ color:{REDUP}; text-decoration:none; }}
.lp-tautan a:hover {{ color:{TINTA}; text-decoration:underline; text-underline-offset:.3em;
  text-decoration-color:{EMAS}; }}
a:focus-visible {{ outline:2px solid {HIJAU}; outline-offset:3px; border-radius:4px; }}

/* pembuka */
.st-key-lp_hero {{ padding:2.6rem 0 1rem; }}
.lp-kutipan {{ display:inline-block; background:{KERTAS}; border:1px solid {EMAS}; border-radius:6px;
  box-shadow:0 0 0 3px {KERTAS}, 0 0 0 4px rgba(176,138,62,.55); padding:.35rem 1.1rem .5rem; margin:4px 4px 0; }}
.lp-kutipan .ar {{ font-family:'Amiri Quran','Amiri',serif; direction:rtl; font-size:1.7rem; line-height:2; color:{HIJAU}; }}
.lp-kutipan-ket {{ font-size:.85rem; color:{REDUP}; margin:.7rem 0 0; }}
.lp-kutipan-ket cite {{ font-style:normal; font-weight:600; color:{TINTA}; white-space:nowrap; }}
.lp-judul {{ font-size:clamp(2rem, 1.3rem + 2vw, 2.75rem); font-weight:700; line-height:1.1;
  letter-spacing:-.028em; color:{TINTA}; margin:1.6rem 0 1rem; padding:0; text-wrap:balance; }}
.lp-lead {{ font-size:1.08rem; line-height:1.65; color:#33504A; margin:0 0 1.5rem; max-width:34rem; }}
.lp-catatan {{ font-size:.86rem; color:{REDUP}; margin:.2rem 0 0; }}
a.lp-sekunder, a.lp-sekunder:visited {{ display:inline-flex; align-items:center; min-height:2.5rem; padding:0 1rem;
  border:1px solid {GARIS}; border-radius:.5rem; color:{TINTA}; text-decoration:none; font-weight:500;
  font-size:.95rem; background:#fff; }}
a.lp-sekunder:hover {{ border-color:{HIJAU}; color:{HIJAU}; }}

/* pratinjau koreksi: komponen yang sama dengan halaman latihan */
.st-key-lp_pratinjau {{ background:#fff; border:1px solid {GARIS}; border-radius:14px; padding:1rem 1.1rem .9rem;
  box-shadow:0 18px 40px -24px rgba(23,48,43,.35); }}
.lp-pratinjau-kepala {{ display:flex; flex-wrap:wrap; justify-content:space-between; align-items:baseline; gap:.1rem 1rem; }}
.lp-pratinjau-kepala b {{ font-size:.98rem; color:{TINTA}; }}
.lp-pratinjau-kepala span {{ font-size:.8rem; color:{REDUP}; }}
.st-key-lp_pratinjau .mushaf {{ max-height:none; margin:6px 5px 10px; }}
.st-key-lp_pratinjau .mushaf .teks {{ font-size:clamp(1.45rem, 1.1rem + 1vw, 1.95rem); line-height:2.25;
  padding:.8rem 1.2rem; }}
.st-key-lp_pratinjau .legenda {{ margin:0 0 .3rem; font-size:.8rem; }}
.lp-hasil {{ display:grid; grid-template-columns:auto 1fr; gap:.2rem 1rem; align-items:center;
  border-top:1px solid {GARIS}; padding-top:.8rem; }}
.lp-skor {{ font-size:2.1rem; font-weight:700; color:{HIJAU}; line-height:1; font-variant-numeric:tabular-nums; }}
.lp-skor small {{ font-size:.85rem; color:{REDUP}; font-weight:500; }}
.lp-hasil .predikat {{ font-weight:650; color:{TINTA}; }}
.lp-hasil .sub {{ font-size:.82rem; color:{REDUP}; }}
.lp-koreksi {{ display:grid; grid-template-columns:3.4rem 1fr; gap:.85rem; margin-top:.85rem; padding:.75rem .85rem;
  background:{PANEL}; border-radius:10px; }}
.lp-koreksi .huruf {{ font-size:2.2rem; padding:.05rem 0 .2rem; align-self:start; }}
.lp-koreksi p {{ margin:0; font-size:.88rem; line-height:1.5; color:#2D4640; }}
.lp-koreksi p + p {{ margin-top:.3rem; }}
.lp-koreksi b {{ color:{TINTA}; }}
.lp-koreksi .ar {{ font-family:'Amiri Quran','Amiri',serif; font-size:1.15rem; }}

/* bagian */
.lp-bagian {{ margin-top:4.2rem; scroll-margin-top:1.5rem; }}
.lp-bagian h2 {{ font-size:clamp(1.5rem, 1.2rem + 1vw, 2rem); font-weight:700; letter-spacing:-.02em;
  line-height:1.2; color:{TINTA}; margin:0 0 .6rem; padding:0; }}
.lp-bagian > p {{ color:#33504A; font-size:1.02rem; line-height:1.65; max-width:40rem; margin:0; }}

.lp-langkah {{ list-style:none; counter-reset:langkah; display:grid; grid-template-columns:repeat(4, 1fr);
  gap:1.4rem; margin:2rem 0 0 !important; padding:0 !important; }}
.lp-langkah li {{ counter-increment:langkah; position:relative; padding-top:3.1rem; margin:0; }}
.lp-langkah li::before {{ content:counter(langkah); position:absolute; top:0; left:0; width:2.2rem; height:2.2rem;
  display:grid; place-items:center; border-radius:50%; background:{HIJAU}; color:#fff; font-weight:700;
  font-size:.95rem; }}
.lp-langkah li:not(:last-child)::after {{ content:""; position:absolute; top:1.1rem; left:2.9rem; right:-.7rem;
  height:1px; background:{GARIS}; }}
.lp-langkah h3, .lp-fitur h3 {{ font-size:1.05rem; font-weight:650; color:{TINTA}; margin:0 0 .35rem; padding:0;
  line-height:1.35; }}
.lp-langkah p, .lp-fitur p {{ font-size:.93rem; line-height:1.6; color:#3F5852; margin:0; }}

.lp-fitur {{ display:grid; grid-template-columns:1fr 1fr; gap:0 3rem; margin-top:1.6rem; }}
.lp-fitur > div {{ display:grid; grid-template-columns:2.6rem 1fr; gap:1rem; padding:1.35rem 0;
  border-top:1px solid {GARIS}; }}
.lp-ikon {{ width:2.6rem; height:2.6rem; border-radius:10px; background:{PANEL}; display:grid; place-items:center; }}
.lp-ikon::before {{ content:""; width:1.45rem; height:1.45rem; background:{HIJAU};
  -webkit-mask-size:contain; mask-size:contain; -webkit-mask-repeat:no-repeat; mask-repeat:no-repeat; }}
{IKON_CSS}

.lp-adab {{ display:grid; grid-template-columns:1fr 1fr; gap:2.5rem; align-items:start; }}
.lp-adab ul {{ margin:0; padding:0; list-style:none; }}
.lp-adab li {{ padding:.8rem 0 .8rem 1.9rem; border-bottom:1px solid {GARIS}; position:relative; font-size:.95rem;
  line-height:1.6; color:#33504A; }}
.lp-adab li:first-child {{ padding-top:0; }}
.lp-adab li:first-child::before {{ top:.2rem; }}
.lp-adab li::before {{ content:""; position:absolute; left:.25rem; top:1.05rem; width:.62rem; height:.62rem;
  border:1.5px solid {EMAS}; transform:rotate(45deg); }}
.lp-adab li b {{ color:{TINTA}; }}

/* penutup */
.st-key-lp_penutup {{ margin-top:4.5rem; background:{HIJAU_TUA}; border-radius:18px; padding:2.6rem 2rem 2.4rem;
  text-align:center; align-items:center; }}
.lp-penutup .ar {{ font-family:'Amiri Quran','Amiri',serif; font-size:clamp(1.5rem, 1.2rem + 1vw, 2rem);
  line-height:2; color:#E7CF95; direction:rtl; }}
.lp-penutup .hadis {{ font-size:.85rem; color:rgba(255,255,255,.72); margin:.1rem auto 1.4rem; }}
.lp-penutup h2 {{ font-size:clamp(1.5rem, 1.2rem + 1vw, 2rem); font-weight:700; letter-spacing:-.02em; color:#fff;
  margin:0 0 .5rem; padding:0; }}
.lp-penutup p {{ color:rgba(255,255,255,.82); max-width:34rem; margin:0 auto; line-height:1.6; }}
.st-key-lp_penutup [data-testid="stBaseButton-primary"] {{ background:#E7CF95; border-color:#E7CF95; color:{TINTA}; }}
.st-key-lp_penutup [data-testid="stBaseButton-primary"]:hover {{ background:#F1DDAD; border-color:#F1DDAD; color:{TINTA}; }}
.st-key-lp_penutup [data-testid="stBaseButton-primary"]:focus-visible {{ outline:2px solid #fff; outline-offset:3px; }}

.lp-kaki {{ display:flex; justify-content:space-between; flex-wrap:wrap; gap:.6rem 1.5rem; margin-top:2.2rem;
  padding-top:1.2rem; border-top:1px solid {GARIS}; font-size:.84rem; color:{REDUP}; }}

@media (max-width: 900px) {{
  .lp-langkah {{ grid-template-columns:1fr 1fr; row-gap:2rem; }}
  .lp-langkah li:nth-child(2)::after {{ display:none; }}
}}
@media (max-width: 640px) {{
  .block-container {{ padding-top:.8rem; }}
  .st-key-lp_nav [data-testid="stElementContainer"]:has(.lp-tautan) {{ display:none; }}
  .lp-merek .tag {{ display:none; }}
  .st-key-lp_hero {{ padding-top:1.4rem; }}
  .lp-kutipan .ar {{ font-size:1.45rem; }}
  .lp-judul {{ margin-top:1.2rem; }}
  .lp-langkah, .lp-fitur, .lp-adab {{ grid-template-columns:1fr; }}
  .lp-langkah {{ gap:1.6rem; }}
  .lp-langkah li {{ padding:0 0 0 3.1rem; }}
  .lp-langkah li::after {{ display:none; }}
  .lp-fitur {{ gap:0; }}
  .lp-adab {{ gap:1.4rem; }}
  .lp-bagian {{ margin-top:3.2rem; }}
  .st-key-lp_pratinjau {{ padding:.8rem .7rem .8rem; }}
  .st-key-lp_penutup {{ padding:2rem 1.1rem; margin-top:3.4rem; }}
}}
@media (prefers-reduced-motion: reduce) {{ [data-testid="stMain"] {{ scroll-behavior:auto; }} }}
</style>
"""


def pratinjau(nama: str) -> str:
    c = CONTOH[nama]
    items = [{"nomor": i + 1, "arab": a} for i, a in enumerate(c["ayat"])]
    hasil, _, skor = compare_words(tampilan.susun_teks(items), c["terdengar"])
    perlu = sum(1 for r in hasil if r.status in ("mirip", "salah", "terlewat"))
    info = info_huruf(c["huruf"])
    koreksi = (f'<div class="lp-koreksi"><div class="huruf" lang="ar">{c["huruf"]}</div><div>'
               f'<p><b>{html.escape(info["nama"])}</b> pada <span class="ar" lang="ar">{c["kata"]}</span> '
               f'terdengar seperti <span class="ar" lang="ar">{c["keliru"]}</span>. '
               f'Makhrajnya: {html.escape(info["letak"][0].lower() + info["letak"][1:])}</p>'
               f'<p>{html.escape(info["tips"])}</p></div></div>')
    return (tampilan.render_mushaf(items, hasil) + tampilan.render_legenda(hasil) +
            f'<div class="lp-hasil"><div class="lp-skor">{skor}<small>/100</small></div>'
            f'<div><div class="predikat">{laporan_docx.predikat(skor)}</div>'
            f'<div class="sub">Kecocokan kata. {perlu} kata perlu diperbaiki.</div></div></div>' + koreksi)


st.html(tampilan.CSS)
st.html(CSS)

# ---------------------------------------------------------------- bilah atas
with st.container(key="lp_nav", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
    st.html('<div class="lp-merek"><span class="lp-logo" aria-hidden="true"><i></i></span><div><b>Fashohah AI<span class="ar" lang="ar">فَصَاحَة</span></b>'
            '<span class="tag">Pendamping latihan tahsin Al-Qur\'an</span></div></div>', width="content")
    with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap="medium"):
        st.html('<nav class="lp-tautan" aria-label="Bagian halaman"><a href="#cara-kerja">Cara kerja</a>'
                '<a href="#fitur">Fitur</a><a href="#adab">Sebelum mulai</a></nav>', width="content")
        if st.button("Buka aplikasi", key="masuk_atas"):
            st.switch_page(LATIHAN)

# ---------------------------------------------------------------- pembuka
with st.container(key="lp_hero"):
    kiri, kanan = st.columns([5, 6], gap="large", vertical_alignment="center")
    with kiri:
        st.html('<div class="lp-kutipan"><div class="ar" lang="ar">وَرَتِّلِ ٱلْقُرْءَانَ تَرْتِيلًا</div></div>'
                '<p class="lp-kutipan-ket">“Dan bacalah Al-Qur\'an itu dengan tartil.” '
                '<cite>QS. Al-Muzzammil: 4</cite></p>'
                '<h1 class="lp-judul">Sempurnakan bacaan Al‑Qur\'an, kata demi kata</h1>'
                '<p class="lp-lead">Rekam bacaan Anda, dan Fashohah AI menandai kata yang kurang tepat langsung '
                'di ayatnya. Huruf yang keliru dijelaskan makhrajnya, lengkap dengan cara melatihnya.</p>')
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            if st.button("Mulai latihan", type="primary", icon=":material/mic:", key="masuk_hero"):
                st.switch_page(LATIHAN)
            st.html('<a class="lp-sekunder" href="#cara-kerja">Lihat cara kerjanya</a>', width="content")
        st.html('<p class="lp-catatan">Gratis dan langsung di browser, tanpa membuat akun.</p>')
    with kanan:
        with st.container(key="lp_pratinjau"):
            st.html('<div class="lp-pratinjau-kepala"><b>Contoh hasil koreksi</b>'
                    '<span>Dari rekaman dengan kekeliruan umum</span></div>')
            pilihan = st.segmented_control("Pilih contoh surah", list(CONTOH), default=list(CONTOH)[0],
                                           key="lp_contoh", label_visibility="collapsed")
            st.html(pratinjau(pilihan or list(CONTOH)[0]))

# ---------------------------------------------------------------- cara kerja
st.html("""
<section class="lp-bagian" id="cara-kerja">
  <h2>Cara kerja</h2>
  <p>Satu sesi latihan cukup beberapa menit. Ulangi sampai kata yang ditandai berkurang.</p>
  <ol class="lp-langkah">
    <li><h3>Pilih surah dan ayat</h3><p>Sampai 20 ayat sekali rekam. Dengarkan dulu contoh bacaan qari bila perlu.</p></li>
    <li><h3>Rekam bacaan</h3><p>Tekan mikrofon dan baca dengan tartil sambil melihat ayat, atau unggah file audio.</p></li>
    <li><h3>Baca hasil koreksi</h3><p>Kata yang benar, kurang tepat, salah, dan terlewat diberi warna berbeda di ayat.</p></li>
    <li><h3>Unduh laporan</h3><p>Riwayat latihan disusun menjadi laporan Word, siap dicetak dan ditandatangani pembimbing.</p></li>
  </ol>
</section>
""")

# ---------------------------------------------------------------- fitur
st.html("""
<section class="lp-bagian" id="fitur">
  <h2>Yang Anda dapat di aplikasi</h2>
  <div class="lp-fitur">
    <div><span class="lp-ikon kata" aria-hidden="true"></span><div><h3>Koreksi per kata</h3>
      <p>Bacaan Anda dicocokkan dengan teks ayat. Kata yang keliru ditandai langsung di panel mushaf, bukan di daftar terpisah.</p></div></div>
    <div><span class="lp-ikon makhraj" aria-hidden="true"></span><div><h3>Penjelasan makharijul huruf</h3>
      <p>Setiap huruf yang tertukar dijelaskan tempat keluarnya, sifatnya, dan latihan untuk memperbaikinya.</p></div></div>
    <div><span class="lp-ikon qari" aria-hidden="true"></span><div><h3>Contoh bacaan qari</h3>
      <p>Putar bacaan qari ayat demi ayat untuk menirukan panjang pendek dan pengucapan huruf.</p></div></div>
    <div><span class="lp-ikon laporan" aria-hidden="true"></span><div><h3>Laporan untuk pembimbing</h3>
      <p>Isi nama dan data pembaca sekali. Laporan Word memuat nilai, predikat, huruf yang perlu diperbaiki, dan kolom tanda tangan.</p></div></div>
  </div>
</section>
""")

# ---------------------------------------------------------------- adab
st.html("""
<section class="lp-bagian lp-adab" id="adab">
  <div>
    <h2>Pelengkap talaqqi, bukan penggantinya</h2>
    <p style="color:#33504A;font-size:1.02rem;line-height:1.65;margin:0">Tahsin tetap dipelajari langsung dari guru.
    Fashohah AI membantu Anda berlatih di antara pertemuan, agar setoran berikutnya lebih lancar.</p>
  </div>
  <ul>
    <li><b>Koreksi AI bisa keliru.</b> Jadikan penanda bagian yang perlu ditanyakan, lalu pastikan ke guru Anda.</li>
    <li><b>Rekam di tempat yang tenang.</b> Suara bising atau terlalu pelan membuat hasil transkripsi kurang akurat.</li>
    <li><b>Riwayat tidak disimpan di server.</b> Riwayat hanya ada selama halaman terbuka, jadi unduh laporan sebelum menutupnya.</li>
  </ul>
</section>
""")

# ---------------------------------------------------------------- penutup
with st.container(key="lp_penutup"):
    st.html('<div class="lp-penutup"><div class="ar" lang="ar">خَيْرُكُمْ مَنْ تَعَلَّمَ ٱلْقُرْءَانَ وَعَلَّمَهُۥ</div>'
            '<p class="hadis">“Sebaik-baik kalian adalah yang belajar Al-Qur\'an dan mengajarkannya.” HR. Bukhari</p>'
            '<h2>Mulai latihan hari ini</h2>'
            '<p>Pilih ayat yang sedang Anda hafal atau setorkan, lalu rekam bacaan pertama Anda.</p></div>')
    if st.button("Buka aplikasi latihan", type="primary", icon=":material/arrow_forward:", key="masuk_bawah"):
        st.switch_page(LATIHAN)

st.html(f'<footer class="lp-kaki"><span>© {datetime.now().year} Fashohah AI. Pendamping latihan tahsin '
        'dan kefasihan membaca Al-Qur\'an.</span><span>Teks ayat dan audio qari dari alquran.cloud</span></footer>')
