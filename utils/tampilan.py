"""Komponen tampilan: gaya CSS, panel mushaf multi-ayat, dan pemutar audio qari berurutan."""
from __future__ import annotations

import html
import json
import re

# ---------------------------------------------------------------- palet
TINTA = "#17302B"      # teks utama, warna tinta mushaf
HIJAU = "#0E6B57"      # warna utama (sama dengan primaryColor di config.toml)
EMAS = "#B08A3E"       # bingkai mushaf & penanda nomor ayat
KERTAS = "#FBFCFA"     # latar panel ayat
PANEL = "#EEF4F1"      # latar sekunder
GARIS = "#D5E2DC"

STATUS = {  # warna teks, gaya garis, label
    "benar": ("#15803D", "none", "Benar"),
    "mirip": ("#B45309", "underline wavy", "Kurang tepat"),
    "salah": ("#B91C1C", "underline wavy", "Salah"),
    "terlewat": ("#7C8B96", "line-through", "Terlewat"),
}

_INDIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
_WJ = "\u2060"  # word joiner: penanda ayat tidak terpotong di akhir baris
PENANDA_RE = re.compile(r"^﴿\u2060?[٠-٩]+\u2060?﴾$")


def angka_arab(n: int) -> str:
    return str(n).translate(_INDIC)


def penanda(n: int) -> str:
    """Token penanda akhir ayat yang disisipkan di teks gabungan (diabaikan saat pencocokan)."""
    return f"﴿{_WJ}{angka_arab(n)}{_WJ}﴾"


def susun_teks(items: list[dict]) -> str:
    """Gabungkan beberapa ayat menjadi satu teks dengan penanda nomor ayat."""
    return " ".join(f"{a['arab']} {penanda(a['nomor'])}" for a in items)


def label_ayat(dari: int, sampai: int) -> str:
    return str(dari) if dari == sampai else f"{dari}–{sampai}"


# ---------------------------------------------------------------- CSS
CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Amiri+Quran&family=Amiri:wght@400;700&display=swap');

.block-container {{ padding-top: 3.6rem; padding-bottom: 3rem; max-width: 1080px; }}

/* kepala surah */
.surah-head {{ display:flex; align-items:flex-end; justify-content:space-between; gap:1rem;
  padding-bottom:.6rem; margin-bottom:.2rem; border-bottom:1px solid {GARIS}; }}
