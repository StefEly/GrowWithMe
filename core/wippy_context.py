"""Lapisan konteks Wippy: menjawab pertanyaan tentang data anak dan cara memakai aplikasi.

Berbasis aturan (regex), bukan model generatif. Komponen ini TERPISAH dari chatbot FAQ v3 di chatbot/
yang dievaluasi di laporan: ia dijalankan setelah deteksi darurat dan sebelum retrieval, dan mengembalikan
None jika pesannya bukan urusannya.

Semua isi berasal dari profil anak dan data/konten/, kecuali PANDUAN (cara memakai aplikasi).
"""

import re
from datetime import date

from chatbot.chatbot import preprocess
from core.immunization import (
    BELUM_TERCATAT, BULAN_INI, SUDAH, TINDAK_LANJUT, dose_name, dose_status, load_risks, load_schedule, next_doses,
)
from core import lingkar_kepala
from core.konten import load_activities, load_milestones, milestone_for_age, milestone_progress
from core.models import predict_growth
from core.ui import age_parts, date_at_age, format_age, format_date, format_number
from growth_predictor import DISCLAIMER, STATUS_INFO

PERTUMBUHAN, IMUNISASI, MILESTONE, AKTIVITAS = "hasil_pertumbuhan", "jadwal_imunisasi", "milestone", "aktivitas"

# Halaman tujuan -> teks tautan
KE_PROFIL = ("pages/profil.py", "Buka Profil")
KE_PERTUMBUHAN = ("pages/pertumbuhan.py", "Buka Pertumbuhan")
KE_IMUNISASI = ("pages/imunisasi.py", "Buka Imunisasi")
KE_MILESTONE = ("pages/milestone.py", "Buka Milestone")
KE_INFO = ("pages/info.py", "Buka Knowledge Hub")

FAQ_STIMULASI = 30  # "Bagaimana cara menstimulasi perkembangan bayi?"

# Pertanyaan umum yang dijawab langsung dengan materi risk_awareness.csv
MATERI = {"imunisasi_penting": "RISK018", "tentang_milestone": "RISK023"}

# Cara memakai aplikasi (bukan klaim medis)
PANDUAN = {
    "panduan_pertumbuhan": (
        "Buka halaman Tumbuh, isi tanggal pengukuran, tinggi/panjang badan, dan lingkar kepala, lalu tekan \"Simpan dan lihat hasil\". "
        "Status, grafik, dan riwayatnya muncul di bawah formulir. Untuk memperbaiki data, hapus dulu yang lama "
        "lewat tombol 🗑️ di riwayat, lalu isi ulang.",
        KE_PERTUMBUHAN,
    ),
    "panduan_grafik": (
        "Grafik ada di halaman Tumbuh. Titik hijau tua adalah pengukuran si kecil, sedangkan garis-garisnya adalah "
        "Z-Score standar WHO. Area berwarna menandai nilai di bawah −2. Rentang umur bisa diganti antara "
        "0–24 dan 0–60 bulan.",
        KE_PERTUMBUHAN,
    ),
    "panduan_imunisasi": (
        "Buka halaman Imunisasi untuk melihat jadwal per usia. Ketuk \"Ubah status dan info vaksin\" di kartu "
        "dosisnya, lalu pilih \"Sudah diberikan\" atau \"Belum diberikan\" sesuai Buku KIA. Tanggalnya boleh diisi "
        "jika ada. Dosis berikutnya tampil di bagian atas halaman.",
        KE_IMUNISASI,
    ),
    "panduan_milestone": (
        "Buka Milestone dari Beranda. Daftarnya mengikuti umur di profil. Pilih \"Sudah terlihat\" atau "
        "\"Belum terlihat\", lalu tekan \"Simpan check-in\". Kesimpulan dan riwayatnya ada di tab Hasil Perkembangan.",
        KE_MILESTONE,
    ),
    "panduan_profil": (
        "Buka halaman Profil, isi nama, tanggal lahir, dan jenis kelamin, lalu tekan \"Simpan profil\". "
        "Data yang sudah ada bisa diubah lewat tombol \"Ubah data\".",
        KE_PROFIL,
    ),
    "panduan_aplikasi": (
        "Mulai dari Profil untuk mengisi data si kecil. Setelah itu, catat tinggi badan di Tumbuh, isi "
        "status dosis di Imunisasi, isi checklist di Milestone, dan baca materi di Knowledge Hub dari Beranda. Kalau ada pertanyaan, tulis di sini.",
        KE_PROFIL,
    ),
}

