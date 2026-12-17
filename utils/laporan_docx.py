"""Laporan hasil latihan tahsin dalam format Microsoft Word (.docx).

Dipakai oleh app.py untuk tombol "Unduh laporan (Word)". Masukannya adalah daftar *record*
(dict biasa) yang disimpan setiap kali pengguna menekan "Koreksi Bacaan":

    {
        "waktu": datetime, "surah_no": 1, "surah": "Al-Faatiha", "surah_arab": "سُورَةُ ٱلْفَاتِحَةِ",
        "ayat": 2, "arab": "...", "latin": "...", "terjemahan": "...", "metode": "Groq ...",
        "whisper": "...", "skor_kata": 87, "feedback": Feedback.model_dump() | None,
        "kata": [{"word": "...", "status": "benar", "heard": "..."}], "extra": [...], "error": "..." | None,
    }
"""
from __future__ import annotations

import io
from collections import Counter
from datetime import datetime

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from data.makhraj import info_huruf

# ---------------------------------------------------------------- gaya
FONT_LATIN = "Calibri"
FONT_JUDUL = "Cambria"
# Font Arab: tersedia di Windows & Microsoft Office. Bila tidak ada, Word memakai font pengganti.
FONT_ARAB = "Traditional Arabic"

HIJAU_TUA = "0F5132"
HIJAU = "047857"
HIJAU_MUDA = "ECFDF5"
EMAS = "B08D57"
ABU = "6B7280"
ABU_GARIS = "D1D5DB"
ZEBRA = "F6F8F7"

STATUS_WARNA = {
    "benar": ("16A34A", "Benar"),
    "mirip": ("D97706", "Kurang tepat"),
    "salah": ("DC2626", "Salah"),
    "terlewat": ("6B7280", "Terlewat"),
}

JENIS_LABEL = {"makhraj": "Makhraj", "sifat": "Sifat huruf", "harakat": "Harakat", "mad": "Mad",
               "tajwid": "Tajwid", "kata": "Kata"}

SKALA = [  # (batas bawah, predikat, keterangan)
    (90, "Mumtaz", "Istimewa — makhraj & tajwid sangat fasih"),
    (80, "Jayyid Jiddan", "Sangat baik — sedikit catatan kecil"),
    (70, "Jayyid", "Baik — beberapa huruf perlu dirapikan"),
    (60, "Maqbul", "Cukup — perlu latihan rutin pada huruf yang dicatat"),
    (0, "Perlu Bimbingan", "Disarankan talaqqi intensif bersama pembimbing"),
]

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September",
         "Oktober", "November", "Desember"]
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Ahad"]

BASMALAH = "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ"


# ---------------------------------------------------------------- utilitas nilai
def nilai(rec: dict) -> int | None:
    """Nilai utama satu ayat: skor AI bila ada, jika tidak kecocokan kata."""
    fb = rec.get("feedback")
    if fb is not None:
        return fb.get("skor")
    return rec.get("skor_kata")


def predikat(skor: float | None) -> str:
    if skor is None:
        return "—"
    for batas, nama, _ in SKALA:
        if skor >= batas:
            return nama
    return SKALA[-1][1]


def tanggal_id(dt: datetime, dengan_hari: bool = False) -> str:
    teks = f"{dt.day} {BULAN[dt.month - 1]} {dt.year}"
    return f"{HARI[dt.weekday()]}, {teks}" if dengan_hari else teks


def _jam(dt: datetime) -> str:
    zona = dt.tzname() if dt.tzinfo else None
    return f"{dt:%H.%M}" + (f" {zona}" if zona else "")


def _rata(values) -> float | None:
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def _kesalahan(rec: dict) -> list[dict]:
    fb = rec.get("feedback")
    return list(fb.get("kesalahan") or []) if fb else []


# ---------------------------------------------------------------- utilitas XML
# Urutan elemen menurut skema OOXML: Word menolak berkas bila urutannya salah.
_URUTAN = {
    "w:pPr": "pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd "
             "tabs suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi "
             "adjustRightInd snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc "
             "textDirection textAlignment textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange",
    "w:rPr": "rStyle rFonts b bCs i iCs caps smallCaps strike dstrike outline shadow emboss imprint noProof "
             "snapToGrid vanish webHidden color spacing w kern position sz szCs highlight u effect bdr shd "
             "fitText vertAlign rtl cs em lang eastAsianLayout specVanish oMath",
    "w:tcPr": "cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar textDirection tcFitText vAlign "
              "hideMark",
    "w:tblPr": "tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc "
               "tblCellSpacing tblInd tblBorders shd tblLayout tblCellMar tblLook",
    "w:tblBorders": "top left start bottom right end insideH insideV",
    "w:tcBorders": "top left start bottom right end insideH insideV tl2br tr2bl",
    "w:pBdr": "top left bottom right between bar",
    "w:tblCellMar": "top left start bottom right end",
}
_URUTAN = {qn(k): [f"w:{t}" for t in v.split()] for k, v in _URUTAN.items()}


