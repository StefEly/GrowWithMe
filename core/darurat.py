"""Deteksi tanda bahaya di lapisan aplikasi, dijalankan PALING AWAL sebelum lapisan konteks dan chatbot.

Komponen keselamatan yang terpisah dari chatbot FAQ v3 (deteksi darurat bawaan chatbot tetap berjalan sesudahnya).
Tanda bahaya mengikuti data/konten/knowledge_base.csv; tiap aturan menunjuk id baris yang memuat tandanya.
Jika ragu, aturan memilih memberi peringatan. Ini bukan alat diagnosis, dan tidak terdeteksi bukan berarti aman.
"""

import re

import pandas as pd

from chatbot.chatbot import preprocess
from core.konten import KB_PATH

ANJURAN = (
    "Segera bawa si kecil ke IGD atau fasilitas kesehatan terdekat, atau hubungi 119. "
    "Jangan menunggu jawaban dari aplikasi ini."
)

_LAIN = {"tak": "tidak", "ndak": "tidak", "nda": "tidak", "kagak": "tidak", "gabisa": "tidak bisa", "gbs": "tidak bisa",
         "gaada": "tidak ada", "nafas": "napas", "nafasnya": "napasnya", "bernafas": "bernapas", "lemes": "lemas",
         "cepet": "cepat", "ketarik": "tertarik"}
_PENEKANAN = {"banget", "bgt", "bngt", "kok", "sih", "amat"}  # dibuang supaya "susah banget dibangunkan" tetap cocok
_NEGASI = r"(?:tidak|tanpa|bukan|belum)"
_PENGISI = r"(?:pernah|lagi|ada|terlalu|begitu|sampai|mengalami|terlihat|tampak|kelihatan|merasa)"
_GEJALA = r"(?:demam|panas|lemas|sesak|muntah|kejang|diare|batuk|pilek|rewel)"
# "tidak kejang", "belum pernah kejang", "tidak demam atau kejang"
_DISANGKAL = re.compile(rf"\b{_NEGASI}(?: {_PENGISI})*(?: {_GEJALA} (?:atau|maupun|ataupun))?$")

_SUSAH = r"(?:sulit|susah|kesulitan|tidak bisa)"
_MENYUSU = r"(?:menyusu|nyusu|nenen|netek|menetek|mimik|mimi|disusui|susui|disusuin)"
_SELA = (r"(?: (?!(?:maunya|mau|hanya|cuma|malah|kalau|sebelum|setelah|sambil|lepas|berhenti)\b)\w+){0,2}")
_MENOLAK = rf"(?:tidak (?:mau|bisa|sanggup|kuat)|menolak|ogah|enggan|malas|gamau){_SELA}"
# Menolak minuman tertentu atau belum bisa memakai gelas bukan tanda bahaya
_BIASA = r"(?! (?:obat|vitamin|susu|jus|air putih|dari|pakai|lewat|sendiri|dot|botol))"