# ---------------------------------------------------------------- mengenali maksud pesan
# Semua pola dicocokkan pada teks hasil preprocess() chatbot: huruf kecil, tanpa tanda baca,
# dan singkatan sudah dibakukan ("anakku" -> "anak saya", "gimana" -> "bagaimana").
_VAKSIN = r"(?:imunisasi|vaksin\w*)"
_CARA = r"\b(?:cara\w*|bagaimana|di ?mana|panduan|langkah)\b"
_PAKAI = r"(?:pakai|memakai|menggunakan|gunakan|buka|membuka|fitur|menu|halaman)"


def _dekat(kata_kerja, topik):
    """Kata kerja diikuti topik, dengan paling banyak dua kata di antaranya."""
    return rf"\b(?:{kata_kerja})(?: \w+){{0,2}} (?:{topik})\b"


_POLA_PANDUAN = [
    ("panduan_grafik", rf"{_dekat(_PAKAI + '|baca|membaca|lihat|melihat|memahami', 'grafik')}"),
    ("panduan_pertumbuhan", _dekat(
        _PAKAI + "|catat|mencatat|input|masukkan|memasukkan|simpan|menyimpan|hapus|menghapus|pantau|memantau",
        "pertumbuhan|pengukuran|tinggi badan|panjang badan")),
    ("panduan_imunisasi", _dekat(
        _PAKAI + "|catat|mencatat|centang|mencentang|tandai|menandai|lihat|melihat", _VAKSIN)),
    ("panduan_milestone", _dekat(
        _PAKAI + "|catat|mencatat|lihat|melihat|pantau|memantau|cek|mengecek", "milestone")),
    ("panduan_profil", _dekat(
        _PAKAI + "|isi|mengisi|ubah|mengubah|ganti|mengganti|buat|membuat|hapus|menghapus",
        "profil|data anak|tanggal lahir|nama anak")),
    ("panduan_aplikasi", _dekat("pakai|memakai|menggunakan|gunakan", "aplikasi|growwithme")),
]


# Pertanyaan tentang satu kemampuan tertentu punya FAQ sendiri, jadi tidak dijawab dengan daftar milestone
_KEMAMPUAN = (r"\b(?:berguling|rolling|teng?kur[ae]p|duduk|sitting|merangkak|crawling|berdiri|jalan|berjalan|walking"
              r"|bicara|berbicara|ngomong|talking|bahasa)\b")


def _pola_milik(nama):
    """Regex sebutan untuk anak pengguna, termasuk namanya jika profil ada."""
    pilihan = [r"(?:anak|bayi|balita|putra|putri|buah hati) (?:saya|aku|kami|kita|ku)", "si kecil", "anakku", "bayiku"]
    nama = preprocess(nama or "")
    if len(nama) >= 3:
        pilihan.append(re.escape(nama))
    return rf"\b(?:{'|'.join(pilihan)})\b"