def _set(el, tag: str, **attrs):
    child = el.find(qn(tag))
    if child is None:
        child = OxmlElement(tag)
        urutan = _URUTAN.get(el.tag)
        sesudah = {qn(t) for t in urutan[urutan.index(tag) + 1:]} if urutan and tag in urutan else set()
        pos = next((i for i, c in enumerate(el) if c.tag in sesudah), None)
        if pos is None:
            el.append(child)
        else:
            el.insert(pos, child)
    for k, v in attrs.items():
        child.set(qn(k), str(v))
    return child


def _shade(cell, fill: str):
    _set(cell._tc.get_or_add_tcPr(), "w:shd", **{"w:val": "clear", "w:color": "auto", "w:fill": fill})


def _cell_borders(cell, **sides):
    """sides: top/bottom/left/right = (warna, ukuran) atau None untuk tanpa garis."""
    tcPr = cell._tc.get_or_add_tcPr()
    borders = _set(tcPr, "w:tcBorders")
    for side, spec in sides.items():
        if spec is None:
            _set(borders, f"w:{side}", **{"w:val": "nil"})
        else:
            color, size = spec
            _set(borders, f"w:{side}", **{"w:val": "single", "w:sz": size, "w:space": 0, "w:color": color})


def _table_borders(table, color: str = ABU_GARIS, size: int = 4, inside: bool = True):
    tblPr = table._tbl.tblPr
    borders = _set(tblPr, "w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        if side.startswith("inside") and not inside:
            _set(borders, f"w:{side}", **{"w:val": "nil"})
        else:
            _set(borders, f"w:{side}", **{"w:val": "single", "w:sz": size, "w:space": 0, "w:color": color})


def _no_borders(table):
    tblPr = table._tbl.tblPr
    borders = _set(tblPr, "w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        _set(borders, f"w:{side}", **{"w:val": "nil"})


def _cell_margins(table, top=80, bottom=80, left=110, right=110):
    mar = _set(table._tbl.tblPr, "w:tblCellMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        _set(mar, f"w:{side}", **{"w:w": val, "w:type": "dxa"})


def _repeat_header(row):
    _set(row._tr.get_or_add_trPr(), "w:tblHeader", **{"w:val": "true"})


def _cant_split(row):
    _set(row._tr.get_or_add_trPr(), "w:cantSplit", **{"w:val": "true"})


def _widths(table, widths_cm):
    """Lebar kolom tetap: diisi di tblGrid, tblW, dan setiap sel agar Word & LibreOffice konsisten."""
    table.autofit = False
    for col, w in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), widths_cm):
        col.set(qn("w:w"), str(int(Cm(w).twips)))
    _set(table._tbl.tblPr, "w:tblW", **{"w:w": int(Cm(sum(widths_cm)).twips), "w:type": "dxa"})
    _set(table._tbl.tblPr, "w:tblLayout", **{"w:type": "fixed"})
    for row in table.rows:
        for cell, w in zip(row.cells, widths_cm):
            cell.width = Cm(w)


def _para_border_bottom(paragraph, color: str = EMAS, size: int = 12, space: int = 4):
    pPr = paragraph._p.get_or_add_pPr()
    pbdr = _set(pPr, "w:pBdr")
    _set(pbdr, "w:bottom", **{"w:val": "single", "w:sz": size, "w:space": space, "w:color": color})


def _keep_with_next(paragraph):
    paragraph.paragraph_format.keep_with_next = True


def _field(paragraph, instr: str, size: float = 8, color: str = ABU):
    run = paragraph.add_run()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), instr)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    _set(rpr, "w:color", **{"w:val": color})
    _set(rpr, "w:sz", **{"w:val": int(size * 2)})
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    run._r.addnext(fld)


# ---------------------------------------------------------------- utilitas teks
def _run(paragraph, text: str, size: float | None = None, bold: bool = False, italic: bool = False,
         color: str | None = None, font: str | None = None):
    run = paragraph.add_run(text)
    if size:
        run.font.size = Pt(size)
    run.bold = bold or None
    run.italic = italic or None
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    if font:
        run.font.name = font
    return run