# (tanda, id sumber atau None, regex per klausa, boleh disangkal). Aturan yang polanya sendiri memuat "tidak": False.
ATURAN = [
    ("Lemas atau lunglai", "KB001",
     r"\b(?:lemas|lunglai|terkulai|loyo|letoy)\w*|\b(?:badan\w*|tubuh\w*|tampak|terlihat|kelihatan|sangat) lemah\b", True),
    ("Sulit dibangunkan", "KB001",
     rf"\b(?:{_SUSAH}|tidak mau|tidak) (?:di ?)?bangun(?:kan|in)\b|\b{_SUSAH} bangun\b(?! (?:pagi|subuh|sekolah|sahur))"
     r"|\btidak bangun bangun\b|\bdibangun\w*\b.*\btidak (?:mau |bisa )?bangun\b", False),
    ("Tidak sadar atau tidak merespons", "KB004",
     r"\btidak sadar\w*|\bhilang kesadaran\b|\bkesadaran\w* (?:menurun|turun)\b"
     r"|\btidak (?:ada )?(?:responsif|bereaksi|merespon\w*|respon\w*)\b(?!.*\b(?:dipanggil|panggil\w*|nama\w*)\b)", False),
    ("Pingsan", "KB004", r"\bpingsan\b", True),
    ("Tidak mau atau tidak bisa minum/menyusu", "KB001",
     rf"\b{_MENOLAK} (?:{_MENYUSU}\b|minum\b{_BIASA})|\b{_MENOLAK} minum susu (?:sama sekali|apa ?pun)\b"
     rf"|\bbayi\b.*\b{_MENOLAK} minum susu\b|\btidak (?:{_MENYUSU}|minum)(?: \w+)? sama sekali\b", False),
    ("Memuntahkan semuanya atau muntah terus", "KB001",
     r"\b(?:di)?muntah\w*(?: \w+){0,2} (?:terus|semua\w*|berulang|berkali|tiap|setiap)\b|\bmemuntahkan (?:semua|segala|apa)\w*"
     r"|\b(?:tiap|setiap)(?: \w+){1,4} (?:di)?muntah\w*|\b(?:selalu|terus) (?:di)?muntah\w*|\b(?:semua\w*|apa ?pun)(?: \w+){0,4} (?:di)?muntah\w*", True),
    ("Muntah tidak berhenti", "KB001", r"\bmuntah\w* tidak (?:berhenti|henti)\w*", False),
    ("Kejang", "KB001", r"\bkejang\w*|\bkelojotan\b|\bstep\b(?! by)", True),
    ("Sesak atau napas tidak normal", "KB007",
     r"\bsesak\w*|\b(?:napas|bernapas)\w*(?: \w+){0,2} (?:cepat|berat|ngos|megap|tersengal|terengah|memburu|pendek)\b"
     r"|\b(?:tersengal|terengah)\w*", True),
    ("Sulit bernapas", "KB007", rf"\b{_SUSAH} (?:ber)?napas\w*|\btidak (?:ber)?napas\b", False),
    ("Tarikan dinding dada, megap-megap, atau cuping hidung kembang kempis", "KB002",
     r"\bmegap\w*|\btarikan dinding dada\b|\bcuping hidung\w*|\bdada\w*(?: \w+){0,3} (?:tertarik|cekung)\b", True),
    # Tidak ada di data/konten/, jadi kartu tidak menampilkan sumber untuk tanda ini
    ("Bibir atau wajah kebiruan", None,
     r"\b(?:bibir|lidah|mulut|wajah|muka)\w*(?: \w+){0,3} (?:biru|membiru|kebiruan)\b"
     r"|\b(?:biru|membiru|kebiruan)(?: \w+){0,2} (?:bibir|lidah|mulut|wajah|muka)\w*", True),
    ("Mata cekung", "KB004", r"\bmata\w*(?: \w+){0,2} cekung\b", True),
    ("Ubun-ubun cekung", "KB006", r"\bubun ubun\w*(?: \w+){0,2} cekung\b", True),
    ("Ubun-ubun menonjol", "KB002", r"\bubun ubun\w*(?: \w+){0,2} (?:menonjol|cembung)\b", True),
]

_DIARE = r"\b(?:diare|mencret|bab|berak|tinja\w*|feses\w*|pup\w*|buang air|eek|ee)\b"
_IMUNISASI = r"\b(?:imunisasi|diimunisasi|vaksin\w*|divaksin|suntik\w*|disuntik)\b"
_ANGKA = {"satu": "1", "dua": "2", "tiga": "3", "empat": "4", "lima": "5", "enam": "6", "tujuh": "7", "delapan": "8"}
_SEBUTAN = r"(?:saya|aku|kami|ku|yang|umur\w*|usia\w*|berumur|berusia|baru|masih|laki|perempuan)"
_UMUR = rf"\b(?:umur\w*|usia\w*|berumur|berusia|bayi\w*|anak\w*|baru)(?: {_SEBUTAN})* (\d+(?:\.\d+)?) ?(hari|minggu|bulan|tahun)\b"


def _rapikan(teks):
    teks = re.sub(r"(\d),(\d)", r"\1.\2", teks.lower())
    teks = re.sub(r"(\d)\.(\d)", r"\1titik\2", teks)  # preprocess() menghapus titik desimal
    kata = [_LAIN.get(k, k) for k in preprocess(teks).split() if k not in _PENEKANAN]
    teks = re.sub(r"(?<!sama) sekali\b", "", " ".join(kata))
    return re.sub(r"(\d)titik(\d)", r"\1.\2", teks)


def _ada(pola, klausa, boleh_disangkal=True):
    for k in klausa:
        for m in re.finditer(pola, k):
            if not boleh_disangkal:
                return True
            if not _DISANGKAL.search(k[:m.start()].rstrip()) and not re.search(rf"\b{_NEGASI}\b", m[0]):
                return True
    return False


