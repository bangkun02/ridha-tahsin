"""Efek interaktif untuk halaman pembuka (beranda).

st.html membuang <script>, jadi JavaScript dijalankan dari iframe komponen. Iframe Streamlit
bersifat same-origin (sandbox allow-same-origin + srcdoc), sehingga skrip bisa menghias halaman
induk: latar huruf hijaiyah 3D dengan parallax, kartu yang miring mengikuti kursor, animasi muncul
saat digulir, dan angka yang menghitung naik. Bila akses ke halaman induk gagal, halaman tetap
tampil normal tanpa efek. Semua gerak dimatikan bila pengguna memilih "kurangi gerakan".
"""
from __future__ import annotations

import json

from data.makhraj import HURUF
from utils.tampilan import EMAS, GARIS, HIJAU, KERTAS, PANEL, TINTA

HIJAIYAH = "ا ب ت ث ج ح خ د ذ ر ز س ش ص ض ط ظ ع غ ف ق ك ل م ن ه و ء ي".split()

# ---------------------------------------------------------------- mesin efek (iframe tersembunyi)
EFEK = r"""<!doctype html><html><head><meta charset="utf-8"></head><body><script>
(function () {
  var W, D;
  try { W = window.parent; D = W.document; if (!D || W === window) return; } catch (e) { return; }
  if (W.__lpFx) { try { W.__lpFx.stop(); } catch (e) {} }

  var HURUF = %(huruf)s;
  var reduce = W.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var halus = W.matchMedia('(hover: hover) and (pointer: fine)').matches;
  var root = D.documentElement;
  var main = D.querySelector('[data-testid="stMain"]') || D.scrollingElement;
  var hidup = true, raf = 0, timer = 0, io = null, mo = null;
  root.classList.add('lp-fx');

  // ---------- latar: huruf hijaiyah & bintang segi delapan di ruang 3D
  var cv = D.createElement('canvas');
  cv.className = 'lp-langit'; cv.setAttribute('aria-hidden', 'true');
  var wadah = D.querySelector('[data-testid="stAppViewContainer"]') || D.body;
  wadah.insertBefore(cv, wadah.firstChild);
  var ctx = cv.getContext('2d');
  var w = 0, h = 0;
  function ukur() {
    var dpr = Math.min(W.devicePixelRatio || 1, 1.5);
    w = W.innerWidth; h = W.innerHeight;
    cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    cv.style.width = w + 'px'; cv.style.height = h + 'px';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  ukur();
  function acak(a, b) { return a + Math.random() * (b - a); }
  var N = w < 700 ? 22 : 46, titik = [];
  for (var i = 0; i < N; i++) {
    titik.push({ x: acak(-1.35, 1.35), y: acak(-1.15, 1.15), z: acak(-1, 1),
      ch: i %% 6 === 5 ? null : HURUF[(i * 7) %% HURUF.length], putar: acak(0, 6.28), laju: acak(-1, 1) });
  }
  var th = 0, mx = 0, my = 0, tmx = 0, tmy = 0, px = -999, py = -999, akhir = 0;

  function bintang(s, a) {
    ctx.strokeStyle = 'rgba(176,138,62,' + a + ')'; ctx.lineWidth = 1.2;
    ctx.strokeRect(-s / 2, -s / 2, s, s);
    ctx.rotate(Math.PI / 4); ctx.strokeRect(-s / 2, -s / 2, s, s);
  }

  function gambar(t) {
    var dt = Math.min(50, t - akhir || 16); akhir = t;
    if (!reduce) { th += dt * 0.000045; mx += (tmx - mx) * 0.06; my += (tmy - my) * 0.06; }
    var sc = main ? main.scrollTop : 0;
    var redup = Math.max(0.35, 1 - sc / (h * 1.8));
    ctx.clearRect(0, 0, w, h);
    var a = th + mx * 0.35, ca = Math.cos(a), sa = Math.sin(a);
    var b = my * 0.22, cb = Math.cos(b), sb = Math.sin(b);
    var hasil = [];
    for (var i = 0; i < titik.length; i++) {
      var p = titik[i];
      var x1 = p.x * ca - p.z * sa, z1 = p.x * sa + p.z * ca;
      var y1 = p.y * cb - z1 * sb, z2 = p.y * sb + z1 * cb;
      var persp = 2.4 / (z2 + 3.2), dekat = Math.max(0, Math.min(1, (1.7 - z2) / 3.4));
      var sx = w / 2 + x1 * persp * w * 0.42;
      var bentang = h * 1.7;
      var sy = h / 2 + y1 * persp * h * 0.55 - sc * (0.1 + 0.45 * dekat);
      sy = ((sy + h * 0.35) %% bentang + bentang) %% bentang - h * 0.35;
      hasil.push([z2, p, sx, sy, persp, dekat]);
    }
    hasil.sort(function (u, v) { return v[0] - u[0]; });
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (var j = 0; j < hasil.length; j++) {
      var r = hasil[j], p2 = r[1], sx2 = r[2], sy2 = r[3], dk = r[5];
      var al = (0.05 + 0.14 * dk) * redup;
      var d = Math.hypot(sx2 - px, sy2 - py);
      if (d < 170) al += (1 - d / 170) * 0.3 * redup;
      var uk = 14 + 40 * dk * r[4] * 0.75;
      ctx.save(); ctx.translate(sx2, sy2);
      if (p2.ch) {
        ctx.font = uk + "px 'Amiri Quran', Amiri, serif";
        ctx.fillStyle = dk > 0.55 ? 'rgba(14,107,87,' + al.toFixed(3) + ')' : 'rgba(176,138,62,' + al.toFixed(3) + ')';
        ctx.fillText(p2.ch, 0, 0);
      } else {
        if (!reduce) p2.putar += dt * 0.0007 * p2.laju;
        ctx.scale(Math.cos(p2.putar), 1); ctx.rotate(p2.putar * 0.3);
        bintang(uk * 0.55, Math.min(0.6, al * 1.3).toFixed(3));
      }
      ctx.restore();
    }
  }

  // ---------- parallax elemen & bayangan bilah atas
  function gulir() {
    var sc = main ? main.scrollTop : 0;
    root.classList.toggle('lp-gulir', sc > 8);
    if (reduce) return;
    var el = D.querySelectorAll('[data-lp-px]');
    for (var i = 0; i < el.length; i++) {
      el[i].style.transform = 'translate3d(0,' + (sc * parseFloat(el[i].getAttribute('data-lp-px'))).toFixed(1) + 'px,0)';
    }
    var pen = D.querySelector('.st-key-lp_penutup');
    if (pen) {
      var rc = pen.getBoundingClientRect();
      pen.style.setProperty('--py', ((rc.top - h / 2) * -0.12).toFixed(1) + 'px');
    }
  }

  function putaran(t) {
    if (!hidup) return;
    if (!D.querySelector('.lp-merek')) { stop(); return; }
    gambar(t); gulir();
    raf = W.requestAnimationFrame(putaran);
  }

  // ---------- kartu 3D yang miring mengikuti kursor
  var miring = null;
  function lepas() {
    if (!miring) return;
    miring.style.transform = ''; miring.style.setProperty('--go', '0'); miring = null;
  }
  function gerak(e) {
    tmx = e.clientX / w * 2 - 1; tmy = e.clientY / h * 2 - 1; px = e.clientX; py = e.clientY;
    if (!halus || reduce) return;
    var k = e.target && e.target.closest ? e.target.closest('.st-key-lp_pratinjau, .lp-miring') : null;
    if (k !== miring) lepas();
    if (!k) return;
    miring = k;
    var rc = k.getBoundingClientRect();
    var nx = (e.clientX - rc.left) / rc.width - 0.5, ny = (e.clientY - rc.top) / rc.height - 0.5;
    var kuat = k.classList.contains('lp-miring') ? 10 : 6;
    k.style.transform = 'perspective(1100px) rotateX(' + (-ny * kuat).toFixed(2) + 'deg) rotateY(' +
      (nx * kuat).toFixed(2) + 'deg) translateZ(0)';
    k.style.setProperty('--gx', ((nx + 0.5) * 100).toFixed(1) + '%%');
    k.style.setProperty('--gy', ((ny + 0.5) * 100).toFixed(1) + '%%');
    k.style.setProperty('--go', '1');
  }
  D.addEventListener('pointermove', gerak, { passive: true });
  D.addEventListener('pointerleave', lepas);
  W.addEventListener('resize', ukur);

  // ---------- muncul saat digulir & angka menghitung naik
  var PILIH = '.lp-bagian > h2, .lp-bagian > p, .lp-langkah li, .lp-fitur > div, .lp-adab li, ' +
              '.lp-stat, .st-key-lp_peta, .lp-penutup';
  function hitung(el) {
    var n = parseInt(el.getAttribute('data-n'), 10), mulai = null;
    if (reduce || !n) { el.textContent = n.toLocaleString('id-ID'); return; }
    function langkah(t) {
      if (!mulai) mulai = t;
      var k = Math.min(1, (t - mulai) / 1400), e2 = 1 - Math.pow(1 - k, 4);
      el.textContent = Math.round(n * e2).toLocaleString('id-ID');
      if (k < 1 && hidup) W.requestAnimationFrame(langkah);
    }
    W.requestAnimationFrame(langkah);
  }
  function masuk(entri) {
    entri.forEach(function (en) {
      if (!en.isIntersecting) return;
      var el = en.target; el.classList.add('lp-in'); io.unobserve(el);
      var a = el.querySelectorAll('.lp-angka[data-n]');
      for (var i = 0; i < a.length; i++) hitung(a[i]);
    });
  }
  function siapkan() {
    var el = D.querySelectorAll(PILIH);
    for (var i = 0; i < el.length; i++) {
      var x = el[i];
      if (x.classList.contains('lp-muncul')) continue;
      var sib = x.parentElement ? Array.prototype.indexOf.call(x.parentElement.children, x) : 0;
      x.style.setProperty('--d', Math.min(sib, 5) * 80 + 'ms');
      x.classList.add('lp-muncul');
      if (reduce) { x.classList.add('lp-in'); var a = x.querySelectorAll('.lp-angka[data-n]');
        for (var j = 0; j < a.length; j++) hitung(a[j]); }
      else io.observe(x);
    }
  }
  if (!reduce) io = new W.IntersectionObserver(masuk, { threshold: 0.12, rootMargin: '0px 0px -6%% 0px' });
  siapkan();
  mo = new W.MutationObserver(function () { clearTimeout(timer); timer = setTimeout(siapkan, 60); });
  if (main) mo.observe(main, { childList: true, subtree: true });

  function stop() {
    hidup = false; W.cancelAnimationFrame(raf); clearTimeout(timer);
    D.removeEventListener('pointermove', gerak); D.removeEventListener('pointerleave', lepas);
    W.removeEventListener('resize', ukur);
    if (io) io.disconnect(); if (mo) mo.disconnect();
    if (cv.parentNode) cv.parentNode.removeChild(cv);
    root.classList.remove('lp-fx', 'lp-gulir');
    var m = D.querySelectorAll('.lp-muncul');
    for (var i = 0; i < m.length; i++) m[i].classList.remove('lp-muncul', 'lp-in');
    if (W.__lpFx && W.__lpFx.stop === stop) W.__lpFx = null;
  }
  W.__lpFx = { stop: stop };
  window.addEventListener('pagehide', stop);
  if (reduce) { gambar(0); gulir(); } else raf = W.requestAnimationFrame(putaran);
})();
</script></body></html>"""