def _arab(paragraph, text: str, size: float = 20, color: str | None = None, bold: bool = False,
          strike: bool = False, highlight: str | None = None):
    """Run teks Arab (kanan-ke-kiri) dengan font Arab dan ukuran complex-script."""
    run = paragraph.add_run(text)
    rPr = run._r.get_or_add_rPr()
    _set(rPr, "w:rFonts", **{"w:ascii": FONT_ARAB, "w:hAnsi": FONT_ARAB, "w:cs": FONT_ARAB, "w:hint": "cs"})
    if bold:
        _set(rPr, "w:b")
        _set(rPr, "w:bCs")
    if strike:
        _set(rPr, "w:strike")
    if color:
        _set(rPr, "w:color", **{"w:val": color})
    _set(rPr, "w:sz", **{"w:val": int(size * 2)})
    _set(rPr, "w:szCs", **{"w:val": int(size * 2)})
    if highlight:
        _set(rPr, "w:shd", **{"w:val": "clear", "w:color": "auto", "w:fill": highlight})
    _set(rPr, "w:rtl")
    return run


def _rtl_paragraph(paragraph):
    _set(paragraph._p.get_or_add_pPr(), "w:bidi")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER


def _cell_text(cell, text: str, size: float = 9.5, bold: bool = False, color: str | None = None,
               align=WD_ALIGN_PARAGRAPH.LEFT, italic: bool = False):
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_after = Pt(0)
    _run(p, text, size=size, bold=bold, color=color, italic=italic)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    return p


def _cell_arab(cell, text: str, size: float = 16, color: str | None = None, bold: bool = False):
    p = cell.paragraphs[0]
    _rtl_paragraph(p)
    p.paragraph_format.space_after = Pt(0)
    _arab(p, text, size=size, color=color, bold=bold)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    return p


def _heading(doc, text: str, level: int = 1):
    p = doc.add_heading(level=level)
    p.paragraph_format.space_before = Pt(16 if level == 1 else 10)
    p.paragraph_format.space_after = Pt(6)
    if level == 1:
        _run(p, text.upper(), size=12.5, bold=True, color=HIJAU_TUA, font=FONT_JUDUL)
        _para_border_bottom(p, color=HIJAU, size=6, space=2)
    else:
        _run(p, text, size=11.5, bold=True, color=HIJAU, font=FONT_JUDUL)
    _keep_with_next(p)
    return p


