"""Koreksi makhraj berbasis aturan (tanpa LLM): huruf tertukar → penjelasan dari data makhraj."""
from __future__ import annotations

from data.makhraj import info_huruf
from utils.ai_feedback import Feedback, Kesalahan
from utils.text_utils import letter_diffs

_NAMA_TAMBAHAN = {"ا": "alif/hamzah", "": "hilang"}


def find_letter_errors(results) -> list[dict]:
    """Dari hasil compare_words → daftar {kata, huruf, terdengar, status}."""
    errors = []
    for r in results:
        if r.status in ("mirip", "salah") and r.heard:
            for exp_c, heard_c in letter_diffs(r.word, r.heard):
                errors.append({"kata": r.word, "huruf": exp_c, "terdengar": heard_c, "status": r.status})
        elif r.status == "terlewat":
            errors.append({"kata": r.word, "huruf": "", "terdengar": "", "status": "terlewat"})
    return errors


def describe_errors(errors: list[dict]) -> str:
    """Ringkasan teks untuk dikirim ke LLM."""
    if not errors:
        return "tidak ada huruf yang tertukar"
    parts = []
    for e in errors:
        if e["status"] == "terlewat":
            parts.append(f"kata {e['kata']} tidak terbaca")
        else:
            heard = e["terdengar"] or "hilang"
            parts.append(f"kata {e['kata']}: huruf {e['huruf']} terdengar sebagai {heard}")
    return "; ".join(parts)


def build_feedback(results, errors: list[dict], skor_kata: int) -> Feedback:
    kesalahan = []
    for e in errors[:8]:
        if e["status"] == "terlewat":
            kesalahan.append(Kesalahan(
                kata=e["kata"], huruf="—", jenis="kata",
                deskripsi="Kata ini tidak terdengar dalam rekaman (terlewat atau kurang jelas).",
                makhraj_benar="Baca setiap kata dengan jelas dan tidak terburu-buru.",
                saran="Dengarkan contoh qari untuk kata ini, lalu ulangi pelan-pelan 3–5 kali."))
            continue
        ref = info_huruf(e["huruf"])
        heard = e["terdengar"]
        heard_txt = f"seperti {_NAMA_TAMBAHAN.get(heard, heard)}" if heard else "hilang / tidak jelas"
        kesalahan.append(Kesalahan(
            kata=e["kata"], huruf=e["huruf"], jenis="makhraj",
            deskripsi=f"Huruf {e['huruf']}{' (' + ref['nama'] + ')' if ref else ''} terdengar {heard_txt}.",
            makhraj_benar=ref["letak"] if ref else "-",
            saran=ref["tips"] if ref else "Ulangi kata ini mengikuti contoh qari."))

    if not results:
        return Feedback(audio_valid=False, transkripsi="", skor=0,
                        ringkasan="Tidak ada transkripsi untuk dinilai.", kesalahan=[], poin_baik=[],
                        saran_latihan=[])
    ringkasan = (f"Kecocokan bacaan {skor_kata}%. Ditemukan {len(kesalahan)} catatan dari perbandingan huruf."
                 if kesalahan else f"Kecocokan bacaan {skor_kata}%. Tidak ada huruf yang tertukar.")
    benar = sum(r.status == "benar" for r in results)
    return Feedback(
        audio_valid=skor_kata > 0, transkripsi=" ".join(r.heard for r in results if r.heard),
        skor=skor_kata, ringkasan=ringkasan + " (Koreksi otomatis berbasis aturan.)",
        kesalahan=kesalahan,
        poin_baik=[f"{benar} kata sudah terbaca dengan tepat"] if benar else [],
        saran_latihan=["Latih huruf yang tertukar secara terpisah dengan harakat fathah, kasrah, dhammah",
                       "Dengarkan contoh qari lalu rekam ulang dan bandingkan skornya"] if kesalahan else [],
    )