def skrip_efek() -> str:
    return EFEK % {"huruf": json.dumps(HIJAIYAH, ensure_ascii=False)}


# ---------------------------------------------------------------- peta makhraj 3D
# Koordinat titik pada skema kepala (menghadap kiri, viewBox 0 0 420 440).
TITIK = {
    "jauf": (204, 254, "Al-Jauf", "Rongga mulut dan tenggorokan"),
    "aqsha": (266, 372, "Aqshal halq", "Pangkal tenggorokan"),
    "wustha": (266, 326, "Wasthul halq", "Tengah tenggorokan"),
    "adna": (268, 282, "Adnal halq", "Ujung tenggorokan"),
    "qaf": (262, 236, "Pangkal lidah", "Paling belakang, dengan langit-langit lunak"),
    "kaf": (244, 226, "Pangkal lidah", "Sedikit di depan makhraj ق"),
    "tengah": (198, 216, "Tengah lidah", "Dengan langit-langit atas"),
    "tepi": (222, 238, "Tepi lidah", "Dengan gigi geraham atas"),
    "gusi": (150, 214, "Ujung lidah", "Dengan gusi gigi seri atas"),
    "pangkal_gigi": (137, 217, "Ujung lidah", "Dengan pangkal gigi seri atas"),
    "ujung_gigi": (125, 222, "Ujung lidah", "Dengan ujung gigi seri atas"),
    "gigi_bawah": (131, 234, "Ujung lidah", "Dekat gigi seri bawah"),
    "fa": (116, 226, "Bibir bawah", "Bagian dalam bibir bawah dengan ujung gigi seri atas"),
    "bibir": (105, 232, "Kedua bibir", "Asy-Syafatain"),
    "khaisyum": (188, 186, "Al-Khaisyum", "Pangkal hidung, tempat dengung"),
}
LETAK_HURUF = {
    "ء": "aqsha", "ه": "aqsha", "ع": "wustha", "ح": "wustha", "غ": "adna", "خ": "adna",
    "ق": "qaf", "ك": "kaf", "ج": "tengah", "ش": "tengah", "ي": "tengah", "ض": "tepi",
    "ل": "gusi", "ن": "gusi", "ر": "gusi", "ت": "pangkal_gigi", "د": "pangkal_gigi", "ط": "pangkal_gigi",
    "ث": "ujung_gigi", "ذ": "ujung_gigi", "ظ": "ujung_gigi", "س": "gigi_bawah", "ز": "gigi_bawah",
    "ص": "gigi_bawah", "ف": "fa", "ب": "bibir", "م": "bibir", "و": "bibir", "ا": "jauf",
}

