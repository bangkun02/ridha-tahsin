"""Normalisasi teks Arab & perbandingan kata per kata antara ayat dan hasil transkripsi."""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

# Harakat, tanda waqaf, huruf kecil Utsmani, tatwil
_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")
_NON_ARABIC = re.compile(r"[^ء-ي\s]")

_CHAR_MAP = str.maketrans({
    "ٱ": "ا",  # alif wasla -> alif
    "أ": "ا",  # أ
    "إ": "ا",  # إ
    "آ": "ا",  # آ
    "ى": "ي",  # ى -> ي
    "ة": "ه",  # ة -> ه
    "ؤ": "ء",  # ؤ -> ء
    "ئ": "ء",  # ئ -> ء
})

BASMALA_NORM = ["بسم", "الله", "الرحمن", "الرحيم"]


def normalize_word(word: str) -> str:
    w = _DIACRITICS.sub("", word)
    w = w.translate(_CHAR_MAP)
    w = _NON_ARABIC.sub("", w)
    return w.strip()


def match_key(word: str) -> str:
    """Kunci pembanding: tanpa alif, agar beda ejaan Utsmani/imla'i (العلمين/العالمين) tetap cocok."""
    return word.replace("\u0627", "")


def normalize_text(text: str) -> list[str]:
    return [w for w in (normalize_word(t) for t in text.split()) if w]


def strip_basmala(text: str) -> str:
    """Hapus basmalah di awal ayat 1 (API Utsmani menyertakannya di awal surah)."""
    words = text.split()
    norm = [normalize_word(w) for w in words[:4]]
    if norm == BASMALA_NORM and len(words) > 4:
        return " ".join(words[4:])
    return text


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


@dataclass
class WordResult:
    word: str            # kata asli (teks Utsmani)
    status: str          # "benar" | "mirip" | "salah" | "terlewat" | "tanda"
    heard: str = ""      # kata yang terdengar dari transkripsi


def compare_words(expected_text: str, heard_text: str, fuzzy: float = 0.6):
    """Bandingkan ayat dengan transkripsi.

    Return (list[WordResult], extra_words, score 0-100).
    """
    orig_words = expected_text.split()
    exp_idx, exp_norm = [], []
    for i, w in enumerate(orig_words):
        n = normalize_word(w)
        if n:
            exp_idx.append(i)
            exp_norm.append(n)

    heard_norm = normalize_text(heard_text or "")
    results = [WordResult(w, "tanda") for w in orig_words]
    extras: list[str] = []

    exp_key = [match_key(w) for w in exp_norm]
    heard_key = [match_key(w) for w in heard_norm]
    sm = SequenceMatcher(None, exp_key, heard_key, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                r = results[exp_idx[i1 + k]]
                r.status, r.heard = "benar", heard_norm[j1 + k]
        elif tag == "delete":
            for k in range(i1, i2):
                results[exp_idx[k]].status = "terlewat"
        elif tag == "insert":
            extras.extend(heard_norm[j1:j2])
        else:  # replace
            exp_block, heard_block = list(range(i1, i2)), list(range(j1, j2))
            for n, k in enumerate(exp_block):
                r = results[exp_idx[k]]
                if n < len(heard_block):
                    h = heard_norm[heard_block[n]]
                    r.heard = h
                    if exp_key[k] == heard_key[heard_block[n]]:
                        r.status = "benar"
                    else:
                        sim = _similar(exp_key[k], heard_key[heard_block[n]])
                        r.status = "mirip" if sim >= fuzzy else "salah"
                else:
                    r.status = "terlewat"
            if len(heard_block) > len(exp_block):
                extras.extend(heard_norm[j] for j in heard_block[len(exp_block):])

    counted = [r for r in results if r.status != "tanda"]
    if not counted:
        return results, extras, 0
    points = sum(1.0 if r.status == "benar" else 0.5 if r.status == "mirip" else 0 for r in counted)
    penalty = min(len(extras) * 0.5, points)
    score = round(100 * max(points - penalty, 0) / len(counted))
    return results, extras, score


def letter_diffs(expected_word: str, heard_word: str) -> list[tuple[str, str]]:
    """Cari huruf yang tertukar/hilang antara kata ayat dan kata yang terdengar.

    Return list (huruf_seharusnya, huruf_terdengar). huruf_terdengar "" = huruf hilang.
    """
    exp, heard = normalize_word(expected_word), normalize_word(heard_word)
    out: list[tuple[str, str]] = []
    sm = SequenceMatcher(None, exp, heard, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace":
            for k in range(i2 - i1):
                out.append((exp[i1 + k], heard[j1 + k] if j1 + k < j2 else ""))
        elif tag == "delete":
            out.extend((c, "") for c in exp[i1:i2])
    # alif sering beda karena ejaan Utsmani vs imla'i, abaikan
    return [(a, b) for a, b in out if a != "ا" and a != " "]