def detect_intent(teks, nama=None):
    """Nama intent, atau None jika pesan sebaiknya dijawab chatbot FAQ."""
    t = preprocess(teks)
    ada = lambda pola: re.search(pola, t) is not None
    milik = _pola_milik(nama)

    # "setelah imunisasi" hampir selalu pertanyaan kesehatan, dan cara mengukur sudah ada di FAQ
    if ada(_CARA) and not ada(r"\b(setelah|sesudah|sebelum|habis|sehabis|mengukur|ngukur|posisi\w*)\b"):
        for intent, pola in _POLA_PANDUAN:
            if ada(pola):
                return intent

    ukuran = r"(?:pertumbuhan|tumbuh kembang|pengukuran|tinggi badan|tinggi|panjang badan)"
    if (
        (ada(rf"\b(?:hasil|status)\b.*\b{ukuran}\b") and ada(rf"{milik}|\bterakhir\b"))
        or ada(rf"\bbagaimana (?:kondisi )?{ukuran} {milik}$")
        or ada(rf"^(?:apakah |apa )?(?:{ukuran} )?{milik} (?:itu |termasuk |tergolong |sudah )*"
               r"(?:stunting|stunted|pendek|normal)(?: tidak| kah| ya)*$")
    ):
        return PERTUMBUHAN

    if ada(rf"\b{_VAKSIN}\b"):
        if ada(rf"\b(?:mengapa|kenapa|apa)\b(?: \w+){{0,2}} {_VAKSIN}(?: \w+)? (?:itu )?(?:penting|perlu|wajib)\b"
               rf"|\b(?:pentingnya|manfaat) {_VAKSIN}\b|\b(?:mengapa|kenapa)(?: \w+){{0,3}} (?:imunisasi|divaksin|diimunisasi)$"):
            return "imunisasi_penting"
        # Jadwal yang terlewat, efek samping, dan sakit tetap dijawab FAQ
        if not ada(r"\b(?:terlambat|telat|kelewat|terlewat|tertunda|ditunda|tunda|diulang|ulang|demam|panas|batuk|pilek|sakit)\b"):
            if ada(r"\b(?:berikut\w*|selanjutnya|terdekat|bulan ini|bulan depan)\b") or (
                ada(milik) and ada(r"\bjadwal\b")
            ):
                return IMUNISASI

    if ada(r"\b(?:milestone|tonggak perkembangan|tahap\w* perkembangan)\b") and not ada(_KEMAMPUAN):
        if ada(r"\b(?:apa itu|arti\w*|maksud\w*|pengertian|mengapa|kenapa|penting\w*)\b") and not ada(milik):
            return "tentang_milestone"
        return MILESTONE
    if ada(rf"\bperkembangan {milik}.*\b(?:sesuai (?:usia|umur)|usia ini|umur ini)"):
        return MILESTONE

    if (ada(r"\b(?:aktivitas|aktifitas|stimulasi|menstimulasi)\b") and ada(rf"{milik}|\bsesuai (?:usia|umur)|\bseusia")) or (
        ada(r"\b(?:permainan|mainan|kegiatan|bermain)\b") and ada(r"\bsesuai (?:usia|umur)|\bseusia")
    ):
        return AKTIVITAS
    return None


_ANGKA = {"satu": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5, "enam": 6, "tujuh": 7, "delapan": 8,
          "sembilan": 9, "sepuluh": 10, "sebelas": 11}


def age_in_text(teks):
    """Umur (bulan penuh) yang ditulis pengguna, misalnya '1,5 tahun' -> 18; None jika tidak ada."""
    t = re.sub(r"\bse(hari|minggu|bulan|tahun)\b", r"1 \1", teks.lower())
    t = re.sub(r"\b(dua|tiga|empat|lima|enam|tujuh|delapan|sembilan) belas\b", lambda m: str(_ANGKA[m[1]] + 10), t)
    t = re.sub(r"\b[a-z]+\b", lambda m: str(_ANGKA.get(m[0], m[0])), t)
    kali = {"h": 1 / 30.4375, "m": 7 / 30.4375, "b": 1, "t": 12}
    bagian = re.findall(r"\b(\d+(?:[.,]\d+)?)\s*(hari|hr|minggu|mgg|bulan|bln|tahun|thn|th)\b", t)
    if not bagian:
        return None
    return int(sum(float(n.replace(",", ".")) * kali[satuan[0]] for n, satuan in bagian) + 1e-9)