PETA = r"""<!doctype html><html lang="id"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Amiri+Quran&family=Amiri:wght@400;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box} html,body{margin:0;background:transparent}
body{font-family:'Plus Jakarta Sans',system-ui,sans-serif;color:%(tinta)s;-webkit-font-smoothing:antialiased}
.peta{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:28px;align-items:center;padding:6px 4px 10px}
.panggung{perspective:1100px;display:grid;place-items:center;min-height:380px;position:relative}
.panggung::before{content:"";position:absolute;inset:6%% 4%%;border-radius:50%%;
  background:radial-gradient(closest-side,rgba(14,107,87,.10),rgba(176,138,62,.06) 60%%,transparent);}
.kepala{position:relative;width:min(100%%,400px);aspect-ratio:420/440;transform-style:preserve-3d;
  transition:transform .6s cubic-bezier(.23,1,.32,1);will-change:transform}
.kepala.goyang{animation:goyang 9s ease-in-out infinite}
@keyframes goyang{0%%,100%%{transform:rotateY(-9deg) rotateX(3deg)}50%%{transform:rotateY(9deg) rotateX(-2deg)}}
.lapis{position:absolute;inset:0;width:100%%;height:100%%;overflow:visible}
.l1{transform:translateZ(-14px)} .l2{transform:translateZ(0)} .l3{transform:translateZ(8px)} .l4{transform:translateZ(22px)}
.garis{fill:none;stroke:%(tinta)s;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.halus{fill:none;stroke:rgba(23,48,43,.35);stroke-width:1.4;stroke-dasharray:3 4}
.lidah{fill:rgba(176,138,62,.18);stroke:%(emas)s;stroke-width:1.6}
.hidung{fill:rgba(14,107,87,.07);stroke:rgba(14,107,87,.45);stroke-width:1.2}
.gigi{fill:#fff;stroke:rgba(23,48,43,.55);stroke-width:1.2}
.tt circle.inti{fill:%(hijau)s;transition:transform .35s cubic-bezier(.23,1,.32,1),fill .2s ease;transform-box:fill-box;transform-origin:center}
.tt circle.cincin{fill:none;stroke:%(emas)s;stroke-width:2;opacity:0;transform-box:fill-box;transform-origin:center}
.tt.aktif circle.inti{fill:#B91C1C;transform:scale(1.55)}
.tt.aktif circle.cincin{animation:denyut 1.6s cubic-bezier(.23,1,.32,1) infinite}
.tt.grup circle.inti{fill:%(emas)s;transform:scale(1.2)}
@keyframes denyut{0%%{opacity:.9;transform:scale(1)}100%%{opacity:0;transform:scale(3.2)}}
.label{font-size:12px;font-weight:600;fill:%(tinta)s;paint-order:stroke;stroke:#fff;stroke-width:4px;stroke-linejoin:round}
.kanan h3{margin:0 0 4px;font-size:15px;font-weight:600;color:#4B635C}
.huruf{display:grid;grid-template-columns:repeat(10,1fr);gap:6px;margin:0 0 16px;direction:rtl}
.huruf button{font-family:'Amiri',serif;font-size:22px;line-height:1;height:42px;border-radius:9px;cursor:pointer;
  border:1px solid %(garis)s;background:#fff;color:%(tinta)s;transition:transform .15s ease,background-color .15s ease,border-color .15s ease}
.huruf button:active{transform:scale(.94)}
.huruf button[aria-pressed="true"]{background:%(hijau)s;border-color:%(hijau)s;color:#fff}
.huruf button:focus-visible{outline:2px solid %(hijau)s;outline-offset:2px}
@media (hover:hover) and (pointer:fine){.huruf button:hover{border-color:%(hijau)s;transform:translateY(-2px)}
  .huruf button[aria-pressed="true"]:hover{transform:none}}
.kartu{border:1px solid %(garis)s;border-radius:14px;background:#fff;padding:16px 18px;display:grid;
  grid-template-columns:84px 1fr;gap:16px;align-items:start;box-shadow:0 18px 40px -28px rgba(23,48,43,.45)}
.besar{font-family:'Amiri',serif;font-size:56px;line-height:1.15;text-align:center;color:%(hijau)s;background:%(kertas)s;
  border:1px solid rgba(176,138,62,.6);border-radius:10px;padding:2px 0 10px}
.nama{font-size:18px;font-weight:700;margin:0}
.kel{display:inline-block;font-size:12px;font-weight:600;color:%(hijau)s;background:%(panel)s;border-radius:999px;padding:2px 9px;margin:4px 0 8px}
.kartu p{margin:0 0 6px;font-size:14px;line-height:1.55;color:#2D4640}
.kartu p b{color:%(tinta)s}
.isi.ganti{animation:ganti .32s cubic-bezier(.23,1,.32,1)}
@keyframes ganti{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.ar{font-family:'Amiri',serif;font-size:17px}
@media (max-width:720px){.peta{grid-template-columns:1fr;gap:12px}.panggung{min-height:0}
  .kepala{width:min(100%%,330px)} .huruf{grid-template-columns:repeat(8,1fr)} .huruf button{height:40px;font-size:21px}
  .kartu{grid-template-columns:64px 1fr;padding:14px} .besar{font-size:44px}}
@media (prefers-reduced-motion: reduce){.kepala.goyang{animation:none}.kepala{transition:none}
  .tt.aktif circle.cincin{animation:none;opacity:.8}.isi.ganti{animation:none}.huruf button{transition:none}}
</style></head><body>
<div class="peta">
  <div class="panggung" id="panggung" aria-hidden="true">
    <div class="kepala goyang" id="kepala">
      <svg class="lapis l1" viewBox="0 0 420 440">
        <path class="halus" d="M262 28 C340 30 388 90 386 160 C384 220 360 262 330 286 C318 296 316 320 318 340 L322 430"/>
      </svg>
      <svg class="lapis l2" viewBox="0 0 420 440">
        <path class="garis" d="M262 28 C190 24 140 60 132 118 C130 135 124 146 112 160 L96 186 C94 192 100 196 108 196
          C116 197 118 200 116 206 C104 210 102 218 110 224 C104 228 104 236 112 240 C116 252 118 262 124 274
          C130 292 150 300 178 300 C200 300 210 306 214 322 L220 430"/>
        <path class="hidung" d="M118 182 C150 168 200 166 250 176 C262 180 268 190 262 198 C230 196 170 198 120 198 Z"/>
        <path class="garis" style="stroke-width:1.6" d="M122 212 C160 202 210 200 248 204 C262 206 272 214 278 228"/>
        <path class="garis" style="stroke-width:1.6" d="M278 228 C286 262 284 300 282 340 L280 430"/>
        <path class="garis" style="stroke-width:1.6;opacity:.6" d="M262 266 C262 300 252 322 250 342 L248 430"/>
        <rect class="gigi" x="117" y="206" width="9" height="9" rx="2"/>
        <rect class="gigi" x="119" y="230" width="9" height="9" rx="2"/>
      </svg>
      <svg class="lapis l3" viewBox="0 0 420 440">
        <path class="lidah" d="M130 234 C150 218 196 212 232 220 C256 226 266 242 262 264 C258 284 248 300 236 308 L204 308 C192 282 162 252 130 238 Z"/>
      </svg>
      <svg class="lapis l4" viewBox="0 0 420 440" id="titik"></svg>
    </div>
  </div>
  <div class="kanan">
    <h3 id="judul-huruf">Pilih huruf untuk melihat makhrajnya</h3>
    <div class="huruf" role="group" aria-labelledby="judul-huruf" id="tombol"></div>
    <div class="kartu" aria-live="polite">
      <div class="besar" id="besar" lang="ar"></div>
      <div class="isi" id="isi"></div>
    </div>
  </div>
</div>
<script>
var DATA = %(data)s, TITIK = %(titik)s, LETAK = %(letak)s, URUT = %(urut)s;
var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
var halus = matchMedia('(hover: hover) and (pointer: fine)').matches;
var NS = 'http://www.w3.org/2000/svg', svg = document.getElementById('titik'), el = {};
Object.keys(TITIK).forEach(function (k) {
  var t = TITIK[k], g = document.createElementNS(NS, 'g'); g.setAttribute('class', 'tt'); g.dataset.k = k;
  var c2 = document.createElementNS(NS, 'circle'); c2.setAttribute('class', 'cincin'); c2.setAttribute('cx', t[0]); c2.setAttribute('cy', t[1]); c2.setAttribute('r', 5);
  var c1 = document.createElementNS(NS, 'circle'); c1.setAttribute('class', 'inti'); c1.setAttribute('cx', t[0]); c1.setAttribute('cy', t[1]); c1.setAttribute('r', 4);
  g.appendChild(c2); g.appendChild(c1); svg.appendChild(g); el[k] = g;
});
var label = document.createElementNS(NS, 'text'); label.setAttribute('class', 'label'); svg.appendChild(label);
function esc(s) { var d = document.createElement('div'); d.textContent = s; return d.innerHTML; }
function pilih(h, awal) {
  var d = DATA[h], k = LETAK[h], t = TITIK[k];
  Array.prototype.forEach.call(document.querySelectorAll('#tombol button'), function (b) {
    b.setAttribute('aria-pressed', b.dataset.h === h ? 'true' : 'false'); });
  Object.keys(el).forEach(function (x) {
    el[x].classList.toggle('aktif', x === k);
    el[x].classList.toggle('grup', x !== k && TITIK[x][2] === t[2] && x !== 'jauf');
  });
  var kanan = t[0] > 200;
  label.textContent = t[2]; label.setAttribute('x', kanan ? t[0] + 12 : t[0] - 12);
  label.setAttribute('y', t[1] - 10); label.setAttribute('text-anchor', kanan ? 'start' : 'end');
  document.getElementById('besar').textContent = h;
  var isi = document.getElementById('isi');
  isi.innerHTML = '<p class="nama">' + esc(d.nama) + '</p><span class="kel">' + esc(d.kelompok) + ' · ' + esc(t[2]) + '</span>' +
    '<p><b>Letak:</b> ' + esc(d.letak) + '</p><p><b>Sifat:</b> ' + esc(d.sifat) + '</p><p><b>Latihan:</b> ' + esc(d.tips) + '</p>' +
    (d.tertukar ? '<p><b>Sering tertukar dengan</b> <span class="ar" lang="ar">' + esc(d.tertukar) + '</span></p>' : '');
  if (!awal && !reduce) { isi.classList.remove('ganti'); void isi.offsetWidth; isi.classList.add('ganti'); }
  muat();
}
var wadah = document.getElementById('tombol');
URUT.forEach(function (h) {
  var b = document.createElement('button'); b.type = 'button'; b.textContent = h; b.dataset.h = h; b.lang = 'ar';
  b.setAttribute('aria-label', DATA[h].nama); b.addEventListener('click', function () { pilih(h); }); wadah.appendChild(b);
});
// kepala 3D: mengikuti kursor, kembali bergoyang pelan saat kursor pergi
var kep = document.getElementById('kepala'), pg = document.getElementById('panggung');
if (halus && !reduce) {
  pg.addEventListener('pointermove', function (e) {
    var r = pg.getBoundingClientRect(), nx = (e.clientX - r.left) / r.width - .5, ny = (e.clientY - r.top) / r.height - .5;
    kep.classList.remove('goyang');
    kep.style.transform = 'rotateY(' + (nx * 34).toFixed(1) + 'deg) rotateX(' + (-ny * 22).toFixed(1) + 'deg)';
  });
  pg.addEventListener('pointerleave', function () { kep.style.transform = ''; kep.classList.add('goyang'); });
}
if (reduce) kep.classList.remove('goyang');
function muat() {
  try { var f = window.frameElement; if (!f) return;
    f.style.height = Math.ceil(document.body.getBoundingClientRect().height) + 'px';
    if (f.parentElement) f.parentElement.style.height = 'auto'; } catch (e) {}
}
addEventListener('resize', muat); if (document.fonts) document.fonts.ready.then(muat);
pilih('ح', true); setTimeout(muat, 300);
</script></body></html>"""


def peta_makhraj() -> str:
    data = {h: {"nama": v[0], "kelompok": v[1], "letak": v[2], "sifat": v[3], "tips": v[4], "tertukar": v[5]}
            for h, v in HURUF.items()}
    warna = dict(tinta=TINTA, hijau=HIJAU, emas=EMAS, garis=GARIS, kertas=KERTAS, panel=PANEL)
    return PETA % dict(
        warna,
        data=json.dumps(data, ensure_ascii=False),
        titik=json.dumps(TITIK, ensure_ascii=False),
        letak=json.dumps(LETAK_HURUF, ensure_ascii=False),
        urut=json.dumps(HIJAIYAH, ensure_ascii=False),
    )