.surah-head h1 {{ font-size:1.65rem; font-weight:700; line-height:1.15; margin:0; padding:0; color:{TINTA}; }}
.surah-head p {{ margin:.25rem 0 0; color:#4B635C; font-size:.92rem; }}
.surah-head .ar {{ font-family:'Amiri Quran','Amiri',serif; font-size:2.1rem; line-height:1.4;
  color:{HIJAU}; direction:rtl; white-space:nowrap; }}

/* panel mushaf: bagian yang paling menonjol */
.mushaf {{ position:relative; background:{KERTAS}; border:1px solid {EMAS}; border-radius:6px;
  box-shadow: 0 0 0 4px {KERTAS}, 0 0 0 5px rgba(176,138,62,.55);
  margin:10px 5px 14px; max-height:min(50vh, 520px); overflow-y:auto; overscroll-behavior:contain;
  scrollbar-width:thin; scrollbar-color:rgba(176,138,62,.6) transparent; }}
.mushaf .teks {{ font-family:'Amiri Quran','Amiri',serif; direction:rtl; text-align:justify;
  text-align-last:center; color:{TINTA}; font-size:clamp(1.65rem, 1.2rem + 1.4vw, 2.35rem);
  line-height:2.35; padding:1.1rem 1.6rem; word-spacing:.05em; }}
.mushaf .baris {{ padding:.85rem 1.4rem 1rem; border-bottom:1px dashed rgba(176,138,62,.45); }}
.mushaf .baris:last-child {{ border-bottom:0; }}
.mushaf .baris .teks {{ padding:0; text-align:right; text-align-last:right; }}
.mushaf .lat {{ font-style:italic; color:#4B635C; font-size:.93rem; margin-top:.2rem; }}
.mushaf .terj {{ color:#2D4640; font-size:.95rem; line-height:1.55; margin-top:.25rem; max-width:72ch; }}
.mushaf .terj b {{ color:{HIJAU}; font-weight:600; margin-right:.35rem; }}

/* penanda nomor ayat: bintang segi delapan emas */
.no-ayat {{ position:relative; display:inline-grid; place-items:center; width:1.35em; height:1.35em;
  margin:0 .18em; vertical-align:-.12em; font-size:.78em; }}
.no-ayat::before, .no-ayat::after {{ content:""; position:absolute; inset:.16em; border:1.5px solid {EMAS};
  background:{KERTAS}; border-radius:2px; }}
.no-ayat::after {{ transform:rotate(45deg); }}
.no-ayat span {{ position:relative; z-index:1; font-family:'Amiri',serif; font-size:.6em; line-height:1;
  color:{TINTA}; font-weight:700; }}

/* kata hasil koreksi */
.kata {{ text-decoration-thickness:2px; text-underline-offset:.45em; text-decoration-skip-ink:auto; }}
.kata.terlewat {{ text-decoration-thickness:2px; opacity:.85; }}
.legenda {{ display:flex; flex-wrap:wrap; gap:.35rem 1rem; font-size:.84rem; color:#4B635C; margin:.1rem 0 .6rem; }}
.legenda i {{ display:inline-block; width:.7rem; height:.7rem; border-radius:3px; margin-right:.35rem;
  vertical-align:-.05rem; }}

/* kartu rekam */
.st-key-rekam {{ background:{PANEL}; border:1px solid {GARIS}; border-radius:12px; padding:.9rem 1rem 1rem; }}
.st-key-rekam [data-testid="stAudioInput"] {{ background:#fff; border-radius:10px; }}
.st-key-sinyal [data-testid="stElementContainer"] {{ height:auto !important; }}
.st-key-sinyal iframe {{ display:block; }}
.rekam-judul {{ font-weight:650; color:{TINTA}; margin:0 0 .15rem; font-size:1rem; }}
.rekam-ket {{ color:#4B635C; font-size:.88rem; margin:0; }}

/* ringkasan nilai */
.nilai {{ display:flex; flex-wrap:wrap; align-items:center; gap:1.2rem 2rem; padding:1rem 1.2rem;
  border:1px solid {GARIS}; border-left:4px solid {HIJAU}; border-radius:10px; background:#fff; margin:.4rem 0 .8rem; }}
.nilai .skor {{ font-size:2.6rem; font-weight:700; line-height:1; color:{HIJAU}; font-variant-numeric:tabular-nums; }}
.nilai .skor small {{ font-size:1rem; color:#4B635C; font-weight:500; }}
.nilai .predikat {{ font-weight:650; color:{TINTA}; font-size:1.05rem; }}
.nilai .sub {{ color:#4B635C; font-size:.88rem; }}
.nilai dl {{ display:flex; gap:1.6rem; margin:0; }}
.nilai dt {{ color:#4B635C; font-size:.8rem; }}
.nilai dd {{ margin:0; font-weight:650; font-size:1.15rem; color:{TINTA}; }}

/* kartu koreksi */
.huruf {{ font-family:'Amiri',serif; font-size:2.6rem; line-height:1.25; text-align:center; color:#9F2A1E;
  background:{KERTAS}; border:1px solid rgba(176,138,62,.6); border-radius:8px; padding:.2rem 0 .35rem; }}
.jenis {{ display:inline-block; font-size:.75rem; font-weight:600; color:{HIJAU}; background:{PANEL};
  border-radius:999px; padding:.1rem .55rem; margin-top:.35rem; }}
.arab {{ font-family:'Amiri Quran','Amiri',serif; font-size:1.55rem; direction:rtl; line-height:1.9; }}
.huruf-besar {{ font-family:'Amiri',serif; font-size:3.2rem; text-align:center; line-height:1.3; color:{HIJAU}; }}

/* sidebar */
.merek {{ display:flex; align-items:center; gap:.6rem; margin:-.6rem 0 .2rem; }}
.merek .logo {{ font-family:'Amiri',serif; font-size:1.9rem; line-height:1; color:#fff; background:{HIJAU};
  border-radius:10px; width:2.6rem; height:2.6rem; display:grid; place-items:center; padding-bottom:.25rem; }}
.merek b {{ font-size:1.15rem; color:{TINTA}; display:block; line-height:1.2; }}
.merek span {{ font-size:.8rem; color:#4B635C; }}

@media (max-width: 640px) {{
  .block-container {{ padding-top: 3.2rem; padding-left: .9rem; padding-right: .9rem; }}
  .surah-head h1 {{ font-size:1.35rem; }}
  .surah-head .ar {{ font-size:1.7rem; }}
  .mushaf {{ max-height:40vh; }}
  .surah-head {{ padding-bottom:.4rem; }}
  .mushaf .teks {{ padding:.8rem 1rem; line-height:2.2; }}
  .mushaf .baris {{ padding:.7rem 1rem .8rem; }}
  .nilai .skor {{ font-size:2.2rem; }}
}}
@media (prefers-reduced-motion: reduce) {{ * {{ scroll-behavior:auto !important; }} }}
</style>
"""


# ---------------------------------------------------------------- panel mushaf
def _token(word: str, status: str | None = None, heard: str = "") -> str:
    if PENANDA_RE.match(word):
        angka = word.strip("﴿﴾" + _WJ)
        return f'<span class="no-ayat" aria-label="akhir ayat {angka}"><span>{angka}</span></span>'
    if status in STATUS:
        warna, garis, label = STATUS[status]
        judul = label + (f" — terdengar: {heard}" if heard and status != "benar" else "")
        return (f'<span class="kata {status}" title="{html.escape(judul)}" '
                f'style="color:{warna};text-decoration:{garis}">{html.escape(word)}</span>')
    return html.escape(word)


def _per_ayat(tokens: list[tuple]) -> list[list[tuple]]:
    """Pecah daftar token menjadi kelompok per ayat (penanda ayat ikut di akhir kelompoknya)."""
    kelompok, kini = [], []
    for t in tokens:
        kini.append(t)
        if PENANDA_RE.match(t[0]):
            kelompok.append(kini)
            kini = []
    if kini:
        kelompok.append(kini)
    return kelompok


def render_mushaf(items: list[dict], results=None, dengan_terjemahan: bool = False) -> str:
    """HTML panel mushaf. `results` = hasil compare_words atas susun_teks(items) (opsional, untuk pewarnaan)."""
    if results is not None:
        tokens = [(r.word, r.status, r.heard) for r in results]
    else:
        tokens = [(w, None, "") for w in susun_teks(items).split()]

    if not dengan_terjemahan:
        isi = " ".join(_token(*t) for t in tokens)
        return f'<div class="mushaf" role="region" aria-label="Teks ayat"><div class="teks" lang="ar">{isi}</div></div>'

    baris = []
    for item, grup in zip(items, _per_ayat(tokens)):
        arab = " ".join(_token(*t) for t in grup)
        lat = f'<div class="lat">{html.escape(item["latin"])}</div>' if item.get("latin") else ""
        terj = (f'<div class="terj"><b>{item["nomor"]}</b>{html.escape(item["terjemahan"])}</div>'
                if item.get("terjemahan") else "")
        baris.append(f'<div class="baris"><div class="teks" lang="ar">{arab}</div>{lat}{terj}</div>')
    return f'<div class="mushaf" role="region" aria-label="Teks ayat">{"".join(baris)}</div>'


def render_legenda(results) -> str:
    bagian = []
    for st_, (warna, _, label) in STATUS.items():
        n = sum(1 for r in results if r.status == st_)
        bagian.append(f'<span><i style="background:{warna}"></i>{label} ({n})</span>')
    return f'<div class="legenda">{"".join(bagian)}</div>'


def render_kepala(nama: str, nama_arab: str, keterangan: str) -> str:
    return (f'<div class="surah-head"><div><h1>{html.escape(nama)}</h1><p>{html.escape(keterangan)}</p></div>'
            f'<div class="ar" lang="ar">{html.escape(nama_arab)}</div></div>')


def render_nilai(skor, predikat: str, kecocokan, catatan, sub: str) -> str:
    skor_txt = "—" if skor is None else f"{skor}<small>/100</small>"
    kec = "—" if kecocokan is None else f"{kecocokan}%"
    cat = "—" if catatan is None else str(catatan)
    return (f'<div class="nilai"><div><div class="skor">{skor_txt}</div></div>'
            f'<div style="flex:1;min-width:12rem"><div class="predikat">{html.escape(predikat)}</div>'
            f'<div class="sub">{html.escape(sub)}</div></div>'
            f'<dl><div><dt>Kecocokan kata</dt><dd>{kec}</dd></div>'
            f'<div><dt>Catatan koreksi</dt><dd>{cat}</dd></div></dl></div>')


# ---------------------------------------------------------------- pemutar audio qari
def render_pemutar(daftar: list[tuple[int, str]], qari: str) -> str:
    """Pemutar contoh bacaan yang memutar beberapa ayat berurutan. daftar = [(nomor_ayat, url), ...]."""
    data = json.dumps([{"n": n, "u": u} for n, u in daftar])
    return f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600&display=swap" rel="stylesheet">
<style>
 *{{box-sizing:border-box}} body{{margin:0;font-family:'Plus Jakarta Sans',system-ui,sans-serif;color:{TINTA}}}
 .p{{display:flex;align-items:center;gap:.6rem;padding:.45rem .6rem;border:1px solid {GARIS};border-radius:12px;background:#fff}}
 button{{border:0;background:none;cursor:pointer;color:{TINTA};width:36px;height:36px;border-radius:50%;
   display:grid;place-items:center;flex:none}}
 button:hover{{background:{PANEL}}} button:focus-visible{{outline:2px solid {HIJAU};outline-offset:2px}}
 button.main{{background:{HIJAU};color:#fff;width:40px;height:40px}} button.main:hover{{background:#0B5948}}
 button:disabled{{opacity:.35;cursor:default;background:none}}
 .info{{flex:1;min-width:0}} .t{{font-size:.86rem;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
 .s{{font-size:.75rem;color:#4B635C;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
 .bar{{height:4px;background:{PANEL};border-radius:4px;margin-top:.3rem;overflow:hidden}}
 .bar i{{display:block;height:100%;width:0;background:{EMAS}}}
 svg{{width:20px;height:20px;fill:currentColor}}
</style></head><body>
<div class="p">
 <button id="prev" aria-label="Ayat sebelumnya"><svg viewBox="0 0 24 24"><path d="M6 6h2v12H6zm3.5 6 8.5 6V6z"/></svg></button>
 <button id="play" class="main" aria-label="Putar"><svg id="ic" viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg></button>
 <button id="next" aria-label="Ayat berikutnya"><svg viewBox="0 0 24 24"><path d="M6 18l8.5-6L6 6zm10-12h2v12h-2z"/></svg></button>
 <div class="info"><div class="t" id="t"></div><div class="s">{html.escape(qari)}</div><div class="bar"><i id="bar"></i></div></div>
</div>
<audio id="a" preload="none"></audio>
<script>
const L={data}; let i=0; const a=document.getElementById('a'), ic=document.getElementById('ic');
const PLAY='<path d="M8 5v14l11-7z"/>', PAUSE='<path d="M6 5h4v14H6zm8 0h4v14h-4z"/>';
function show(){{ document.getElementById('t').textContent = L.length>1
  ? 'Contoh bacaan ayat '+L[i].n+' ('+(i+1)+' dari '+L.length+')' : 'Contoh bacaan ayat '+L[i].n;
  document.getElementById('prev').disabled=i===0; document.getElementById('next').disabled=i===L.length-1; }}
function load(k,play){{ i=k; a.src=L[i].u; show(); if(play) a.play(); }}
document.getElementById('play').onclick=()=>{{ if(!a.src) load(0,true); else if(a.paused) a.play(); else a.pause(); }};
document.getElementById('prev').onclick=()=>{{ if(i>0) load(i-1,true); }};
document.getElementById('next').onclick=()=>{{ if(i<L.length-1) load(i+1,true); }};
a.onplay=()=>{{ ic.innerHTML=PAUSE; document.getElementById('play').setAttribute('aria-label','Jeda'); }};
a.onpause=()=>{{ ic.innerHTML=PLAY; document.getElementById('play').setAttribute('aria-label','Putar'); }};
a.ontimeupdate=()=>{{ document.getElementById('bar').style.width=(a.duration?100*a.currentTime/a.duration:0)+'%'; }};
a.onended=()=>{{ if(i<L.length-1) load(i+1,true); else {{ ic.innerHTML=PLAY; }} }};
show();
</script></body></html>"""


# ---------------------------------------------------------------- indikator sinyal
# Ambang kualitas koneksi (median waktu balik, ms). Rekaman diunggah dari browser ke server
# setelah perekaman selesai, jadi koneksi pengguna menentukan lancar tidaknya pengiriman.
SINYAL_BAGUS_MS = 150
SINYAL_CUKUP_MS = 400

_SINYAL = r"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box} html,body{margin:0;background:transparent}
body{font-family:'Plus Jakarta Sans',system-ui,sans-serif;color:__TINTA__;-webkit-font-smoothing:antialiased}
.s{--w:#7C8B96;display:grid;grid-template-columns:auto 1fr auto;gap:.15rem .8rem;align-items:center;
  padding:.55rem .7rem .6rem;background:#fff;border:1px solid __GARIS__;border-left:4px solid var(--w);border-radius:10px;
  transition:border-color .25s ease}
.s[data-k="bagus"]{--w:#15803D} .s[data-k="cukup"]{--w:#B45309} .s[data-k="lemah"],.s[data-k="putus"]{--w:#B91C1C}
.bar{display:flex;align-items:flex-end;gap:3px;height:22px;grid-row:span 2}
.bar i{display:block;width:5px;border-radius:2px;background:#D5E2DC;transition:background-color .25s ease}
.bar i:nth-child(1){height:30%} .bar i:nth-child(2){height:55%} .bar i:nth-child(3){height:78%} .bar i:nth-child(4){height:100%}
.bar i.on{background:var(--w)}
.s[data-k="ukur"] .bar i{animation:pindai 1s ease-in-out infinite}
.s[data-k="ukur"] .bar i:nth-child(2){animation-delay:.12s} .s[data-k="ukur"] .bar i:nth-child(3){animation-delay:.24s}
.s[data-k="ukur"] .bar i:nth-child(4){animation-delay:.36s}
@keyframes pindai{0%,100%{background:#D5E2DC}50%{background:__HIJAU__}}
.atas{display:flex;flex-wrap:wrap;align-items:baseline;gap:.1rem .7rem;min-width:0}
.label{font-weight:700;font-size:.92rem;color:var(--w)}
.s[data-k="ukur"] .label{color:#4B635C}
.ms{font-size:.84rem;color:__TINTA__;font-variant-numeric:tabular-nums}
.ms b{font-weight:700}
.ms span{color:#4B635C}
.saran{grid-column:2;font-size:.82rem;line-height:1.45;color:#2D4640;margin:0}
button{grid-row:span 2;font:inherit;font-size:.8rem;font-weight:600;color:__HIJAU__;background:#fff;border:1px solid __GARIS__;
  border-radius:8px;padding:.35rem .6rem;cursor:pointer;display:inline-flex;align-items:center;gap:.3rem;white-space:nowrap;
  transition:border-color .15s ease,transform .15s ease}
button:hover{border-color:__HIJAU__} button:active{transform:scale(.97)}
button:focus-visible{outline:2px solid __HIJAU__;outline-offset:2px}
button:disabled{opacity:.5;cursor:default}
button svg{width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
@media (max-width:420px){.bar{grid-row:1;grid-column:1}.atas{grid-row:1;grid-column:2}button{grid-row:1;grid-column:3}.saran{grid-column:1/-1}.atas{flex-direction:column;gap:0}button{padding:.35rem .5rem}}
@media (prefers-reduced-motion:reduce){.s,.bar i,button{transition:none}.s[data-k="ukur"] .bar i{animation:none}}
</style></head><body>
<div class="s" id="s" data-k="ukur" role="status" aria-live="polite">
  <div class="bar" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
  <div class="atas"><span class="label" id="label">Mengukur sinyal…</span><span class="ms" id="ms"></span></div>
  <button type="button" id="ulang" aria-label="Ukur ulang kualitas sinyal" disabled>
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 4v5h-5"/></svg>Cek ulang</button>
  <p class="saran" id="saran">Memeriksa koneksi ke server sebelum Anda merekam.</p>
</div>
<script>
(function () {
  var BAGUS = __BAGUS__, CUKUP = __CUKUP__, SAMPEL = 6, BATAS = 3000, JEDA = 20000;
  var el = function (id) { return document.getElementById(id); };
  var kotak = el('s'), tombol = el('ulang'), sibuk = false, timer = 0, target = null;

  function muat() {
    try { var f = window.frameElement; if (!f) return; f.style.height = Math.ceil(document.body.getBoundingClientRect().height) + 'px';
      if (f.parentElement) f.parentElement.style.height = 'auto'; } catch (e) {}
  }
  // Alamat endpoint kesehatan server Streamlit, juga bila aplikasi berjalan di bawah sub-path.
  function kandidat() {
    var L; try { L = window.parent.location; } catch (e) { L = location; }
    var base = L.pathname.replace(/\/(latihan)?\/?$/, '');
    var c = [L.origin + base + '/_stcore/health', L.origin + '/_stcore/health'];
    return c.filter(function (u, i) { return c.indexOf(u) === i; });
  }
  function satu(url) {
    var ctl = new AbortController(), t = setTimeout(function () { ctl.abort(); }, BATAS), t0 = performance.now();
    return fetch(url + '?t=' + Date.now() + Math.random(), { cache: 'no-store', signal: ctl.signal, credentials: 'same-origin' })
      .then(function (r) { clearTimeout(t); if (!r.ok) throw new Error('HTTP ' + r.status); return r.text(); })
      .then(function () { return performance.now() - t0; })
      .catch(function (e) { clearTimeout(t); throw e; });
  }
  function cariTarget() {
    var c = kandidat(), i = 0;
    return new Promise(function (ok, gagal) {
      (function coba() {
        if (i >= c.length) { gagal(new Error('tidak terjangkau')); return; }
        var u = c[i++]; satu(u).then(function () { ok(u); }, coba);
      })();
    });
  }
  function median(a) { var b = a.slice().sort(function (x, y) { return x - y; }), m = b.length >> 1;
    return b.length % 2 ? b[m] : (b[m - 1] + b[m]) / 2; }
  function tampil(k, label, ms, saran, bar) {
    kotak.setAttribute('data-k', k); el('label').textContent = label; el('ms').innerHTML = ms; el('saran').textContent = saran;
    var i = kotak.querySelectorAll('.bar i');
    for (var j = 0; j < i.length; j++) i[j].classList.toggle('on', j < bar);
    muat();
  }
  function putus(alasan) {
    tampil('putus', 'Tidak terhubung', '', alasan + ' Periksa data seluler atau Wi-Fi, lalu tekan Cek ulang sebelum merekam.', 0);
  }
  function ukur() {
    if (sibuk) return; sibuk = true; tombol.disabled = true; clearTimeout(timer);
    tampil('ukur', 'Mengukur sinyal…', '', 'Memeriksa koneksi ke server sebelum Anda merekam.', 0);
    if (navigator.onLine === false) { putus('Perangkat sedang offline.'); return selesai(); }
    (target ? Promise.resolve(target) : cariTarget()).then(function (url) {
      target = url; var hasil = [], hilang = 0, n = 0;
      return new Promise(function (ok) {
        (function lagi() {
          if (n >= SAMPEL) { ok(); return; } n++;
          satu(url).then(function (ms) { hasil.push(ms); }, function () { hilang++; }).then(function () { setTimeout(lagi, 120); });
        })();
      }).then(function () {
        if (hasil.length > 1) hasil.shift(); // permintaan pertama ikut membuka koneksi, abaikan
        if (!hasil.length) { putus('Server tidak menjawab.'); return; }
        var rtt = Math.round(median(hasil)), jit = 0;
        for (var i = 1; i < hasil.length; i++) jit += Math.abs(hasil[i] - hasil[i - 1]);
        jit = Math.round(hasil.length > 1 ? jit / (hasil.length - 1) : 0);
        var loss = Math.round(hilang / SAMPEL * 100);
        var net = navigator.connection && navigator.connection.effectiveType ? ' <span>· ' + navigator.connection.effectiveType.toUpperCase() + '</span>' : '';
        var ms = '<b>' + rtt + ' ms</b> <span>· jitter ' + jit + ' ms' + (loss ? ' · ' + loss + '% gagal' : '') + '</span>' + net;
        if (rtt <= BAGUS && loss === 0 && jit <= BAGUS) {
          tampil('bagus', 'Sinyal bagus', ms, 'Silakan rekam. Rekaman akan terkirim dengan lancar.', rtt <= BAGUS / 2 ? 4 : 3);
        } else if (rtt <= CUKUP && loss <= 20) {
          tampil('cukup', 'Sinyal cukup', ms, 'Rekaman tetap bisa dikirim, tetapi mungkin lebih lama. Pakai rekaman pendek (beberapa ayat) agar lebih aman.', 2);
        } else {
          tampil('lemah', 'Sinyal lemah', ms, 'Sebaiknya cari sinyal yang lebih baik dulu, misalnya pindah ke dekat jendela atau Wi-Fi. Rekaman bisa gagal terkirim.', 1);
        }
      });
    }).catch(function () { putus('Server aplikasi tidak bisa dijangkau.'); }).then(selesai);
  }
  function selesai() { sibuk = false; tombol.disabled = false; timer = setTimeout(ukur, JEDA); }
  tombol.addEventListener('click', ukur);
  addEventListener('online', ukur); addEventListener('offline', function () { clearTimeout(timer); putus('Perangkat sedang offline.'); });
  document.addEventListener('visibilitychange', function () { if (!document.hidden && !sibuk) ukur(); else clearTimeout(timer); });
  addEventListener('resize', muat);
  ukur();
})();
</script></body></html>"""


def render_sinyal() -> str:
    """Indikator kualitas sinyal (ping ke server, jitter, kegagalan) untuk kartu rekam."""
    ganti = {"__TINTA__": TINTA, "__HIJAU__": HIJAU, "__GARIS__": GARIS,
             "__BAGUS__": str(SINYAL_BAGUS_MS), "__CUKUP__": str(SINYAL_CUKUP_MS)}
    isi = _SINYAL
    for k, v in ganti.items():
        isi = isi.replace(k, v)
    return isi