def _umur_di_teks(t):
    """Umur dalam bulan yang jelas-jelas menyebut umur anak ("demam 2 hari" bukan umur), atau None."""
    if re.search(r"\b(?:baru lahir|newborn|neonatus)\b", t):
        return 0
    t = re.sub(r"\bse(hari|minggu|bulan|tahun)\b", r"1 \1", t)
    t = " ".join(_ANGKA.get(k, k) for k in t.split())
    m = re.search(_UMUR, t)
    return float(m[1]) * {"hari": 1 / 30.4, "minggu": 1 / 4.345, "bulan": 1, "tahun": 12}[m[2]] if m else None


def detect(teks, umur_profil=None):
    """[(tanda, id sumber atau None)]; kosong jika tidak ada. umur_profil: umur anak di profil dalam bulan."""
    klausa = [_rapikan(k) for k in re.split(r"(?<!\d)[,.]|[,.](?!\d)|[;!?\n]|\b(?:tapi|tetapi|namun)\b", teks, flags=re.I)]
    klausa = [k for k in klausa if k]
    semua = " ".join(klausa)
    hasil = [(tanda, sumber) for tanda, sumber, pola, sangkal in ATURAN if _ada(pola, klausa, sangkal)]

    if re.search(_DIARE, semua):
        if _ada(r"\b(?:darah|berdarah)\w*", klausa):
            hasil.append(("Diare atau BAB berdarah", "KB007"))
        if _ada(r"\b(?:minum\w* (?:\w+ )?sedikit|sedikit minum)\b", klausa):
            hasil.append(("Diare dan minum sedikit", "KB007"))

    suhu = [float(n) for n in re.findall(r"\b(3[0-9](?:\.\d+)?|4[0-2](?:\.\d+)?)\b(?! (?:hari|minggu|bulan|tahun|cm|kg))", semua)]
    demam = _ada(r"(?<!air )(?<!cuaca )(?<!udara )(?<!musim )\b(?:demam\w*|panas\w*|meriang)\b", klausa)
    if re.search(_IMUNISASI, semua):
        if _ada(r"\bbengkak\w*(?: \w+){0,2} (?:wajah|muka|bibir|mata)\w*|\b(?:wajah|muka|bibir|mata)\w*(?: \w+){0,3} (?:mem)?bengkak\b", klausa):
            hasil.append(("Bengkak di wajah atau bibir setelah imunisasi", "KB010"))
        if _ada(r"\bbentol\w*(?: \w+){0,3} (?:badan|tubuh|seluruh|sekujur)\w*|\b(?:badan|tubuh)\w*(?: \w+){0,2} bentol\w*", klausa):
            hasil.append(("Bentol di badan setelah imunisasi", "KB010"))
        jam = re.search(r"\b(?:menangis|nangis)\b.*?\b(\d+(?:\.\d+)?) jam\b", " ".join(_ANGKA.get(k, k) for k in semua.split()))
        if jam and float(jam[1]) > 3:
            hasil.append(("Menangis lebih dari 3 jam setelah imunisasi", "KB010"))
        if any(s > 38.5 for s in suhu):
            hasil.append(("Demam di atas 38,5 derajat setelah imunisasi", "KB010"))

    umur = _umur_di_teks(semua)
    umur = umur_profil if umur is None else umur
    if umur is not None and umur < 2:
        if demam or any(s >= 37.5 for s in suhu):
            hasil.append(("Demam pada bayi di bawah 2 bulan", "KB003"))
        elif any(s < 35.5 for s in suhu) or _ada(r"\b(?:badan|tubuh)\w*(?: \w+){0,2} dingin\b", klausa):
            hasil.append(("Suhu rendah pada bayi di bawah 2 bulan", "KB003"))
    return hasil


def answer(teks, umur_profil=None):
    """Isi kartu darurat, atau None jika tidak ada tanda bahaya yang dikenali."""
    tanda = detect(teks, umur_profil)
    if not tanda:
        return None
    try:
        kb = pd.read_csv(KB_PATH, encoding="utf-8-sig", dtype=str).fillna("").set_index("id")
        sumber = list(dict.fromkeys((kb.at[i, "sumber"], kb.at[i, "url"]) for _, i in tanda if i))
    except (OSError, ValueError, KeyError):  # peringatan tetap harus tampil walau data sumber bermasalah
        sumber = []
    return {"jenis": "darurat", "teks": ANJURAN, "tanda": [t for t, _ in tanda], "sumber": sumber}