def is_yes(teks):
    """True untuk balasan setuju yang singkat, misalnya 'iya', 'mau dong', atau 'boleh kak'."""
    setuju = r"(?:iya+|ya+|yes|mau|boleh|ok|oke|okay|yuk|ayo|lanjut|tentu|sip|silakan|silahkan)"
    return re.fullmatch(rf"{setuju}(?: (?:{setuju}|dong|deh|kak|wippy|banget|lihat|saja|tolong))*", preprocess(teks)) is not None


# ---------------------------------------------------------------- menyusun jawaban
def _jawaban(teks, **tambahan):
    """wajah: maskot avatar, None = netral (status selain Normal).
    ajakan: pertanyaan tawaran di akhir jawaban. tawaran: (intent, umur atau None) yang jalan jika dijawab "iya".
    """
    return {
        "jenis": "konteks", "teks": teks, "daftar": [], "catatan": "", "ajakan": "", "sumber": [], "tautan": [],
        "saran": [], "tawaran": None, "wajah": "wajah_senyum", **tambahan,
    }


def _tanpa_profil():
    return _jawaban(
        "Aku belum punya data si kecil. Buat profil dulu, ya, supaya jawabannya sesuai dengan umurnya.",
        tautan=[KE_PROFIL],
    )


def _kalimat_kepala(d, m):
    """Hasil lingkar kepala untuk pengukuran m, atau "" jika tidak diukur."""
    cm = m.get("lingkar_kepala_cm")
    if cm is None:
        return ""
    awal = f"\n\nLingkar kepala: {format_number(cm)} cm"
    try:
        k = lingkar_kepala.assess(d["jenis_kelamin"], cm, (m["tanggal"] - d["lahir"]).days)
    except ValueError as e:
        return f"{awal}. {e}"
    return f"{awal}, {k['kategori']} menurut standar WHO. {k['arti']}" + (
        f" {k['saran']}" if k["kategori"] != lingkar_kepala.NORMAL else "")


def _hasil_pertumbuhan(d):
    if not d["pengukuran"]:
        return _jawaban(
            f"Belum ada catatan pengukuran untuk {d['nama']}. Ukur tinggi/panjang badannya dulu, lalu simpan "
            "di halaman Tumbuh. Setelah itu aku bisa menjelaskan hasilnya.",
            tautan=[KE_PERTUMBUHAN],
        )
    m = d["pengukuran"][-1]
    ukuran = (f"Pengukuran {d['nama']} tanggal {format_date(m['tanggal'])}: umur "
              f"{format_age(d['lahir'], m['tanggal'])}, tinggi/panjang {format_number(m['tinggi_cm'])} cm.")
    try:
        hasil = predict_growth(d["jenis_kelamin"], m["tinggi_cm"], (m["tanggal"] - d["lahir"]).days)
    except ValueError as e:  # lihat catatan di pages/pertumbuhan.py
        return _jawaban(f"{ukuran}\n\nHasilnya belum bisa dihitung. {e}", tautan=[KE_PERTUMBUHAN])

    normal = hasil["status"] == "Normal"
    materi = load_risks()["RISK012"]
    teks = (f"{ukuran}\n\nStatus tinggi menurut umur: {hasil['status_label'].split(' (')[0]}. {hasil['pesan']}")
    if not hasil["sesuai_who"]:
        teks += (f"\n\nMenurut rumus WHO, hasilnya: {STATUS_INFO[hasil['status_who']]['label'].split(' (')[0]}. "
                 "Karena berbeda dari hasil model, sebaiknya ukur ulang dan tanyakan ke tenaga kesehatan.")
    kepala = _kalimat_kepala(d, m)
    teks += f"{kepala}\n\n{materi['penjelasan_risiko']}"
    if not normal:
        teks += f"\n\n{materi['langkah_selanjutnya']}"
    return _jawaban(
        teks, catatan=DISCLAIMER, ajakan=f"Mau lihat milestone untuk umur {d['nama']} sekarang?",
        sumber=[(materi["sumber"], materi["url"])], tautan=[KE_PERTUMBUHAN],
        tawaran=(MILESTONE, None), wajah="wajah_senyum" if normal and lingkar_kepala.PERIKSA not in kepala else None,
    )