def _label(doc, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    _run(p, text, size=9.5, bold=True, color=HIJAU_TUA)
    _keep_with_next(p)
    return p


def _bullets(doc, items, size: float = 10):
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(1)
        _run(p, str(it), size=size)


def _header_row(table, labels, fill: str = HIJAU_TUA):
    row = table.rows[0]
    _repeat_header(row)
    for cell, label in zip(row.cells, labels):
        _shade(cell, fill)
        _cell_text(cell, label, size=9, bold=True, color="FFFFFF", align=WD_ALIGN_PARAGRAPH.CENTER)


# ---------------------------------------------------------------- bagian dokumen
def _setup(doc, nomor: str):
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin, sec.bottom_margin = Cm(2), Cm(2)
    sec.header_distance = sec.footer_distance = Cm(1)
    sec.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = FONT_LATIN
    normal.font.size = Pt(10.5)
    rpr = normal.element.get_or_add_rPr()
    _set(rpr, "w:rFonts", **{"w:ascii": FONT_LATIN, "w:hAnsi": FONT_LATIN, "w:eastAsia": FONT_LATIN,
                             "w:cs": FONT_ARAB})
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.15

    # header halaman 2 dst.
    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    _run(hp, "Laporan Latihan Tahsin Al-Qur'an", size=8.5, color=HIJAU, bold=True)
    _run(hp, f"     ·     No. {nomor}", size=8.5, color=ABU)
    _para_border_bottom(hp, color=ABU_GARIS, size=4, space=4)

    for footer in (sec.footer, sec.first_page_footer):
        fp = footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _run(fp, "Tahsin AI — Koreksi Makharijul Huruf   ·   Halaman ", size=8, color=ABU)
        _field(fp, "PAGE")
        _run(fp, " dari ", size=8, color=ABU)
        _field(fp, "NUMPAGES")


def _kop(doc, nomor: str, tanggal: datetime):
    p = doc.add_paragraph()
    _rtl_paragraph(p)
    p.paragraph_format.space_after = Pt(2)
    _arab(p, BASMALAH, size=22, color=HIJAU_TUA)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(0)
    _run(p, "LAPORAN HASIL LATIHAN", size=18, bold=True, color=HIJAU_TUA, font=FONT_JUDUL)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    _run(p, "TAHSIN AL-QUR'AN", size=18, bold=True, color=HIJAU_TUA, font=FONT_JUDUL)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    _run(p, "Koreksi Makharijul Huruf, Sifat Huruf, Harakat & Tajwid", size=11, italic=True, color=HIJAU)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    _run(p, f"Nomor: {nomor}   ·   {tanggal_id(tanggal, dengan_hari=True)}", size=9, color=ABU)
    _para_border_bottom(p, color=EMAS, size=18, space=8)


def _identitas(doc, identitas: dict, records: list[dict], dibuat: datetime):
    _heading(doc, "A. Identitas Peserta")
    waktu = [r["waktu"] for r in records if isinstance(r.get("waktu"), datetime)]
    if waktu:
        awal, akhir = min(waktu), max(waktu)
        jam = _jam(awal) if f"{awal:%H%M}" == f"{akhir:%H%M}" else f"{awal:%H.%M}–{_jam(akhir)}"
        periode = (f"{tanggal_id(awal, True)}, pukul {jam}"
                   if awal.date() == akhir.date()
                   else f"{tanggal_id(awal)} s.d. {tanggal_id(akhir)}")
    else:
        periode = tanggal_id(dibuat, True)
    surah = sorted({(r["surah_no"], r["surah"]) for r in records})
    metode = sorted({r.get("metode") or "-" for r in records})
    baris = [
        ("Nama Peserta", identitas.get("nama") or "………………………………………"),
        *([("Nomor Induk", identitas["nis"])] if identitas.get("nis") else []),
        ("Kelas / Halaqah", identitas.get("kelas") or "………………………………………"),
        ("Pembimbing / Ustadz(ah)", identitas.get("pembimbing") or "………………………………………"),
        ("Lembaga", identitas.get("lembaga") or "—"),
        ("Waktu Latihan", periode),
        ("Materi", ", ".join(f"QS {n}. {nama}" for n, nama in surah)),
        ("Metode Penilaian", "; ".join(metode)),
    ]
    t = doc.add_table(rows=len(baris), cols=3)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _no_borders(t)
    _cell_margins(t, top=30, bottom=30)
    for row, (k, v) in zip(t.rows, baris):
        _cell_text(row.cells[0], k, size=10, color=ABU)
        _cell_text(row.cells[1], ":", size=10, color=ABU)
        _cell_text(row.cells[2], v, size=10, bold=k == "Nama Peserta")
        _cell_borders(row.cells[2], bottom=(ABU_GARIS, 2))
    _widths(t, [4.6, 0.4, 11.6])


def _ringkasan(doc, records: list[dict]):
    _heading(doc, "B. Ringkasan Hasil")
    nilai_all = [nilai(r) for r in records]
    rata = _rata(nilai_all)
    rata_kata = _rata(r.get("skor_kata") for r in records)
    total_err = sum(len(_kesalahan(r)) for r in records)

    tiles = [
        (str(len(records)), "Ayat dilatih"),
        (f"{rata:.0f}" if rata is not None else "—", "Rata-rata nilai (0–100)"),
        (f"{rata_kata:.0f}%" if rata_kata is not None else "—", "Kecocokan kata"),
        (str(total_err), "Catatan koreksi"),
    ]
    t = doc.add_table(rows=1, cols=4)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _no_borders(t)
    _cell_margins(t, top=120, bottom=120)
    for cell, (angka, label) in zip(t.rows[0].cells, tiles):
        _shade(cell, HIJAU_MUDA)
        _cell_borders(cell, top=(HIJAU, 18), left=("FFFFFF", 24), right=("FFFFFF", 24))
        p = _cell_text(cell, angka, size=22, bold=True, color=HIJAU_TUA, align=WD_ALIGN_PARAGRAPH.CENTER)
        p.runs[0].font.name = FONT_JUDUL
        p2 = cell.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_after = Pt(0)
        _run(p2, label, size=8.5, color=ABU)
    _widths(t, [4.15] * 4)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    _run(p, "Predikat keseluruhan:  ", size=11, color=ABU)
    _run(p, predikat(rata).upper(), size=13, bold=True, color=HIJAU_TUA, font=FONT_JUDUL)
    ket = next((k for b, n, k in SKALA if n == predikat(rata)), "")
    if ket:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _run(p, ket, size=9.5, italic=True, color=ABU)


def _rekap(doc, records: list[dict]):
    _heading(doc, "C. Rekapitulasi per Ayat")
    kolom = ["No", "Surah : Ayat", "Waktu", "Nilai", "Kecocokan Kata", "Catatan", "Predikat"]
    t = doc.add_table(rows=1, cols=len(kolom))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _table_borders(t)
    _cell_margins(t, top=60, bottom=60, left=80, right=80)
    _header_row(t, kolom)
    for i, r in enumerate(records, 1):
        row = t.add_row()
        _cant_split(row)
        n = nilai(r)
        sk = r.get("skor_kata")
        waktu = r["waktu"].strftime("%H.%M") if isinstance(r.get("waktu"), datetime) else str(r.get("waktu", ""))
        vals = [str(i), f"QS {r['surah']} : {r['ayat']}", waktu, "—" if n is None else str(n),
                "—" if sk is None else f"{sk}%", str(len(_kesalahan(r))), predikat(n)]
        for j, (cell, v) in enumerate(zip(row.cells, vals)):
            _cell_text(cell, v, size=9.5, bold=j == 6,
                       color=HIJAU_TUA if j == 6 else None,
                       align=WD_ALIGN_PARAGRAPH.LEFT if j == 1 else WD_ALIGN_PARAGRAPH.CENTER)
            if i % 2 == 0:
                _shade(cell, ZEBRA)
    _widths(t, [1.0, 4.6, 1.6, 1.6, 2.6, 1.8, 3.4])


def _huruf_bermasalah(doc, records: list[dict]):
    _heading(doc, "D. Huruf yang Perlu Diperbaiki")
    hitung: Counter = Counter()
    jenis: dict[str, set] = {}
    for r in records:
        for k in _kesalahan(r):
            ref = info_huruf(k.get("huruf", ""))
            if not ref:
                continue
            hitung[ref["huruf"]] += 1
            jenis.setdefault(ref["huruf"], set()).add(JENIS_LABEL.get(k.get("jenis", ""), k.get("jenis", "")))
    if not hitung:
        p = doc.add_paragraph()
        _run(p, "Alhamdulillah, tidak ada huruf hijaiyah yang tercatat bermasalah pada latihan ini.",
             italic=True, color=ABU)
        return

    p = doc.add_paragraph()
    _keep_with_next(p)
    _run(p, "Daftar huruf yang paling sering dikoreksi beserta letak makhraj yang benar, "
            "diurutkan dari yang paling sering muncul.", size=9.5, color=ABU)
    kolom = ["Huruf", "Nama", "Frekuensi", "Letak Makhraj yang Benar", "Tips Latihan"]
    t = doc.add_table(rows=1, cols=len(kolom))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _table_borders(t)
    _cell_margins(t)
    _header_row(t, kolom)
    for i, (h, n) in enumerate(hitung.most_common(), 1):
        ref = info_huruf(h)
        row = t.add_row()
        _cant_split(row)
        _cell_arab(row.cells[0], ref["huruf"], size=24, color=HIJAU_TUA)
        _cell_text(row.cells[1], ref["nama"], size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        p = row.cells[1].add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        _run(p, ref["kelompok"], size=8, color=ABU)
        _cell_text(row.cells[2], f"{n}×", size=10, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
        p = row.cells[2].add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        _run(p, ", ".join(sorted(jenis[h])), size=8, color=ABU)
        _cell_text(row.cells[3], ref["letak"], size=9)
        _cell_text(row.cells[4], ref["tips"], size=9)
        if ref["tertukar"]:
            p = row.cells[4].add_paragraph()
            p.paragraph_format.space_after = Pt(0)
            _run(p, "Sering tertukar dengan: ", size=8, color=ABU)
            _arab(p, ref["tertukar"], size=11, color=ABU)
        if i % 2 == 0:
            for c in row.cells:
                _shade(c, ZEBRA)
    _widths(t, [1.6, 2.4, 2.0, 5.0, 5.6])


def _rincian_ayat(doc, i: int, r: dict):
    fb = r.get("feedback")
    n = nilai(r)
    judul = f"{i}. QS {r['surah']} ({r['surah_no']}) : {r['ayat']}"
    _heading(doc, judul, level=2)

    meta = doc.add_paragraph()
    meta.paragraph_format.space_after = Pt(4)
    _keep_with_next(meta)
    waktu = r["waktu"] if isinstance(r.get("waktu"), datetime) else None
    if waktu:
        _run(meta, f"{tanggal_id(waktu, True)}, pukul {_jam(waktu)}   ·   ", size=9, color=ABU)
    _run(meta, "Nilai: ", size=9, color=ABU)
    _run(meta, "—" if n is None else f"{n}/100", size=9, bold=True, color=HIJAU_TUA)
    _run(meta, "   ·   Kecocokan kata: ", size=9, color=ABU)
    sk = r.get("skor_kata")
    _run(meta, "—" if sk is None else f"{sk}%", size=9, bold=True, color=HIJAU_TUA)
    _run(meta, "   ·   Predikat: ", size=9, color=ABU)
    _run(meta, predikat(n), size=9, bold=True, color=HIJAU_TUA)

    # kotak ayat
    box = doc.add_table(rows=1, cols=1)
    box.alignment = WD_TABLE_ALIGNMENT.CENTER
    _table_borders(box, color="A7D7C5", size=6)
    _cell_margins(box, top=140, bottom=140, left=200, right=200)
    cell = box.rows[0].cells[0]
    _shade(cell, HIJAU_MUDA)
    p = cell.paragraphs[0]
    _rtl_paragraph(p)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.5
    _arab(p, r["arab"], size=22)
    if r.get("latin"):
        p = cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        _run(p, r["latin"], size=9.5, italic=True, color=ABU)
    if r.get("terjemahan"):
        p = cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        _run(p, f"“{r['terjemahan']}”", size=9.5, color="374151")
    _cant_split(box.rows[0])
    for bp in cell.paragraphs:
        _keep_with_next(bp)
    _widths(box, [16.6])

    if r.get("error"):
        _label(doc, "Catatan sistem")
        p = doc.add_paragraph()
        _run(p, r["error"], size=9.5, italic=True, color="B91C1C")

    # pencocokan kata
    kata = [k for k in (r.get("kata") or []) if k.get("status") in STATUS_WARNA or k.get("status") == "tanda"]
    if kata:
        _label(doc, "Hasil pencocokan kata")
        p = doc.add_paragraph()
        _rtl_paragraph(p)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.4
        for k in kata:
            warna = STATUS_WARNA.get(k["status"], ("1F2937", ""))[0]
            _arab(p, k["word"], size=18, color=warna, strike=k["status"] == "terlewat")
            _arab(p, " ", size=18)
        leg = doc.add_paragraph()
        leg.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for st, (warna, label) in STATUS_WARNA.items():
            jumlah = sum(1 for k in kata if k["status"] == st)
            _run(leg, "■ ", size=9, color=warna)
            _run(leg, f"{label} ({jumlah})      ", size=8.5, color=ABU)
        if r.get("extra"):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            _run(p, "Kata tambahan yang terdengar: ", size=8.5, color=ABU)
            _arab(p, " ".join(r["extra"]), size=12, color=ABU)

    transkripsi = (fb or {}).get("transkripsi") or r.get("whisper")
    if transkripsi:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        _run(p, "Transkripsi bacaan: ", size=9, bold=True, color=ABU)
        _arab(p, transkripsi, size=13, color="374151")

    if not fb:
        return

    # ringkasan penilai
    _label(doc, "Penilaian")
    t = doc.add_table(rows=1, cols=1)
    _no_borders(t)
    _cell_margins(t, top=90, bottom=90, left=160, right=160)
    c = t.rows[0].cells[0]
    _shade(c, "F9FAFB")
    _cell_borders(c, left=(EMAS if fb.get("audio_valid", True) else "DC2626", 24))
    if not fb.get("audio_valid", True):
        _cell_text(c, "Audio kurang jelas atau tidak sesuai ayat. ", size=10, bold=True, color="B91C1C")
        _run(c.paragraphs[0], fb.get("ringkasan") or "", size=10)
    else:
        _cell_text(c, fb.get("ringkasan") or "-", size=10)
    _widths(t, [16.6])

    kesalahan = fb.get("kesalahan") or []
    if fb.get("audio_valid", True):
        if kesalahan:
            _label(doc, f"Koreksi makhraj & tajwid ({len(kesalahan)} catatan)")
            kolom = ["No", "Kata", "Huruf", "Jenis", "Koreksi", "Saran Latihan"]
            t = doc.add_table(rows=1, cols=len(kolom))
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            _table_borders(t)
            _cell_margins(t, top=60, bottom=60, left=80, right=80)
            _header_row(t, kolom, fill=HIJAU)
            for j, k in enumerate(kesalahan, 1):
                row = t.add_row()
                _cant_split(row)
                _cell_text(row.cells[0], str(j), size=9, align=WD_ALIGN_PARAGRAPH.CENTER)
                _cell_arab(row.cells[1], k.get("kata", ""), size=15)
                _cell_arab(row.cells[2], k.get("huruf", ""), size=18, color="B91C1C", bold=True)
                _cell_text(row.cells[3], JENIS_LABEL.get(k.get("jenis", ""), k.get("jenis", "").capitalize()),
                           size=9, align=WD_ALIGN_PARAGRAPH.CENTER)
                cp = _cell_text(row.cells[4], k.get("deskripsi", ""), size=9)
                cp.paragraph_format.space_after = Pt(3)
                p = row.cells[4].add_paragraph()
                p.paragraph_format.space_after = Pt(0)
                _run(p, "Makhraj benar: ", size=8.5, bold=True, color=HIJAU)
                _run(p, k.get("makhraj_benar", ""), size=8.5)
                _cell_text(row.cells[5], k.get("saran", ""), size=9)
                if j % 2 == 0:
                    for c in row.cells:
                        _shade(c, ZEBRA)
            _widths(t, [0.9, 2.6, 1.4, 1.8, 5.4, 4.5])
        else:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            _run(p, "✓ ", bold=True, color="16A34A")
            _run(p, "Masyaa Allah, tidak ditemukan kesalahan makhraj yang berarti pada ayat ini.",
                 size=10, color="166534")

    if fb.get("poin_baik"):
        _label(doc, "Yang sudah baik")
        _bullets(doc, fb["poin_baik"], size=9.5)
    if fb.get("saran_latihan"):
        _label(doc, "Saran latihan")
        _bullets(doc, fb["saran_latihan"], size=9.5)


def _kesimpulan(doc, records: list[dict], catatan: str):
    _heading(doc, "F. Kesimpulan & Rekomendasi")
    rata = _rata(nilai(r) for r in records)
    hitung: Counter = Counter()
    for r in records:
        for k in _kesalahan(r):
            ref = info_huruf(k.get("huruf", ""))
            if ref:
                hitung[f"{ref['huruf']} ({ref['nama']})"] += 1

    poin = []
    if rata is not None:
        poin.append(f"Dari {len(records)} ayat yang dilatih, rata-rata nilai bacaan adalah {rata:.0f}/100 "
                    f"dengan predikat {predikat(rata)}.")
    if hitung:
        top = ", ".join(f"{h} {n}×" for h, n in hitung.most_common(3))
        poin.append(f"Huruf yang paling perlu mendapat perhatian: {top}. Latih huruf tersebut secara "
                    "terpisah dengan harakat fathah, kasrah, dan dhammah, lalu dalam kata.")
    ulang = [r for r in records if (nilai(r) or 0) < 70]
    if ulang:
        daftar = ", ".join(f"QS {r['surah']}:{r['ayat']}" for r in ulang[:6])
        poin.append(f"Ayat yang disarankan untuk diulang: {daftar}.")
    elif records:
        poin.append("Seluruh ayat telah mencapai nilai minimal Jayyid (≥ 70). Lanjutkan ke ayat berikutnya "
                    "sambil menjaga kualitas makhraj dan tajwid.")
    poin.append("Dengarkan contoh qari untuk setiap ayat, tirukan perlahan, lalu rekam ulang untuk "
                "membandingkan perkembangan nilai.")
    _bullets(doc, poin)

    _label(doc, "Catatan Pembimbing")
    t = doc.add_table(rows=1, cols=1)
    _table_borders(t, color=ABU_GARIS, size=4)
    _cell_margins(t, top=100, bottom=100, left=160, right=160)
    c = t.rows[0].cells[0]
    _cant_split(t.rows[0])
    if catatan and catatan.strip():
        first = True
        for line in catatan.strip().splitlines():
            p = c.paragraphs[0] if first else c.add_paragraph()
            first = False
            p.paragraph_format.space_after = Pt(2)
            _run(p, line, size=10)
    else:
        for n in range(4):
            p = c.paragraphs[0] if n == 0 else c.add_paragraph()
            p.paragraph_format.space_after = Pt(10)
            _run(p, " ", size=10)
            _para_border_bottom(p, color=ABU_GARIS, size=4, space=1)
    _widths(t, [16.6])


def _skala(doc):
    _label(doc, "Keterangan skala nilai")
    t = doc.add_table(rows=1, cols=3)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _table_borders(t)
    _cell_margins(t, top=40, bottom=40)
    _header_row(t, ["Rentang Nilai", "Predikat", "Keterangan"], fill=HIJAU)
    atas = 100
    for batas, nama, ket in SKALA:
        row = t.add_row()
        _cell_text(row.cells[0], f"{batas} – {atas}", size=9, align=WD_ALIGN_PARAGRAPH.CENTER)
        _cell_text(row.cells[1], nama, size=9, bold=True, color=HIJAU_TUA, align=WD_ALIGN_PARAGRAPH.CENTER)
        _cell_text(row.cells[2], ket, size=9)
        atas = batas - 1
    _widths(t, [3.0, 3.6, 10.0])


def _tanda_tangan(doc, identitas: dict, dibuat: datetime):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(18)
    _keep_with_next(p)
    t = doc.add_table(rows=4, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _no_borders(t)
    tempat = identitas.get("tempat") or "……………………"
    _cell_text(t.rows[0].cells[1], f"{tempat}, {tanggal_id(dibuat)}", size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    _cell_text(t.rows[1].cells[0], "Peserta,", size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    _cell_text(t.rows[1].cells[1], "Pembimbing / Ustadz(ah),", size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    t.rows[2].height = Cm(2.2)
    for cell, nama in ((t.rows[3].cells[0], identitas.get("nama")),
                       (t.rows[3].cells[1], identitas.get("pembimbing"))):
        _cell_text(cell, nama or "(…………………………………)", size=10, bold=bool(nama),
                   align=WD_ALIGN_PARAGRAPH.CENTER)
        if nama:
            cell.paragraphs[0].runs[0].underline = True
    for row in t.rows:
        _cant_split(row)
        for c in row.cells:
            c.paragraphs[0].paragraph_format.keep_with_next = True
    _widths(t, [8.3, 8.3])


def _penutup(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(18)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p, "Laporan ini dibuat otomatis oleh Tahsin AI sebagai alat bantu belajar. Koreksi AI dapat keliru; "
            "tetaplah talaqqi (belajar langsung) kepada guru Al-Qur'an yang bersanad.",
         size=8, italic=True, color=ABU)


# ---------------------------------------------------------------- API publik
def buat_laporan(records: list[dict], identitas: dict | None = None, catatan: str = "",
                 dibuat: datetime | None = None) -> bytes:
    """Bangun dokumen Word laporan latihan tahsin dan kembalikan isinya (bytes .docx)."""
    if not records:
        raise ValueError("Belum ada data latihan untuk dibuatkan laporan.")
    identitas = identitas or {}
    if dibuat is None:  # ikut zona waktu data latihan (mis. WIB) bila ada
        tz = next((r["waktu"].tzinfo for r in records if isinstance(r.get("waktu"), datetime)), None)
        dibuat = datetime.now(tz)
    nomor = f"TAHSIN/{dibuat:%Y%m%d}/{dibuat:%H%M%S}"

    doc = Document()
    doc.core_properties.title = "Laporan Hasil Latihan Tahsin Al-Qur'an"
    doc.core_properties.subject = "Koreksi makharijul huruf & tajwid"
    doc.core_properties.author = identitas.get("nama") or "Tahsin AI"
    doc.core_properties.comments = "Dibuat dengan Tahsin AI"

    _setup(doc, nomor)
    _kop(doc, nomor, dibuat)
    _identitas(doc, identitas, records, dibuat)
    _ringkasan(doc, records)
    _rekap(doc, records)
    _huruf_bermasalah(doc, records)

    _heading(doc, "E. Rincian Koreksi per Ayat").paragraph_format.page_break_before = True
    for i, r in enumerate(records, 1):
        _rincian_ayat(doc, i, r)

    _kesimpulan(doc, records, catatan)
    _skala(doc)
    _tanda_tangan(doc, identitas, dibuat)
    _penutup(doc)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def nama_file(identitas: dict | None = None, dibuat: datetime | None = None) -> str:
    dibuat = dibuat or datetime.now()
    nama = "".join(c if c.isalnum() else "_" for c in (identitas or {}).get("nama", "")).strip("_")
    return f"Laporan_Tahsin_{nama + '_' if nama else ''}{dibuat:%Y-%m-%d_%H%M}.docx"