def _jadwal_imunisasi(d):
    jadwal = load_schedule()
    status = {x["id"]: dose_status(x, d["umur_bulan"], d["umur_hari"], d["imunisasi"]) for x in jadwal}
    berikutnya = next_doses(jadwal, status)
    daftar = []
    if berikutnya:
        per_usia = {}
        for x in berikutnya:
            per_usia.setdefault(x["usia_bulan"], []).append(dose_name(x))
        usia = " dan ".join(map(str, per_usia))
        kapan = ("bulan ini" if status[berikutnya[0]["id"]] == BULAN_INI
                 else f"mulai sekitar {format_date(date_at_age(d['lahir'], berikutnya[0]['usia_bulan']))}")
        teks = f"Jadwal imunisasi berikutnya untuk {d['nama']} adalah dosis usia {usia} bulan, {kapan}."
        daftar = [(f"Usia {u} bulan", nama) for u, nama in per_usia.items()]
    elif all(s == SUDAH for s in status.values()):
        teks = f"Semua dosis di jadwal ini sudah tercatat untuk {d['nama']}."
    else:
        teks = f"Tidak ada dosis berikutnya di jadwal ini untuk umur {d['nama']} (jadwalnya sampai usia 18 bulan)."
    tindak_lanjut = [dose_name(x) for x in jadwal if status[x["id"]] == TINDAK_LANJUT]
    if tindak_lanjut:
        teks += (f"\n\nAda {len(tindak_lanjut)} dosis yang ditandai belum diberikan dan usia jadwalnya sudah lewat. "
                 "Tanyakan ke Puskesmas atau dokter tentang imunisasi kejar dengan membawa Buku KIA.")
        daftar.append(("Perlu tindak lanjut", tindak_lanjut))
    belum = sum(s == BELUM_TERCATAT for s in status.values())
    if belum:
        teks += (f"\n\nAda {belum} dosis dari usia sebelumnya yang belum tercatat di aplikasi. Itu belum tentu berarti "
                 "belum diberikan. Cocokkan dengan Buku KIA, lalu isi statusnya di halaman Imunisasi.")
    return _jawaban(
        teks, daftar=daftar, catatan="Ikuti catatan di Buku KIA dan arahan tenaga kesehatan.",
        ajakan="Mau tahu cara mencatat imunisasi di aplikasi?",
        sumber=[(jadwal[0]["sumber"], jadwal[0]["url"])], tautan=[KE_IMUNISASI], tawaran=("panduan_imunisasi", None),
    )


def _milestone(umur, sebutan, ada_profil, checklist=None):
    """umur dalam bulan; sebutan: 'umur Budi (14 bulan)' atau 'umur 9 bulan' dari pesan pengguna."""
    kelompok = load_milestones()
    k = milestone_for_age(kelompok, umur)
    if k is None:
        k = kelompok[0]
        teks = (f"Daftar milestone dimulai dari usia {k['usia_label']}, jadi belum ada daftar untuk {sebutan}. "
                f"Sebagai gambaran, ini milestone usia {k['usia_label']} nanti:")
    else:
        teks = f"Untuk {sebutan}, daftar milestone terdekat adalah usia {k['usia_label']}:"
        progres = milestone_progress(k["per_domain"], (checklist or {}).get(k["usia_bulan"], {}))
        terlihat, belum, total = (sum(p[i] for p in progres) for i in (1, 2, 3))
        if terlihat or belum:
            isi = f"{terlihat} dari {total} sudah terlihat"
            if belum:
                isi += f", {belum} belum terlihat"
            if total > terlihat + belum:
                isi += f", {total - terlihat - belum} belum diisi"
            teks = f"Di checklist usia {k['usia_label']}: {isi}.\n\n{teks}"
    return _jawaban(
        teks, daftar=k["per_domain"], sumber=k["sumber"],
        catatan=f"{k['catatan']} Jika ada yang membuat Parents khawatir, bicarakan dengan tenaga kesehatan.",
        ajakan="Mau cek jadwal imunisasi berikutnya?" if ada_profil else "",
        tautan=[KE_MILESTONE if ada_profil else KE_INFO], tawaran=(IMUNISASI, None) if ada_profil else None,
    )


def _aktivitas(umur, sebutan):
    tawaran = {"ajakan": "Mau lihat milestone usia ini?", "tawaran": (MILESTONE, umur)}
    aktivitas = load_activities(umur)
    if aktivitas is None:
        return _jawaban(
            f"Maaf, aku belum punya data aktivitas stimulasi untuk {sebutan}. Parents bisa menanyakannya ke kader "
            "posyandu, bidan, atau dokter anak, dan memakai daftar milestone sebagai bahan bicara.",
            saran=[{"faq_id": FAQ_STIMULASI, "pertanyaan": "Bagaimana cara menstimulasi perkembangan bayi?"}],
            wajah="wajah_sedih", **tawaran,
        )
    daftar, sumber = aktivitas
    return _jawaban(f"Ide aktivitas untuk {sebutan}:", daftar=daftar, sumber=sumber, **tawaran)


def answer_intent(intent, profil, pengukuran, imunisasi, hari_ini=None, umur_disebut=None, checklist=None):
    """Jawaban untuk satu intent. umur_disebut: umur yang ditulis pengguna, didahulukan daripada umur di profil.
    checklist: hasil storage.get_milestone_checklist().
    """
    if intent in PANDUAN:
        teks, tautan = PANDUAN[intent]
        return _jawaban(teks, tautan=[tautan])
    if intent in MATERI:
        r = load_risks()[MATERI[intent]]
        return _jawaban(f"{r['penjelasan_risiko']}\n\n{r['kapan_ke_tenaga_kesehatan']}",
                        sumber=[(r["sumber"], r["url"])], tautan=[KE_INFO])

    if intent in (MILESTONE, AKTIVITAS) and umur_disebut is not None:
        umur, sebutan = umur_disebut, f"umur {umur_disebut} bulan"
    elif profil is None:
        return _tanpa_profil()
    else:
        umur = age_parts(profil["tanggal_lahir"], hari_ini or date.today())[0]
        sebutan = f"umur {profil['nama']} ({umur} bulan)"
    if intent == MILESTONE:
        # Umur yang ditulis di pesan belum tentu umur anak di profil, jadi progresnya tidak disebut
        return _milestone(umur, sebutan, profil is not None, checklist if umur_disebut is None else None)
    if intent == AKTIVITAS:
        return _aktivitas(umur, sebutan)

    d = {"nama": profil["nama"], "lahir": profil["tanggal_lahir"], "jenis_kelamin": profil["jenis_kelamin"],
         "umur_bulan": umur, "umur_hari": ((hari_ini or date.today()) - profil["tanggal_lahir"]).days,
         "pengukuran": pengukuran, "imunisasi": imunisasi}
    return _hasil_pertumbuhan(d) if intent == PERTUMBUHAN else _jadwal_imunisasi(d)


def answer(teks, profil, pengukuran, imunisasi, tawaran=None, hari_ini=None, checklist=None):
    """Jawaban lapisan konteks, atau None supaya chatbot FAQ yang menjawab.

    tawaran: (intent, umur) yang ditawarkan di jawaban sebelumnya; dijalankan jika pengguna membalas setuju.
    """
    if tawaran and is_yes(teks):
        return answer_intent(tawaran[0], profil, pengukuran, imunisasi, hari_ini, tawaran[1], checklist)
    intent = detect_intent(teks, profil["nama"] if profil else None)
    if intent is None:
        return None
    return answer_intent(intent, profil, pengukuran, imunisasi, hari_ini, age_in_text(teks), checklist)
